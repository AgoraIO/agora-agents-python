"""Redaction for ``debug=True`` session logging.

The debug dump is routinely pasted into issues and chat threads, so it must
never carry a usable credential. Vendor API keys and RTC tokens live in the
request body, so both headers and bodies are masked.
"""

from __future__ import annotations

import typing
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

#: Full mask, also used between the first and last characters of a longer value.
#: Its length is fixed so it never reveals the length of the credential.
REDACTED = "********"

#: Values shorter than this are masked completely.
_MIN_PARTIAL_MASK_LENGTH = 12

#: Body fields whose values are credentials or account identifiers.
#:
#: Compared case-insensitively, and matched on both snake_case and camelCase
#: spellings so this keeps working if a caller hand-builds a config.
_SENSITIVE_BODY_KEYS = frozenset(
    {
        # Vendor credentials
        "api_key",
        "apikey",
        "key",
        "secret",
        "api_secret",
        "apisecret",
        "password",
        "access_key_id",
        "accesskeyid",
        "secret_access_key",
        "secretaccesskey",
        "adc_credentials_string",
        "adccredentialsstring",
        "credentials",
        "subscription_key",
        "subscriptionkey",
        # Agora credentials and account identifiers
        "token",
        "agora_token",
        "agoratoken",
        "authorization",
        "headers",
        "x-api-key",
        "cookie",
        "set-cookie",
        "appid",
        "app_id",
        "agora_appid",
        "agoraappid",
        "app_certificate",
        "appcertificate",
        "client_id",
        "clientid",
        "client_secret",
        "clientsecret",
        "customer_secret",
        "customersecret",
        "salt",
    }
)


#: Endings that mark a credential, compared without ``_`` or ``-``. ``max_tokens`` does not match.
_SENSITIVE_KEY_ENDINGS = ("key", "token", "secret", "password")

#: HTTP headers that are safe to log and useful for debugging. Every other value is masked.
_READABLE_HEADERS = frozenset(
    {
        "accept",
        "accept-encoding",
        "agora-feature",
        "agora-request-id",
        "cache-control",
        "connection",
        "content-encoding",
        "content-length",
        "content-type",
        "date",
        "etag",
        "host",
        "if-match",
        "if-none-match",
        "retry-after",
        "retry-after-ms",
        "server",
        "transfer-encoding",
        "user-agent",
        "vary",
        "x-fern-language",
        "x-fern-sdk-name",
        "x-fern-sdk-version",
        "x-request-id",
    }
)

_AUTH_SCHEMES = frozenset({"agora", "basic", "bearer", "token"})


def mask_credential(value: str) -> str:
    """Mask a credential, keeping its first and last characters so two keys can be told apart."""
    if not value:
        return value
    if len(value) < _MIN_PARTIAL_MASK_LENGTH:
        return REDACTED
    return f"{value[0]}{REDACTED}{value[-1]}"


def _mask_header(value: str) -> str:
    """Mask a header value, keeping a leading authorization scheme readable."""
    scheme, separator, credential = value.partition(" ")
    if not separator or scheme.lower() not in _AUTH_SCHEMES:
        return mask_credential(value)
    credential = credential.strip()
    if credential.lower().startswith("token="):
        credential = credential[len("token="):].strip('"')
    return f"{scheme} {mask_credential(credential)}"


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return lowered in _SENSITIVE_BODY_KEYS or lowered.replace("_", "").replace("-", "").endswith(_SENSITIVE_KEY_ENDINGS)


def redact_headers(headers: typing.Mapping[str, typing.Any]) -> typing.Dict[str, typing.Any]:
    """Copy headers, masking every value that is not known to be safe."""
    return {
        key: value if str(key).lower() in _READABLE_HEADERS else _mask_all(value, _mask_header)
        for key, value in headers.items()
    }


def _redact_url_credentials(value: str) -> str:
    """Mask user info and credential query values in a URL. Other strings are returned unchanged."""
    if "://" not in value:
        return value
    try:
        parts = urlsplit(value)
    except ValueError:
        return REDACTED
    if not parts.scheme or not parts.netloc:
        return value
    userinfo, at, host = parts.netloc.rpartition("@")
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    masked = [(key, mask_credential(item) if _is_sensitive_key(key) else item) for key, item in pairs]
    if not at and masked == pairs:
        return value
    query = urlencode(masked, safe="*") if masked != pairs else parts.query
    netloc = f"{REDACTED}@{host}" if at else parts.netloc
    return urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))


def redact_url(value: str) -> str:
    """Mask user info, credential query parameters and project IDs in an API URL."""
    parts = urlsplit(_redact_url_credentials(value))
    segments = parts.path.split("/")
    for index, segment in enumerate(segments):
        if segment != "projects":
            continue
        project_index = index + 1
        if project_index < len(segments) and segments[project_index] == "apps":
            project_index += 1
        if project_index < len(segments) and segments[project_index]:
            segments[project_index] = mask_credential(segments[project_index])
        break
    return urlunsplit((parts.scheme, parts.netloc, "/".join(segments), parts.query, parts.fragment))


def _mask_all(value: typing.Any, mask: typing.Callable[[str], str] = mask_credential) -> typing.Any:
    """Copy ``value``, masking everything inside it whatever its key names."""
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {key: _mask_all(item, mask) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_all(item, mask) for item in value]
    return None if value is None else REDACTED


def redact_secrets(value: typing.Any) -> typing.Any:
    """Deep-copy ``value`` with credentials masked.

    Longer credentials keep their first and last characters, so you can check
    which key was used without exposing it.

    Empty strings are left visible on purpose: ``""`` is the signature of an
    unset environment variable, and hiding it would disguise the exact
    misconfiguration the debug output exists to surface.

    Never mutates the input: the request that goes on the wire is untouched.
    """
    if isinstance(value, str):
        return _redact_url_credentials(value)
    if isinstance(value, (list, tuple)):
        redacted = [redact_secrets(item) for item in value]
        return tuple(redacted) if isinstance(value, tuple) else redacted
    if not isinstance(value, dict):
        return value
    result: typing.Dict[typing.Any, typing.Any] = {}
    for key, item in value.items():
        lowered = key.lower() if isinstance(key, str) else ""
        if lowered == "headers" and isinstance(item, dict):
            result[key] = redact_headers(item)
        elif lowered == "headers" and isinstance(item, str):
            result[key] = REDACTED if item else item  # A serialized headers map.
        elif lowered == "credential" and isinstance(item, dict):
            result[key] = {
                name: _mask_all(field) if isinstance(name, str) and name.lower() == "fields" else redact_secrets({name: field})[name]
                for name, field in item.items()
            }
        elif lowered == "authorization" and isinstance(item, str):
            result[key] = _mask_header(item)
        elif lowered == "secrets" or (lowered and _is_sensitive_key(lowered)):
            result[key] = _mask_all(item)
        else:
            result[key] = redact_secrets(item)
    return result


__all__ = ["REDACTED", "mask_credential", "redact_headers", "redact_secrets", "redact_url"]
