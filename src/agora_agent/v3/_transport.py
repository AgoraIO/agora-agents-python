"""v3 transport adapter: share the owning client's auth, HTTP client and pool."""
from __future__ import annotations

import copy
import json
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, Generic, Iterator, Mapping, Optional, Type, TypeVar
from urllib.parse import quote, urlsplit

import httpx
from ..agentkit.token import generate_convo_ai_token
from ..core.public_auth import validate_public_headers as _validate_public_headers
from .errors import (
    AgoraV3Error,
    PreconditionFailedError,
    V3ApiError,
    V3ConfigurationError,
    V3ConnectionError,
    V3TimeoutError,
    V3ValidationError,
)

_UNSET: Any = object()
# The v3 host for each region. None means that v3 isn't available there yet.
V3_HOSTS: Dict[str, Optional[str]] = {
    "global": "https://agents.api.agora.io",
    "cn": None,
}
T = TypeVar("T")


@dataclass(frozen=True)
class V3Options:
    """Optional origin/header overrides; the default host depends on the client's region."""
    base_url: Optional[str] = None
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RawResponse(Generic[T]):
    data: T
    headers: httpx.Headers
    status_code: int
    response: httpx.Response

    @property
    def etag(self) -> Optional[str]:
        return self.headers.get("ETag")


def contract_violation(raw: RawResponse[Any], violation: str) -> V3ApiError:
    """Build the API error for a 2xx response the SDK cannot use."""
    response = raw.response
    return V3ApiError(
        status_code=raw.status_code,
        headers=dict(raw.headers or {}),
        body=raw.data,
        raw_body=response.content if response is not None else b"",
        violation=violation,
    )


def _next_cursor(raw: RawResponse[Any], seen: set) -> Optional[str]:
    """Return the continuation cursor, or None on the last page."""
    page = raw.data
    if not page.get("has_more"):
        return None
    cursor = page.get("next_cursor")
    if not cursor or cursor in seen:
        raise contract_violation(raw, "Invalid or repeated v3 pagination cursor")
    seen.add(cursor)
    return cursor


@contextmanager
def _reclassify(category: Type[AgoraV3Error]) -> Iterator[None]:
    """Re-raise a plain ValueError from shared (v2-compatible) checks as a v3 category."""
    try:
        yield
    except AgoraV3Error:
        raise
    except ValueError as exc:
        raise category(str(exc)) from exc


def _connection_error(exc: httpx.RequestError, method: str) -> V3ConnectionError:
    """Map an HTTPX request failure to a v3 connection error; the HTTPX error stays the cause.

    The message names the method and HTTPX error type only, never the request
    URL or headers, so it cannot carry credentials.
    """
    kind = V3TimeoutError if isinstance(exc, httpx.TimeoutException) else V3ConnectionError
    summary = "timed out" if kind is V3TimeoutError else "could not complete"
    detail = str(exc)
    return kind(f"v3 {method} request {summary}: {type(exc).__name__}" + (f": {detail}" if detail else ""))


def segment(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise V3ValidationError("v3 path identifiers must be nonempty strings")
    # RFC 3986 permits unescaped dots in a path segment. HTTP clients and
    # proxies normalize the two dot-segments before sending the request.
    if value in (".", ".."):
        raise V3ValidationError("v3 path identifiers cannot be dot segments")
    return quote(value, safe="")


def _body(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        value = value.model_dump(exclude_unset=True)
    if isinstance(value, dict):
        return {k: _body(v) for k, v in value.items() if v is not _UNSET}
    if isinstance(value, (list, tuple)):
        return [_body(v) for v in value]
    return value


class Resource:
    _debug = False

    def __init__(self, owner: Any, options: Optional[V3Options]):
        self.owner = owner
        self.options = options or V3Options()

    def with_debug(self):
        """Copy this resource so that it prints each request, with credentials masked."""
        clone = copy.copy(self)
        clone._debug = True
        raw = getattr(self, "with_raw_response", None)
        if raw is not None:
            clone.with_raw_response = raw.with_debug()
        return clone

    def _print_request(self, arguments):
        if not self._debug:
            return
        from ..agentkit.debug import redact_headers, redact_secrets, redact_url
        wrapper = self.owner._client_wrapper
        headers: Dict[str, Any] = {}
        for source in (wrapper.get_headers(), arguments["headers"],
                       arguments["request_options"].get("additional_headers") or {}):
            headers.update({key.lower(): value for key, value in source.items() if value})
        print(f"[Agora Debug] {arguments['method']} {redact_url(arguments['base_url'].rstrip('/') + '/' + arguments['path'].lstrip('/'))}")
        print("[Agora Debug] Headers:", json.dumps(redact_headers(headers), indent=2, default=str))
        if arguments["json"] is not None:
            print("[Agora Debug] Request:", json.dumps(redact_secrets(arguments["json"]), indent=2, default=str))

    def _arguments(self, method, path, body, headers, params, request_options):
        wrapper = self.owner._client_wrapper
        body = _body(body)
        from .contract import validate_write
        additional = (request_options or {}).get("additional_body_parameters", {}) or {}
        if body is None and additional and method not in {"GET", "DELETE"}:
            raise V3ValidationError("This operation does not accept a request body")
        payload = {**body, **additional} if isinstance(body, dict) else body
        validate_write(method, path, payload)
        if method == "POST" and path.endswith(("/sessions", "/sessions/ephemeral")):
            from .session_contract import validate_session
            validate_session(payload)
        resource = path.split("/", 6)[5]
        if resource in {"numbers", "campaigns"} or (
            method == "POST" and resource == "sessions"
            and path.endswith(("/sessions", "/sessions/ephemeral")) and payload["transport"]["type"] == "telephony"
        ):
            sources = (wrapper.get_custom_headers() or {}, self.options.headers, headers,
                       (request_options or {}).get("additional_headers") or {})
            if self.owner.auth_mode != "basic" or any(
                key.lower() == "authorization" and not str(value).lower().startswith("basic ")
                for source in sources for key, value in source.items()
            ):
                raise V3ConfigurationError(
                    "PSTN operations require Basic authentication. Keep app_id and configure customer_id and "
                    "customer_secret from Agora Console RESTful API keys. An App Certificate or token alone cannot be used."
                )
        # Blank values (e.g. `AGORA_AGENTS_V3_BASE_URL=` in a .env file) mean
        # "unset"; surrounding whitespace is ignored. Matches the Go and TS SDKs.
        base = (
            (self.options.base_url or "").strip()
            or os.environ.get("AGORA_AGENTS_V3_BASE_URL", "").strip()
            or V3_HOSTS[getattr(self.owner, "area_scope", "global")]
        )
        if not base:
            raise V3ConfigurationError(
                "The v3 API supports global regions only, so Area.CN isn't available yet. "
                "Use SDK v2.21, or set a v3 base URL."
            )
        parsed = urlsplit(base)
        if parsed.scheme not in ("https", "http") or not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.username is not None or parsed.password is not None or "?" in base or "#" in base:
            raise V3ConfigurationError("v3 base_url must be an HTTP(S) origin without query or fragment")
        base = base.rstrip("/")
        with _reclassify(V3ConfigurationError):
            _validate_public_headers(self.options.headers)
        merged = dict(self.options.headers)
        merged.update({k: v for k, v in headers.items() if v is not None})
        if getattr(self.owner, "auth_mode", None) == "app-credentials" and not any(name.lower() == "authorization" for name in merged):
            with _reclassify(V3ConfigurationError):
                token = generate_convo_ai_token(app_id=self.owner.app_id,
                    app_certificate=self.owner.app_certificate, channel_name="v3", uid=0)
            merged["Authorization"] = f'agora token="{token}"'
        if getattr(self.owner, "auth_mode", None) == "token" and not any(name.lower() == "authorization" for name in merged):
            token = wrapper.get_headers()["Authorization"].split("=", 1)[1]
            merged["Authorization"] = f'agora token="{token}"'
        options = dict(request_options or {})
        forbidden = {"customer_id", "customer_secret", "client_id", "client_secret", "customerId", "customerSecret", "clientId", "clientSecret", "username", "password"}
        if forbidden.intersection(options):
            raise V3ValidationError("Configure Basic credentials with customer_id/customer_secret on the client, or an Authorization header")
        with _reclassify(V3ConfigurationError):
            _validate_public_headers(wrapper.get_headers(), allow_empty_authorization=self.owner.auth_mode == "app-credentials")
            _validate_public_headers(wrapper.get_custom_headers() or {})
        with _reclassify(V3ValidationError):
            _validate_public_headers(merged)
            _validate_public_headers(options.get("additional_headers", {}))
        if method == "POST" and path.endswith(("/numbers", "/agents")):
            message = "Idempotency-Key is not supported for agent or number creation"
            if any(k.lower() == "idempotency-key" for k in wrapper.get_headers()):
                raise V3ConfigurationError(message)
            if any(k.lower() == "idempotency-key" for source in (merged, options.get("additional_headers", {})) for k in source):
                raise V3ValidationError(message)
        if method == "POST" and path.endswith("/sessions/ephemeral"):
            from .preview import with_preview_header
            transport = getattr(wrapper.httpx_client, "httpx_client", None)
            options["additional_headers"] = with_preview_header(
                payload, options.get("additional_headers"),
                getattr(transport, "headers", None), wrapper.get_custom_headers(), merged,
            )
        query_params = dict(params or {})
        if method == "GET" and resource == "sessions" and query_params.get("status") is not None:
            status_val = query_params["status"]
            if isinstance(status_val, (list, tuple, set)):
                if not status_val or any(not isinstance(item, str) or not item.strip() for item in status_val):
                    raise V3ValidationError("sessions list status filter must contain nonempty status strings")
                query_params["status"] = ",".join(item.strip() for item in status_val)
            elif not isinstance(status_val, str) or not status_val.strip():
                raise V3ValidationError("sessions list status filter must be a nonempty string or sequence of statuses")
        # Retrying these POSTs can create duplicate resources.
        if method != "GET":
            options["max_retries"] = 0
        # The production host serves /v1/projects without the gateway prefix.
        if parsed.hostname == "agents.api.agora.io":
            path = path[len("/conversational-ai"):]
        return dict(path=path, method=method, base_url=base, json=_body(body),
                    headers=merged, params=query_params, request_options=options)

    @staticmethod
    def _parse(response):
        success = 200 <= response.status_code < 300
        try:
            data = response.json() if response.content else None
        except ValueError:
            data = response.text
            if success:
                # Every v3 endpoint returns JSON (or an empty body).
                raise V3ApiError(status_code=response.status_code, headers=dict(response.headers), body=data,
                                 raw_body=response.content, violation="response body is not valid JSON") from None
        if not success:
            error = PreconditionFailedError if response.status_code == 412 else V3ApiError
            raise error(status_code=response.status_code, headers=dict(response.headers), body=data, raw_body=response.content)
        if isinstance(data, dict) and "agent_session_id" in data:
            data = dict(data)
            if "created_at" in data and "create_ts" not in data:
                data["create_ts"] = data.pop("created_at")
            if isinstance(data.get("status"), str):
                data["status"] = data["status"].lower()
        elif isinstance(data, dict) and isinstance(data.get("data"), dict) and isinstance(data["data"].get("list"), list):
            items = data["data"]["list"]
            if any(isinstance(item, dict) and "agent_session_id" in item and isinstance(item.get("status"), str) and item["status"] != item["status"].lower() for item in items):
                data = {**data, "data": {**data["data"], "list": [
                    {**item, "status": item["status"].lower()} if isinstance(item, dict) and "agent_session_id" in item and isinstance(item.get("status"), str) else item
                    for item in items
                ]}}
        return RawResponse(data=data, headers=response.headers, status_code=response.status_code, response=response)

    def _request(self, method, path, *, body, headers, params, request_options):
        arguments = self._arguments(method, path, body, headers, params, request_options)
        self._print_request(arguments)
        try:
            # The shared client's remaining preflight checks (client headers,
            # HTTPX auth, required Authorization) concern client configuration.
            with _reclassify(V3ConfigurationError):
                try:
                    response = self.owner._client_wrapper.httpx_client.request(**arguments)
                except httpx.RequestError as exc:
                    raise _connection_error(exc, method) from exc
            return self._parse(response)
        except PreconditionFailedError as error:
            latest_path = path.split("/keys/")[0]
            error._latest = lambda: self._request("GET", latest_path, body=None, headers={}, params={}, request_options=_reload_options(request_options)).data
            raise

    def iter_pages(self, **kwargs):
        """Yield cursor pages for this resource; list() itself returns one typed wire page."""
        seen: set = set()
        while True:
            raw = self.with_raw_response.list(**kwargs)
            yield raw.data
            cursor = _next_cursor(raw, seen)
            if cursor is None:
                return
            kwargs["cursor"] = cursor

    def iter_all(self, **kwargs):
        for page in self.iter_pages(**kwargs):
            yield from page["data"]["list"]


def _reload_options(request_options):
    """Keep request context without replaying write preconditions on the reload."""
    options = dict(request_options or {})
    options["_strip_write_preconditions"] = True
    # Additional body parameters belong to the failed write. The reload is a
    # GET and must not carry that body into the fresh read.
    options.pop("additional_body_parameters", None)
    options["additional_headers"] = {
        key: value for key, value in options.get("additional_headers", {}).items()
        if key.lower() not in {"if-match", "if-none-match", "idempotency-key"}
    }
    return options


class AsyncResource(Resource):
    async def _request(self, method, path, *, body, headers, params, request_options):
        arguments = self._arguments(method, path, body, headers, params, request_options)
        self._print_request(arguments)
        try:
            with _reclassify(V3ConfigurationError):
                try:
                    response = await self.owner._client_wrapper.httpx_client.request(**arguments)
                except httpx.RequestError as exc:
                    raise _connection_error(exc, method) from exc
            return self._parse(response)
        except PreconditionFailedError as error:
            async def latest():
                response = await self._request("GET", path.split("/keys/")[0], body=None, headers={}, params={}, request_options=_reload_options(request_options))
                return response.data
            error._latest = latest
            raise

    async def iter_pages(self, **kwargs):
        seen: set = set()
        while True:
            raw = await self.with_raw_response.list(**kwargs)
            yield raw.data
            cursor = _next_cursor(raw, seen)
            if cursor is None:
                return
            kwargs["cursor"] = cursor

    async def iter_all(self, **kwargs):
        async for page in self.iter_pages(**kwargs):
            for item in page["data"]["list"]:
                yield item
