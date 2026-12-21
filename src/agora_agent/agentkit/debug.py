"""Redaction for ``debug=True`` session logging.

The debug dump is routinely pasted into issues and chat threads, so it must
never carry a usable credential. Header redaction already exists in
``pool_client``; nothing redacted the request *body*, which is where vendor API
keys and RTC tokens live.
"""

from __future__ import annotations

import typing
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

#: Marker substituted for a redacted value.
REDACTED = "[REDACTED]"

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
    }
)


def _is_sensitive_key(key: str) -> bool:
    return key.lower() in _SENSITIVE_BODY_KEYS


def _is_sensitive_header_key(key: str) -> bool:
    key = key.lower()
    return _is_sensitive_key(key) or any(
        marker in key
        for marker in ("authorization", "api-key", "api_key", "token", "secret", "credential", "cookie")
    )


def redact_headers(headers: typing.Mapping[str, str]) -> typing.Dict[str, str]:
    """Copy headers while removing credentials from values."""
    result: typing.Dict[str, str] = {}
    for key, value in headers.items():
        if not value or not _is_sensitive_header_key(key):
            result[key] = value
        elif key.lower() == "authorization":
            scheme = value.split(maxsplit=1)[0].split("=", 1)[0]
            result[key] = f"{scheme} {REDACTED}" if scheme and scheme != value else REDACTED
        else:
            result[key] = REDACTED
    return result


def _redact_query_keys(value: str) -> str:
    """Strip credential query values from URL strings."""
    parts = urlsplit(value)
    if not parts.scheme or not parts.query:
        return value
    pairs = []
    changed = False
    for key, item in parse_qsl(parts.query, keep_blank_values=True):
        if _is_sensitive_key(key) and item:
            pairs.append((key, REDACTED))
            changed = True
        else:
            pairs.append((key, item))
    if not changed:
        return value
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(pairs), parts.fragment))


def redact_url(value: str) -> str:
    """Redact credentials in query parameters and project IDs in API paths."""
    parts = urlsplit(_redact_query_keys(value))
    segments = parts.path.split("/")
    for index, segment in enumerate(segments):
        if segment != "projects":
            continue
        project_index = index + 1
        if project_index < len(segments) and segments[project_index] == "apps":
            project_index += 1
        if project_index < len(segments) and segments[project_index]:
            segments[project_index] = REDACTED
        break
    return urlunsplit((parts.scheme, parts.netloc, "/".join(segments), parts.query, parts.fragment))


def _redact_all_values(mapping: typing.Mapping[typing.Any, typing.Any]) -> typing.Dict[typing.Any, typing.Any]:
    """Copy ``mapping``, redacting every non-empty value regardless of key name."""
    result: typing.Dict[typing.Any, typing.Any] = {}
    for key, item in mapping.items():
        if isinstance(item, str):
            result[key] = REDACTED if item else ""
        elif item is None:
            result[key] = None
        else:
            result[key] = REDACTED
    return result


def redact_secrets(value: typing.Any) -> typing.Any:
    """Deep-copy ``value``, replacing credential fields with :data:`REDACTED`.

    Empty strings are left visible on purpose: ``""`` is the signature of an
    unset environment variable, and hiding it behind ``[REDACTED]`` would
    disguise the exact misconfiguration the debug output exists to surface.

    Never mutates the input — the request that goes on the wire is untouched.
    """
    if isinstance(value, dict):
        result: typing.Dict[typing.Any, typing.Any] = {}
        for key, item in value.items():
            lowered = key.lower() if isinstance(key, str) else ""
            if lowered == "credential" and isinstance(item, dict):
                redacted_cred: typing.Dict[typing.Any, typing.Any] = {}
                for ckey, cval in item.items():
                    if isinstance(ckey, str) and ckey.lower() == "fields" and isinstance(cval, dict):
                        redacted_cred[ckey] = _redact_all_values(cval)
                    else:
                        redacted_cred[ckey] = redact_secrets(cval)
                result[key] = redacted_cred
            elif lowered == "secrets" and isinstance(item, dict):
                result[key] = _redact_all_values(item)
            elif isinstance(key, str) and _is_sensitive_key(key) and isinstance(item, str) and item:
                result[key] = REDACTED
            elif isinstance(item, str):
                result[key] = _redact_query_keys(item)
            else:
                result[key] = redact_secrets(item)
        return result
    if isinstance(value, (list, tuple)):
        redacted = [redact_secrets(item) for item in value]
        return type(value)(redacted) if isinstance(value, tuple) else redacted
    return value


__all__ = ["REDACTED", "redact_headers", "redact_secrets", "redact_url"]
