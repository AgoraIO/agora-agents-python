import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
import typing
import zlib

DEFAULT_EXPIRY_SECONDS = 86400
MAX_EXPIRY_SECONDS = 86400

#: Length Agora requires of both the App ID and the App Certificate.
AGORA_CREDENTIAL_LENGTH = 32

ROLE_PUBLISHER = 1
ROLE_SUBSCRIBER = 2


def _validate_expires_in(seconds: float) -> int:
    """Validate an ``expires_in`` value in seconds.

    - Raises :class:`ValueError` if ``seconds <= 0``.
    - Warns and caps at :data:`MAX_EXPIRY_SECONDS` if ``seconds > MAX_EXPIRY_SECONDS``.
    """
    import warnings

    if seconds <= 0:
        raise ValueError("expires_in must be between 1 and 86400 seconds (24h)")
    if seconds > MAX_EXPIRY_SECONDS:
        warnings.warn("agora-agent-sdk: expires_in capped at 24h (Agora max)", stacklevel=3)
        return MAX_EXPIRY_SECONDS
    return int(seconds)


def expires_in_hours(hours: float) -> int:
    """Convert hours to seconds for use as ``expires_in``.

    Parameters
    ----------
    hours : float
        Number of hours. Must be > 0 and result must not exceed 24 hours (86400 s).

    Returns
    -------
    int
        Equivalent seconds, capped at :data:`MAX_EXPIRY_SECONDS`.

    Raises
    ------
    ValueError
        If ``hours <= 0``.
    """
    return _validate_expires_in(hours * 3600)


def expires_in_minutes(minutes: float) -> int:
    """Convert minutes to seconds for use as ``expires_in``.

    Parameters
    ----------
    minutes : float
        Number of minutes. Must be > 0 and result must not exceed 24 hours (86400 s).

    Returns
    -------
    int
        Equivalent seconds, capped at :data:`MAX_EXPIRY_SECONDS`.

    Raises
    ------
    ValueError
        If ``minutes <= 0``.
    """
    return _validate_expires_in(minutes * 60)


class GenerateTokenOptions(typing.TypedDict, total=False):
    app_id: str
    app_certificate: str
    channel: str
    uid: int
    role: int
    expiry_seconds: int


class GenerateConvoAITokenOptions(typing.TypedDict, total=False):
    app_id: str
    app_certificate: str
    channel_name: str
    uid: typing.Union[int, str]
    token_expire: int
    privilege_expire: int


class GenerateClientTokenOptions(typing.TypedDict, total=False):
    app_id: str
    app_certificate: str
    channel_name: str
    uid: typing.Union[int, str]
    token_expire: int
    privilege_expire: int


# ---------------------------------------------------------------------------
# AccessToken2 implementation (mirrors Agora's official python3 source)
# https://github.com/AgoraIO/Tools/tree/feature/access-token2-convoai-stt-services/DynamicKey/AgoraDynamicKey/python3
# ---------------------------------------------------------------------------

def _pack_uint16(v: int) -> bytes:
    return struct.pack("<H", v)


def _pack_uint32(v: int) -> bytes:
    return struct.pack("<I", v)


def _pack_string(s: bytes) -> bytes:
    return _pack_uint16(len(s)) + s


def _pack_map_uint32(m: typing.Dict[int, int]) -> bytes:
    result = _pack_uint16(len(m))
    for k in sorted(m.keys()):
        result += _pack_uint16(k) + _pack_uint32(m[k])
    return result


def _build_access_token2(
    app_id: str,
    app_certificate: str,
    expire: int,
    services: typing.List[typing.Tuple[int, bytes]],
) -> str:
    """Build an AccessToken2 string with the given services.

    Parameters
    ----------
    app_id : str
        Agora App ID (32-char hex string).
    app_certificate : str
        Agora App Certificate (32-char hex string).
    expire : int
        Seconds from now until the token expires.
    services : list of (service_type, packed_service_bytes)
        Pre-packed service payloads.

    Returns
    -------
    str
        The AccessToken2 string prefixed with "007".
    """
    issue_ts = int(time.time())
    salt = secrets.SystemRandom().randint(1, 99999999)

    app_id_bytes = app_id.encode("utf-8")
    app_cert_bytes = app_certificate.encode("utf-8")

    # signing key = HMAC(HMAC(app_cert, issue_ts_packed), salt_packed)
    signing = hmac.new(_pack_uint32(issue_ts), app_cert_bytes, hashlib.sha256).digest()
    signing = hmac.new(_pack_uint32(salt), signing, hashlib.sha256).digest()

    signing_info = (
        _pack_string(app_id_bytes)
        + _pack_uint32(issue_ts)
        + _pack_uint32(expire)
        + _pack_uint32(salt)
        + _pack_uint16(len(services))
    )
    for _, svc_bytes in sorted(services, key=lambda service: service[0]):
        signing_info += svc_bytes

    signature = hmac.new(signing, signing_info, hashlib.sha256).digest()
    compressed = zlib.compress(_pack_string(signature) + signing_info)
    return "007" + base64.b64encode(compressed).decode("utf-8")


def _pack_service_rtc(channel_name: str, account: str, privileges: typing.Dict[int, int]) -> bytes:
    """Pack an RTC service payload (type=1)."""
    channel_bytes = channel_name.encode("utf-8")
    account_bytes = account.encode("utf-8") if account else b""
    return (
        _pack_uint16(1)  # ServiceRtc.kServiceType
        + _pack_map_uint32(privileges)
        + _pack_string(channel_bytes)
        + _pack_string(account_bytes)
    )


def _pack_service_rtm(user_id: str, privileges: typing.Dict[int, int]) -> bytes:
    """Pack an RTM service payload (type=2)."""
    user_id_bytes = user_id.encode("utf-8")
    return (
        _pack_uint16(2)  # ServiceRtm.kServiceType
        + _pack_map_uint32(privileges)
        + _pack_string(user_id_bytes)
    )


def _pack_service_convo_ai() -> bytes:
    """Pack the ConvoAI service payload (service type 9)."""
    return _pack_uint16(9) + _pack_map_uint32({})


def _require_valid_credentials(app_id: str, app_certificate: str) -> None:
    """Reject credentials Agora will not accept, before signing anything.

    Unlike the TypeScript and Go builders — which return an empty token and an
    explicit error respectively — the Python signing path HMACs whatever it is
    given, so a truncated or whitespace-padded value yields a well-formed token
    that the gateway rejects with an auth error naming neither field. Checking
    the lengths here turns that into a local failure that names the culprit.

    Credential values are never included in the message — only their lengths.
    """
    wrong = []
    for name, value in (("app_id", app_id), ("app_certificate", app_certificate)):
        if len(value) != AGORA_CREDENTIAL_LENGTH:
            wrong.append((name, value))
            continue
        if re.fullmatch(r"[0-9a-fA-F]{32}", value) is None:
            raise ValueError(
                f"Failed to build an Agora token: {name} must be a 32-character hexadecimal value."
            )
    if not wrong:
        return
    detail = " and ".join(f"{name} is {len(value)} characters" for name, value in wrong)
    raise ValueError(
        f"Failed to build an Agora token: app_id and app_certificate must each be exactly "
        f"{AGORA_CREDENTIAL_LENGTH} characters ({detail}). "
        "Check the values for stray whitespace or a truncated paste."
    )


def generate_rtc_token(
    app_id: str,
    app_certificate: str,
    channel: str,
    uid: int,
    role: int = ROLE_PUBLISHER,
    expiry_seconds: int = DEFAULT_EXPIRY_SECONDS,
) -> str:
    """Build a short-lived RTC token (AccessToken2).

    Parameters
    ----------
    app_id : str
        Agora App ID.
    app_certificate : str
        Agora App Certificate.
    channel : str
        Channel name.
    uid : int
        User ID (0 = any UID).
    role : int
        RTC role (ROLE_PUBLISHER or ROLE_SUBSCRIBER).
    expiry_seconds : int
        Token expiry in seconds (default 86400).

    Returns
    -------
    str
        The generated RTC token.
    """
    _require_valid_credentials(app_id, app_certificate)
    account = "" if uid == 0 else str(uid)
    privileges: typing.Dict[int, int] = {1: expiry_seconds}  # kPrivilegeJoinChannel
    if role == ROLE_PUBLISHER:
        privileges[2] = expiry_seconds  # kPrivilegePublishAudioStream
        privileges[3] = expiry_seconds  # kPrivilegePublishVideoStream
        privileges[4] = expiry_seconds  # kPrivilegePublishDataStream
    svc = _pack_service_rtc(channel, account, privileges)
    return _build_access_token2(app_id, app_certificate, expiry_seconds, [(1, svc)])


def generate_convo_ai_token(
    app_id: str,
    app_certificate: str,
    channel_name: str,
    uid: typing.Union[int, str],
    token_expire: int = DEFAULT_EXPIRY_SECONDS,
    privilege_expire: int = 0,
) -> str:
    """Build a combined RTC + RTM + ConvoAI token.

    The resulting token is used as: ``Authorization: agora token=<token>``

    Mirrors ``ConvoAITokenBuilder.build_token`` from the official Agora
    python3 token builder. The ConvoAI service (type ``9``) is required for
    ConvoAI REST API authentication:
    https://github.com/AgoraIO/Tools/blob/feature/access-token2-convoai-stt-services/DynamicKey/AgoraDynamicKey/python3/src/convoai_token_builder.py

    Parameters
    ----------
    app_id : str
        Agora App ID.
    app_certificate : str
        Agora App Certificate.
    channel_name : str
        The channel the agent will join (must match the start request).
    uid : int or str
        ConvoAI participant UID used for both the RTC account and RTM user ID.
    token_expire : int
        Seconds until the token expires (default 86400).
    privilege_expire : int
        Seconds until privileges expire; 0 means same as token_expire (default 0).

    Returns
    -------
    str
        The AccessToken2 string for use in the Authorization header.
    """
    _require_valid_credentials(app_id, app_certificate)
    priv_expire = privilege_expire if privilege_expire != 0 else token_expire
    account = uid if isinstance(uid, str) else _uid_to_account(uid)
    if not account.strip():
        raise ValueError("uid must be nonempty")

    rtc_privileges: typing.Dict[int, int] = {
        1: priv_expire,  # kPrivilegeJoinChannel
        2: priv_expire,  # kPrivilegePublishAudioStream
        3: priv_expire,  # kPrivilegePublishVideoStream
        4: priv_expire,  # kPrivilegePublishDataStream
    }
    rtc_svc = _pack_service_rtc(channel_name, account, rtc_privileges)

    rtm_privileges: typing.Dict[int, int] = {
        1: token_expire,  # kPrivilegeLogin
    }
    rtm_svc = _pack_service_rtm(account, rtm_privileges)
    convo_ai_svc = _pack_service_convo_ai()

    return _build_access_token2(
        app_id,
        app_certificate,
        token_expire,
        [(1, rtc_svc), (2, rtm_svc), (9, convo_ai_svc)],
    )


def generate_client_token(
    app_id: str,
    app_certificate: str,
    channel_name: str,
    uid: typing.Union[int, str],
    token_expire: int = DEFAULT_EXPIRY_SECONDS,
    privilege_expire: int = 0,
) -> str:
    """Build an RTC + RTM token for a front-end client.

    Use this in token routes that hand tokens to browsers or apps. The token
    joins the RTC channel as a publisher and logs in to RTM, the data channel
    for agent transcripts and state. It carries no ConvoAI service, so it cannot
    authenticate ConvoAI REST calls. Use :func:`generate_convo_ai_token` for
    server-side REST authentication and agent tokens instead.

    Parameters
    ----------
    app_id : str
        Agora App ID.
    app_certificate : str
        Agora App Certificate.
    channel_name : str
        The channel the client will join.
    uid : int or str
        The client's RTC UID or string user account. It is also the RTM user
        ID, so it must be nonzero and nonempty.
    token_expire : int
        Seconds until the token expires (default 86400).
    privilege_expire : int
        Seconds until RTC privileges expire; 0 means same as token_expire
        (default 0). RTM login keeps the token lifetime.

    Returns
    -------
    str
        The AccessToken2 string for the client.
    """
    _require_valid_credentials(app_id, app_certificate)
    account = uid if isinstance(uid, str) else _uid_to_account(uid)
    if account.strip("0") == "":
        raise ValueError("uid must be nonzero and nonempty: it is also the RTM user ID")
    priv_expire = privilege_expire if privilege_expire != 0 else token_expire
    rtc_privileges: typing.Dict[int, int] = {
        1: priv_expire,  # kPrivilegeJoinChannel
        2: priv_expire,  # kPrivilegePublishAudioStream
        3: priv_expire,  # kPrivilegePublishVideoStream
        4: priv_expire,  # kPrivilegePublishDataStream
    }
    return _build_access_token2(
        app_id,
        app_certificate,
        token_expire,
        [
            (1, _pack_service_rtc(channel_name, account, rtc_privileges)),
            (2, _pack_service_rtm(account, {1: token_expire})),  # kPrivilegeLogin
        ],
    )


def _uid_to_account(uid: int) -> str:
    if not isinstance(uid, int) or isinstance(uid, bool):
        raise TypeError("uid must be an int")
    return str(uid)


def _parse_numeric_uid(uid: str, label: str) -> int:
    if not uid.isdigit():
        raise ValueError(f"{label} must be a numeric RTC UID when auto-generating a ConvoAI token")
    return int(uid)
