"""Validation shared by public session requests and AgentKit's internal adapter."""
import math
import re
import uuid

from .errors import V3ValidationError


def _object(value, allowed, field):
    if not isinstance(value, dict) or set(value) - allowed:
        raise V3ValidationError("Invalid " + field + " fields")


def _integer(value, minimum, maximum, field):
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise V3ValidationError(field + " is outside its supported integer range")


def validate_session(body):
    _object(body, {"agent_id", "agent", "transport", "values", "labels", "lifecycle", "data_policy"}, "session")
    transport = body["transport"]
    if not isinstance(transport, dict):
        raise V3ValidationError("transport must be an object")
    if transport.get("type") == "rtc":
        _validate_rtc_transport(transport)
    elif transport.get("type") == "telephony":
        _validate_telephony_transport(transport)
    else:
        raise V3ValidationError("Unsupported session transport type")
    if body.get("labels") is not None:
        if not isinstance(body["labels"], dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in body["labels"].items()):
            raise V3ValidationError("labels must map strings to strings")
    if body.get("values") is not None:
        if not isinstance(body["values"], dict) or any(not isinstance(k, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", k) or not isinstance(v, (str, int, float, bool)) or isinstance(v, float) and not math.isfinite(v) for k, v in body["values"].items()):
            raise V3ValidationError("values must map variable names to finite JSON primitives")
    if body.get("data_policy") is not None:
        policy = body["data_policy"]
        _object(policy, {"retention"}, "data_policy")
        if policy.get("retention", "30_days") not in {"30_days", "none"}:
            raise V3ValidationError("Unsupported retention")
    if body.get("lifecycle") is not None:
        life = body["lifecycle"]
        _object(life, {"idle_timeout_ms", "max_duration_ms", "graceful_stop"}, "lifecycle")
        for field, minimum in (("idle_timeout_ms", 0), ("max_duration_ms", 1000)):
            if field in life:
                _integer(life[field], minimum, 259200000, field)
        if life.get("idle_timeout_ms", 0) > life.get("max_duration_ms", 300000):
            raise V3ValidationError("idle_timeout_ms exceeds max_duration_ms")
        if life.get("graceful_stop") is not None:
            graceful = life["graceful_stop"]
            _object(graceful, {"enabled", "timeout_ms"}, "graceful_stop")
            if "enabled" in graceful and not isinstance(graceful["enabled"], bool):
                raise V3ValidationError("graceful_stop.enabled must be bool")
            if "timeout_ms" in graceful:
                _integer(graceful["timeout_ms"], 0, 120000, "graceful_stop.timeout_ms")


def _validate_rtc_transport(transport):
    _object(transport, {"type", "channel", "uid", "subscribe_uids", "token", "encryption", "audio_scenario", "geofence"}, "transport")
    channel = transport.get("channel")
    if not isinstance(channel, str) or not channel.strip() or not 1 <= len(channel.encode("utf-8")) <= 64:
        raise V3ValidationError("channel must contain 1-64 UTF-8 bytes")
    uid = transport.get("uid")
    subscribers = transport.get("subscribe_uids")

    def valid_uid(value, minimum):
        if type(value) is int:
            return minimum <= value <= 2147483647
        return isinstance(value, str) and value.strip() and len(value) <= 255

    if "uid" in transport and not valid_uid(uid, 0):
        raise V3ValidationError("Invalid RTC uid")
    if (not isinstance(subscribers, list) or len(subscribers) != 1 or not valid_uid(subscribers[0], 1)
            or subscribers[0] == "*" or re.fullmatch(r"0+", str(subscribers[0]))):
        raise V3ValidationError("subscribe_uids (remote_uids) must contain exactly one non-wildcard UID")
    def numeric(value):
        return str(value).isascii() and str(value).isdigit()

    if uid is not None and str(uid) != "0" and numeric(uid) != numeric(subscribers[0]):
        raise V3ValidationError("agent and subscriber must use the same UID type")
    if transport.get("geofence") is not None:
        fence = transport["geofence"]
        _object(fence, {"area", "exclude_area"}, "geofence")
        areas = {"global", "north_america", "europe", "asia", "india", "japan"}
        if fence.get("area") not in areas:
            raise V3ValidationError("Invalid geofence.area")
        if fence.get("exclude_area") is not None and (fence["area"] != "global" or fence["exclude_area"] not in areas - {"global"}):
            raise V3ValidationError("geofence.exclude_area is only supported with global area")
    if "token" in transport and not isinstance(transport["token"], str):
        raise V3ValidationError("RTC token must be a string")
    if transport.get("audio_scenario", "aiserver") not in {"aiserver", "chorus"}:
        raise V3ValidationError("Unsupported audio_scenario")
    if "encryption" in transport:
        enc = transport["encryption"]
        _object(enc, {"mode", "key", "salt"}, "encryption")
        if enc.get("mode") not in {"aes_128_xts", "aes_128_ecb", "aes_256_xts", "sm4_128_ecb", "aes_128_gcm", "aes_256_gcm", "aes_128_gcm2", "aes_256_gcm2"} or not isinstance(enc.get("key"), str) or not enc["key"]:
            raise V3ValidationError("Invalid RTC encryption mode or key")
        if enc["mode"].endswith("_gcm2") and not enc.get("salt"):
            raise V3ValidationError("RTC GCM2 requires salt")
        if enc.get("salt") is not None and (not isinstance(enc["salt"], str) or not re.fullmatch(r"[A-Za-z0-9+/]{43}=", enc["salt"])):
            raise V3ValidationError("Invalid RTC encryption salt")


def _validate_telephony_transport(transport):
    _object(transport, {"type", "from", "to", "call_policy"}, "telephony transport")
    source = transport.get("from")
    try:
        if not isinstance(source, str) or str(uuid.UUID(source)) != source.lower():
            raise V3ValidationError("invalid UUID")
    except (ValueError, AttributeError):
        raise V3ValidationError("telephony from must be a registered project number UUID") from None
    if not isinstance(transport.get("to"), str) or not re.fullmatch(r"\+[1-9][0-9]{1,14}", transport["to"]):
        raise V3ValidationError("telephony to must be an E.164 phone number")
    policy = transport.get("call_policy")
    if policy is None:
        return
    _object(policy, {"max_ring_duration_ms", "max_call_duration_ms", "max_silence_duration_ms", "end_call", "transfer_enabled", "transfer"}, "call_policy")
    for field, minimum, maximum in (
        ("max_ring_duration_ms", 3000, 120000),
        ("max_call_duration_ms", 1000, 259200000),
        ("max_silence_duration_ms", 5000, 259200000),
    ):
        if policy.get(field) is not None:
            _integer(policy[field], minimum, maximum, field)
    if policy.get("end_call") is not None:
        end = policy["end_call"]
        _object(end, {"on_user_request", "on_ai_assistant", "on_voicemail"}, "end_call")
        if any(not isinstance(v, bool) for v in end.values()):
            raise V3ValidationError("end_call settings must be bool")
    if "transfer_enabled" in policy and policy["transfer_enabled"] is not None and not isinstance(policy["transfer_enabled"], bool):
        raise V3ValidationError("transfer_enabled must be bool")
    if policy.get("transfer") is not None:
        rules = policy["transfer"]
        if not isinstance(rules, list) or len(rules) > 32:
            raise V3ValidationError("transfer must be a list of at most 32 rules")
        for rule in rules:
            _object(rule, {"to", "condition", "mode", "max_ring_duration_ms", "headers"}, "transfer rule")
            for req, max_len in (("to", 2048), ("condition", 4096)):
                val = rule.get(req)
                if not isinstance(val, str) or not 1 <= len(val) <= max_len:
                    raise V3ValidationError(f"transfer.{req} must be a 1-{max_len} character string")
            if rule.get("mode") is not None and rule["mode"] not in {"refer", "invite"}:
                raise V3ValidationError("transfer.mode must be refer or invite")
            if rule.get("max_ring_duration_ms") is not None:
                _integer(rule["max_ring_duration_ms"], 3000, 120000, "transfer.max_ring_duration_ms")
            if rule.get("headers") is not None:
                headers = rule["headers"]
                if not isinstance(headers, dict) or len(headers) > 32 or any(
                    not isinstance(k, str) or not isinstance(v, str) or len(v) > 4096 for k, v in headers.items()
                ):
                    raise V3ValidationError("transfer.headers must map at most 32 strings to strings of at most 4096 characters")
