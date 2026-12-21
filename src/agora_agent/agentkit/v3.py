"""Stored-agent preview and strict mapping from existing immutable builders."""
from __future__ import annotations

import copy
import re
import time
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Iterable, List, Mapping, Optional, Union
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..v3 import PreconditionFailedError, V3ValidationError
from ..v3._transport import contract_violation
from ..v3.preview import preview_matches
from ..v3.types import DataPolicy, GracefulStop, NumberResponse, RtcEncryption, RtcGeofence
from .constants import AudioScenarioValue

_ASR_PROVIDER_LANGUAGE_VENDORS = {"assemblyai", "google", "microsoft", "sarvam", "speechmatics"}

if TYPE_CHECKING:
    from .agent import Agent


class UnsupportedFieldError(V3ValidationError):
    """Builder fields that have no stored-agent equivalent; ``fields`` lists them all."""

    fields: List[str]

    def __init__(self, fields: Iterable[str]) -> None:
        self.fields = sorted(set(fields))
        super().__init__("Unsupported v3 fields: " + ", ".join(self.fields))


class NumberNotFoundError(V3ValidationError, LookupError):
    """An E.164 number passed to number assignment is not registered in the project."""


class SecretRefNotSupportedError(V3ValidationError):
    """A secret reference was used on a path that cannot resolve it (v2 sessions)."""


class SecretRef(str):
    """A validated reference to a write-only project secret."""


def secret_ref(secret_set: str, key: str) -> SecretRef:
    pattern = r"[A-Za-z0-9_]{1,64}"
    if not isinstance(secret_set, str) or not re.fullmatch(pattern, secret_set):
        raise V3ValidationError("secret_set must contain 1-64 letters, digits, underscores")
    if not isinstance(key, str) or not re.fullmatch(pattern, key):
        raise V3ValidationError("key must contain 1-64 letters, digits, underscores")
    return SecretRef(f"$secrets.{secret_set}.{key}")


def guard_v2(value):
    if isinstance(value, str) and value.startswith("$secrets."):
        raise SecretRefNotSupportedError("secret_ref requires save() or an ephemeral session")
    if isinstance(value, Mapping):
        for item in value.values():
            guard_v2(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            guard_v2(item)
    elif hasattr(value, "model_dump"):
        guard_v2(value.model_dump(exclude_none=True))


def variable_definition(name, definition=None, **fields):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name):
        raise V3ValidationError("Variable name must match ^[a-z][a-z0-9_]{0,63}$")
    result = {**(definition or {}), **fields}
    unknown = set(result) - {"type", "required", "options", "extract", "description"}
    if unknown:
        raise V3ValidationError("Unknown variable fields: " + ", ".join(sorted(unknown)))
    if result.get("type") not in ("str", "int", "float", "bool", "date", "datetime"):
        raise V3ValidationError("Variable type must be str, int, float, bool, date or datetime")
    for key in ("extract", "required"):
        if key in result and not isinstance(result[key], bool):
            raise V3ValidationError(key + " must be a bool")
    description = result.get("description")
    if description is not None and (not isinstance(description, str) or len(description) > 2000):
        raise V3ValidationError("description must be a string of at most 2000 characters")
    if result.get("extract") and (not isinstance(description, str) or not description.strip()):
        raise V3ValidationError("Extracted variables require a nonempty description")
    if "options" in result:
        options = result["options"]
        if not isinstance(options, list) or not 1 <= len(options) <= 100:
            raise V3ValidationError("options must contain 1-100 unique primitive values")
        if any(not isinstance(v, (str, int, float, bool)) for v in options) or len({(bool if isinstance(v, bool) else str if isinstance(v, str) else float, v) for v in options}) != len(options):
            raise V3ValidationError("options must contain unique primitive values")
    return copy.deepcopy(result)


def dump(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(exclude_none=True)
    if isinstance(value, dict):
        return {k: dump(v) for k, v in value.items() if v is not None}
    if isinstance(value, (tuple, list)):
        return [dump(v) for v in value]
    return copy.deepcopy(value)


def module(config, category, errors):
    config = dump(config)
    params = dict(config.pop("params", {}) or {})
    if category == "tts" and config.get("vendor") == "minimax":
        preset_model = config.pop("_minimax_preset_model", None)
        if preset_model is not None:
            params.setdefault("model", preset_model)
        # Match Go and TypeScript: always send voice_setting.speed (default 1),
        # as in the documented managed MiniMax pipeline.
        voice_setting = params.get("voice_setting")
        voice_setting = dict(voice_setting) if isinstance(voice_setting, dict) else {}
        voice_setting.setdefault("speed", 1)
        params["voice_setting"] = voice_setting
    if category == "llm" and config.get("style") == "bedrock":
        config.setdefault("vendor", "amazon")
        if "region" in config:
            params.setdefault("region", config.pop("region"))
    if category == "avatar" and config.get("vendor") == "heygen":
        config["vendor"] = "liveavatar"
    vendor = config.get("vendor")
    if category == "asr":
        if "keywords" in config:
            params["keywords"] = config.pop("keywords")
        language = config.get("language", params.get("language"))
        # These recognizers require their provider language even when the
        # conversation uses a separate block-level interaction language.
        if vendor in _ASR_PROVIDER_LANGUAGE_VENDORS:
            if language is not None:
                params.setdefault("language", language)
        else:
            params.pop("language", None)
        if language is not None:
            config["language"] = language
        elif vendor in {"ares", "fengming"}:
            config["language"] = "en-US"
        endpoint = {"assemblyai": "ws_url", "speechmatics": "uri"}.get(vendor)
        if endpoint and endpoint in params:
            config.setdefault("url", params.pop(endpoint))
    if category == "llm" and (vendor == "gemini" or config.get("style") == "gemini") and config.get("url"):
        parts = urlsplit(config["url"])
        entries = parse_qsl(parts.query, keep_blank_values=True)
        for key, value in entries:
            if key == "key":
                config.setdefault("api_key", value)
                break
        query = [(key, value) for key, value in entries if key != "key"]
        config["url"] = urlunsplit(parts._replace(query=urlencode(query)))
    provider_fields = {
        ("asr", "rtzr"): ("client_id", "client_secret"),
        ("asr", "amazon"): ("access_key_id", "secret_access_key"),
        ("mllm", "vertexai"): ("api_key", "adc_credentials_string"),
        ("asr", "google"): ("adc_credentials_string",),
        ("asr", "microsoft"): ("key",),
        ("asr", "speechmatics"): ("key",),
        ("llm", "amazon"): ("api_key", "access_key", "secret_key"),
        ("tts", "amazon"): ("aws_access_key_id", "aws_secret_access_key"),
        ("tts", "google"): ("credentials",),
        ("tts", "sarvam"): ("api_subscription_key",),
        ("tts", "tencent"): ("secret_id", "secret_key"),
        **{("tts", name): ("key",) for name in ("elevenlabs", "microsoft", "minimax", "minimax_duplex")},
        ("avatar", "sensetime"): ("app_key",),
        ("avatar", "spatius"): ("spatius_api_key",),
    }.get((category, vendor), ("api_key",))
    fields = {}
    all_credentials = {"api_key", "key", "api_subscription_key", "app_key", "spatius_api_key", "access_key_id", "secret_access_key", "aws_access_key_id", "aws_secret_access_key", "access_key", "secret_key", "adc_credentials_string", "service_account", "credentials"}
    for source in (config, params):
        for field in tuple(source):
            if field not in all_credentials and field not in provider_fields:
                continue
            value = source.pop(field)
            target = field if field in provider_fields else provider_fields[0] if field in {"api_key", "key", "api_subscription_key"} and len(provider_fields) == 1 else None
            if target is None:
                errors.append(category + ".credential." + field)
            elif target in fields and fields[target] != value:
                errors.append(category + ".credential (multiple different " + target + " values)")
            else:
                fields[target] = value
    result = {"credential": {"mode": "byok", "fields": fields} if fields else {"mode": "managed"}}
    if config.pop("credential_mode", result["credential"]["mode"]) != result["credential"]["mode"]:
        errors.append(category + ".credential_mode")
    allowed = {
        "mllm": {"vendor", "model", "url", "headers", "max_history", "input_modalities", "output_modalities", "tools", "mcp_servers"},
        "asr": {"vendor", "url", "model", "language"},
        "llm": {"vendor", "url", "style", "model", "input_modalities", "output_modalities", "max_history", "failure_message", "tools", "mcp_servers", "headers"},
        "tts": {"vendor", "url", "skip_patterns", "headers"},
        "avatar": {"vendor", "url", "enabled"},
    }[category]
    # v2 provider serializers keep endpoints and ASR/LLM model choices in params.
    for field in ("url", "model"):
        if field in params and field in allowed:
            result[field] = params.pop(field)
    if "base_url" in params and "url" not in result:
        result["url"] = params.pop("base_url")
    if category == "mllm":
        config.pop("enable", None)
        known_ga_mllm = vendor in {"openai", "azure", "gemini", "vertexai", "openai_gpt_live", "xai"}
        if (len(fields) != 1) if known_ga_mllm else (len(fields) == 0):
            errors.append("mllm.credential")
        if vendor in {"gemini", "vertexai"} or not config.get("url"):
            config.pop("url", None)
        if vendor == "azure" and not config.get("url"):
            errors.append("mllm.url")
    if category == "avatar" and "enable" in config:
        config["enabled"] = config.pop("enable")
    for field, value in config.items():
        if field not in allowed:
            errors.append(category + "." + field)
        else:
            result[field] = value
    for tool in result.get("tools", []):
        tool.update(tool.pop("function", {}))
        tool.setdefault("execution", {"mode": "sync"})
    if category == "tts" and any(not isinstance(v, str) for v in result.get("skip_patterns", [])):
        errors.append("tts.skip_patterns (numeric v2 patterns have no confirmed v3 mapping)")
    if not fields:
        result.pop("url", None)
        for key in ("url", "base_url"):
            params.pop(key, None)
    if params:
        result["params"] = params
    return result


def _turn(config, errors):
    result = dump(config or {})
    result.pop("language", None)
    errors.extend("turn_detection." + key for key in result
                  if key not in {"speech_threshold", "start_of_speech", "end_of_speech", "interruption"})
    end = result.get("end_of_speech")
    wait = end.get("max_wait_ms") if isinstance(end, dict) else None
    if isinstance(wait, (int, float)) and wait != -1 and wait < 500:
        errors.append("turn_detection.end_of_speech.max_wait_ms")
    return result


# Providers that need explicit turn detection when the caller sets none.
_DEFAULT_REALTIME_TURN = {"rime": {"type": "server_vad"}, "gemini_duplex": {"type": "server_vad"}}
_SENSITIVITY = {f"{edge}_SENSITIVITY_{level.upper()}": level for edge in ("START", "END") for level in ("high", "low")}


def _realtime_turn(config, errors):
    result = dump(config or {})
    if not result:
        return {}
    if "mode" in result:
        mode = result["mode"]
        nested = result.get(f"{mode}_config")
        result = {**(nested if isinstance(nested, dict) else {}), "type": mode}
    cascaded_keys = {"speech_threshold", "start_of_speech", "end_of_speech", "interruption", "language"}
    if cascaded_keys.intersection(result):
        errors.append("turn_detection (cascaded turn detection cannot be used on realtime pipelines)")
        return {}
    for key in ("start_of_speech_sensitivity", "end_of_speech_sensitivity"):
        value = result.get(key)
        if isinstance(value, str):
            result[key] = _SENSITIVITY.get(value, value)
    return result


def build_body(agent, name=None):
    errors = []
    for field in ("sal", "pipeline_id"):
        if getattr(agent, "_" + field, None) is not None:
            errors.append(field)
    result = {"agent_name": name if name is not None else f"agent-{time.time_ns()}"}
    if not isinstance(result["agent_name"], str) or not result["agent_name"].strip():
        raise V3ValidationError("name must be nonempty")
    is_realtime = agent._mllm is not None
    if is_realtime:
        if any(getattr(agent, "_" + key, None) is not None for key in ("stt", "tts", "llm")):
            raise UnsupportedFieldError(["realtime cannot include cascaded stages (stt, llm, tts)"])
        mllm_config = dump(agent._mllm)
        mllm_turn = mllm_config.pop("turn_detection", None) if isinstance(mllm_config, dict) else None
        if mllm_turn is not None and agent._turn_detection is not None:
            errors.append("turn_detection (configure realtime turn detection on either the MLLM vendor or with_turn_detection, not both)")
        pipeline = {"mode": "realtime", "mllm": module(mllm_config, "mllm", errors)}
        raw_rt_turn = mllm_turn if mllm_turn is not None else agent._turn_detection
        vendor = pipeline["mllm"].get("vendor")
        rt_turn = _realtime_turn(raw_rt_turn, errors) or dict(_DEFAULT_REALTIME_TURN.get(vendor, {}))
        if vendor == "gemini_duplex" and rt_turn.get("type") != "server_vad":
            errors.append("turn_detection (Gemini Live Duplex supports server_vad only)")
        if rt_turn:
            pipeline["turn_detection"] = rt_turn
        if agent._avatar is not None:
            pipeline["avatar"] = module(agent._avatar, "avatar", errors)
        if agent._silence is not None:
            pipeline["silence_config"] = {**agent._silence, "enabled": True}
    else:
        pipeline = {"mode": "cascaded"}
        conversational = dump(agent._resolve_llm_config(platform=True)) or {}
        if conversational.pop("template_variables", None):
            errors.append("llm.template_variables (use with_variable)")
        td = _turn(agent._turn_detection, errors)
        if td:
            pipeline["turn_detection"] = td
        if conversational:
            pipeline["llm"] = module(conversational, "llm", errors)
        for source, target in (("stt", "asr"), ("tts", "tts"), ("avatar", "avatar")):
            value = getattr(agent, "_" + source, None)
            if target == "asr":
                language = agent._field_value(agent._turn_detection, "language")
                if value is not None or language is not None:
                    value = dump(value or {"vendor": "fengming" if getattr(agent._client, "area_scope", None) == "cn" else "ares"})
                    if language is not None:
                        if value.get("vendor") in _ASR_PROVIDER_LANGUAGE_VENDORS and value.get("language") is not None:
                            value.setdefault("params", {}).setdefault("language", value["language"])
                        value["language"] = language
            if value is not None:
                pipeline[target] = module(value, target, errors)
        if agent._silence is not None:
            pipeline["silence_config"] = {**agent._silence, "enabled": True}
    if agent._messages is not None:
        result["messages"] = agent.messages
    if agent._instructions is not None:
        result["instructions"] = agent._instructions
    if agent._greeting is not None:
        result["greeting"] = {"mode": "text", "text": agent._greeting, **agent._greeting_options}
    if agent._filler_words is not None:
        filler = dump(agent._filler_words)
        filler.setdefault("enabled", True)
        if isinstance(filler.get("trigger"), dict):
            filler["trigger"].setdefault("mode", "fixed_time")
        content = filler.get("content")
        if isinstance(content, dict) and content.get("mode") == "static":
            content.setdefault("selection_rule", "shuffle")
        result["filler_words"] = filler
    variables = getattr(agent, "_v3_variables", {})
    if variables:
        result["variables"] = copy.deepcopy(variables)
    if len(pipeline) > 1:
        result["pipeline"] = pipeline
    if errors:
        raise UnsupportedFieldError(errors)
    return result


_MUTABLE = {"agent_name", "instructions", "messages", "greeting", "variables", "pipeline", "filler_words"}


def require_stages(body):
    """Name the stages a new cascaded agent or session is missing. Updates may send only what changed."""
    pipeline = body.get("pipeline") or {}
    if pipeline.get("mode") != "cascaded":
        return
    missing = [stage for stage in ("llm", "tts") if stage not in pipeline]
    if missing:
        raise V3ValidationError(
            f"The agent is missing {' and '.join(stage.upper() for stage in missing)}. "
            f"Add {' and '.join(f'with_{stage}(...)' for stage in missing)}, or use with_mllm(...) for a realtime agent."
        )


def replacement_patch(previous, desired, category=None):
    """Clear readable stale keys recursively. Never echo IDs or credential metadata."""
    result = copy.deepcopy(desired)
    # Responses hide credential fields. Clear the known old vendor's field names
    # before merging a new vendor, so hidden write-only keys cannot survive.
    if isinstance(previous.get("credential"), dict) and isinstance(desired.get("credential"), dict) and desired["credential"].get("mode") == "byok":
        old_fields = {
            ("asr", "rtzr"): {"client_id", "client_secret"},
            ("asr", "amazon"): {"access_key_id", "secret_access_key"},
            ("mllm", "vertexai"): {"api_key", "adc_credentials_string"},
            ("asr", "google"): {"adc_credentials_string"},
            ("asr", "microsoft"): {"key"}, ("asr", "speechmatics"): {"key"},
            ("llm", "amazon"): {"api_key", "access_key", "secret_key"},
            ("tts", "amazon"): {"aws_access_key_id", "aws_secret_access_key"},
            ("tts", "google"): {"credentials"}, ("tts", "sarvam"): {"api_subscription_key"},
            ("tts", "tencent"): {"secret_id", "secret_key"},
            **{("tts", vendor): {"key"} for vendor in ("elevenlabs", "microsoft", "minimax", "minimax_duplex")},
            ("avatar", "sensetime"): {"app_key"}, ("avatar", "spatius"): {"spatius_api_key"},
        }.get((category, previous.get("vendor")), {"api_key"})
        result["credential"]["fields"] = {**{field: None for field in old_fields}, **result["credential"].get("fields", {})}
    if category == "pipeline" and previous.get("mode") == desired.get("mode"):
        # Provider headers are write-only, so the saved ones are invisible here.
        # Clear them when the new configuration sets none.
        for stage in ("llm", "tts", "mllm"):
            if isinstance(previous.get(stage), dict) and isinstance(result.get(stage), dict) and not result[stage].get("headers"):
                result[stage]["headers"] = None
    for key, old in previous.items():
        if category == "tts" and key == "model":
            # pipeline.tts.model is a read-only response field, so it is never patched.
            # tts.params.model is writable and reaches this function with another category.
            continue
        if key == "pipeline" and key not in result:
            # pipeline is optional and non-nullable on PATCH; omit to keep unchanged.
            continue
        if category == "pipeline" and key in {"llm", "tts", "mllm"} and key not in result:
            # The pipeline can't run without these stages, so leaving one out keeps the saved one.
            continue
        if category == "pipeline" and previous.get("mode") != desired.get("mode"):
            if desired.get("mode") == "realtime" and key in {"asr", "llm", "tts", "turn_detection", "silence_config"}:
                continue
            if desired.get("mode") == "cascaded" and key in {"mllm", "turn_detection", "silence_config"}:
                continue
        if key not in result:
            # A variable's `extract` is a boolean (default false) in the v3
            # schema; reset it with its default instead of a schema-invalid null.
            result[key] = False if category == "variable" and key == "extract" else None
        elif isinstance(old, dict) and isinstance(result[key], dict):
            if key == "credential":
                if result[key].get("mode") == "managed":
                    # Managed credentials have no fields. The API rejects
                    # "fields": null on PATCH /agents/{id}; {"mode": "managed"}
                    # replaces any previous BYOK credential as a whole.
                    result[key].pop("fields", None)
                continue  # Resolved credentials have read-only metadata and hide API keys.
            if (
                category == "pipeline"
                and desired.get("mode") == "realtime"
                and key == "turn_detection"
                and old.get("type") != result[key].get("type")
            ):
                # Switching realtime turn_detection.type replaces the variant as a whole.
                continue
            if category == "variables":
                next_category = "variable"  # one variable definition, whatever its name
            elif key in {"pipeline", "asr", "llm", "mllm", "tts", "avatar", "variables"}:
                next_category = key
            elif category == "tts" and key == "params":
                next_category = "params"
            else:
                next_category = category
            result[key] = replacement_patch(old, result[key], next_category)
    return result


def _require_etag(response):
    if not response.etag:
        raise contract_violation(response, "v3 response omitted ETag; refusing an unguarded update")
    return response.etag


def _require_client(agent, async_):
    from ..pool_client import Agora, AsyncAgora
    expected = AsyncAgora if async_ else Agora
    if not isinstance(agent._client, expected):
        raise TypeError("save_async requires AsyncAgora" if async_ else "save requires Agora")


def _keep_stored_name(body, name, stored):
    """Keep the stored name when the caller did not give one, instead of the generated placeholder."""
    return body if name is not None else {**body, "agent_name": stored["agent_name"]}


def _reject_preview(body, create_session):
    """Early access providers can't be saved. Raise before any request."""
    labels = list(dict.fromkeys(match.label for match in preview_matches(body.get("pipeline"))))
    if labels:
        verb = "is" if len(labels) == 1 else "are"
        raise V3ValidationError(
            f"{' and '.join(labels)} {verb} currently available for ephemeral sessions only. "
            f"Use agent.{create_session}(...) to start a session without saving the agent."
        )


def save(agent, *, name=None, agent_id=None) -> SavedAgent:
    _require_client(agent, False)
    body = build_body(agent, name)
    _reject_preview(body, "create_session")
    from ..v3.contract import _extras
    if agent_id is None:
        require_stages(body)
    _extras(body, saved=True)
    raw = agent._client.agents.with_raw_response
    if agent_id is None:
        response = raw.create(**body)
    else:
        previous = raw.get(agent_id=agent_id)
        old = {k: v for k, v in previous.data.items() if k in _MUTABLE}
        body = replacement_patch(old, _keep_stored_name(body, name, previous.data))
        response = raw.update(agent_id=agent_id, if_match=_require_etag(previous), **body)
    return SavedAgent(agent._client, response)


async def save_async(agent, *, name=None, agent_id=None) -> AsyncSavedAgent:
    _require_client(agent, True)
    body = build_body(agent, name)
    _reject_preview(body, "create_async_session")
    from ..v3.contract import _extras
    if agent_id is None:
        require_stages(body)
    _extras(body, saved=True)
    raw = agent._client.agents.with_raw_response
    if agent_id is None:
        response = await raw.create(**body)
    else:
        previous = await raw.get(agent_id=agent_id)
        old = {k: v for k, v in previous.data.items() if k in _MUTABLE}
        response = await raw.update(agent_id=agent_id, if_match=_require_etag(previous),
                                    **replacement_patch(old, _keep_stored_name(body, name, previous.data)))
    return AsyncSavedAgent(agent._client, response)


def _normalize(number):
    return re.sub(r"[\s().-]", "", number)


def _number_id(number):
    if isinstance(number, Mapping):
        return number["number_id"]
    if not isinstance(number, str) or not number.strip():
        raise V3ValidationError("number must be a number ID, E.164 string or v3 number object")
    return number


def _inbound_agent_id(data: Any) -> Optional[str]:
    inbound = data.get("inbound") if isinstance(data, Mapping) else None
    if not isinstance(inbound, Mapping):
        return None
    assigned = inbound.get("agent_id")
    if assigned is None:
        assigned = inbound.get("agent")
    return assigned if isinstance(assigned, str) and assigned else None


def _policy(max_call_duration_ms=None, max_call_duration_seconds=None, max_silence_duration_ms=None, call_policy=None):
    policy = copy.deepcopy(call_policy) if call_policy is not None else {}
    if not isinstance(policy, dict):
        raise V3ValidationError("call_policy must be a mapping")
    if max_call_duration_ms is not None and max_call_duration_seconds is not None:
        raise V3ValidationError("Supply either max_call_duration_ms or max_call_duration_seconds, not both")
    if max_call_duration_seconds is not None:
        if isinstance(max_call_duration_seconds, bool) or not isinstance(max_call_duration_seconds, int) or max_call_duration_seconds < 1:
            raise V3ValidationError("max_call_duration_seconds must be a positive integer")
        max_call_duration_ms = max_call_duration_seconds * 1000
    for key, value in (("max_call_duration_ms", max_call_duration_ms), ("max_silence_duration_ms", max_silence_duration_ms)):
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise V3ValidationError(key + " must be a positive integer")
            policy[key] = value
    from ..v3.contract import validate
    validate(policy, {"$ref": "#/components/schemas/InboundCallPolicy"}, "call_policy")
    return policy


def _freeze_json(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


class _SavedAgentBase:
    def __init__(self, client, response):
        self._client = client
        self.id: str = response.data["agent_id"]
        self.name: str = response.data["agent_name"]
        self.etag: Optional[str] = response.etag
        self._data = _freeze_json(response.data)
        self.raw = client.agents

    @property
    def data(self) -> Mapping[str, Any]:
        """Read-only response from save, get or update. Access never sends a request."""
        return self._data


class SavedAgent(_SavedAgentBase):
    def create_session(self, *, channel: str, agent_uid: Optional[Union[str, int]] = None, remote_uids: Optional[List[Union[str, int]]] = None,
                       name=None, client_reference=None, idle_timeout=None,
                       max_duration=None, labels=None, values=None, idempotency_key=None, token=None,
                       encryption: Optional[RtcEncryption] = None, audio_scenario: Optional[AudioScenarioValue] = None, graceful_stop: Optional[GracefulStop] = None, data_policy: Optional[DataPolicy] = None, geofence: Optional[RtcGeofence] = None, debug=None, warn=None):
        from .session_backend import create_session
        return create_session(self, channel=channel, agent_uid=agent_uid,
            remote_uids=remote_uids, name=name, client_reference=client_reference,
            idle_timeout=idle_timeout, max_duration=max_duration, labels=labels,
            values=values, idempotency_key=idempotency_key, token=token, encryption=encryption,
            audio_scenario=audio_scenario, graceful_stop=graceful_stop, data_policy=data_policy, geofence=geofence,
            debug=debug, warn=warn)

    def call(self, *, from_number: str, to: str, call_policy=None, **options):
        """Configure an outbound phone session; call start() to place the call."""
        from .session_backend import create_call
        return create_call(self, asynchronous=False, from_number=from_number, to=to, call_policy=call_policy, **options)

    @classmethod
    def get(cls, client, agent_id) -> SavedAgent:
        return cls(client, client.agents.with_raw_response.get(agent_id=agent_id))

    def update(self, config: Agent, *, name: Optional[str] = None) -> SavedAgent:
        """Save a replacement configuration to this ID, preserving its name."""
        if config._client is not self._client:
            raise V3ValidationError("SavedAgent.update requires a configuration bound to the same client")
        return config.save(name=self.name if name is None else name, agent_id=self.id)

    def delete(self):
        return self.raw.delete(agent_id=self.id)

    def list_numbers(self) -> List[NumberResponse]:
        """Scan project number pages and return numbers assigned to this agent."""
        return [
            number for number in self._client.numbers.iter_all(limit=100)
            if (number.get("inbound") or {}).get("agent_id") == self.id
        ]

    def _resolve_number(self, number):
        identifier = _number_id(number)
        if identifier.startswith("+"):
            cursor = None
            seen = set()
            while True:
                raw = self._client.numbers.with_raw_response.list(limit=100, cursor=cursor)
                page = raw.data
                for item in page["data"]["list"]:
                    if _normalize(item["number"]) == _normalize(identifier):
                        return item["number_id"]
                if not page.get("has_more"):
                    break
                cursor = page.get("next_cursor")
                if not cursor or cursor in seen:
                    raise contract_violation(raw, "Invalid or repeated number pagination cursor")
                seen.add(cursor)
            raise NumberNotFoundError(f"Number {identifier} not found in project {self._client.app_id}")
        return identifier

    def _assign(self, number, agent_id, policy):
        identifier = self._resolve_number(number)
        raw = self._client.numbers.with_raw_response
        for attempt in range(2):
            previous = raw.get(number_id=identifier)
            if agent_id is None:
                assigned = _inbound_agent_id(previous.data)
                if assigned is not None and assigned != self.id:
                    err = PreconditionFailedError(
                        status_code=412,
                        headers=previous.headers,
                        body={
                            "reason": "PreconditionFailed",
                            "detail": f"Number {identifier} is assigned to agent {assigned}, not {self.id}",
                        },
                    )
                    err._latest = lambda: raw.get(number_id=identifier).data
                    raise err
            inbound = {"agent_id": agent_id}
            if policy is not None:
                inbound["call_policy"] = policy
            try:
                return raw.update(number_id=identifier, if_match=_require_etag(previous), inbound=inbound).data
            except PreconditionFailedError:
                if attempt:
                    raise

    def assign_number(self, number, *, max_call_duration_ms=None, max_call_duration_seconds=None, max_silence_duration_ms=None, call_policy=None) -> NumberResponse:
        return self._assign(number, self.id, _policy(max_call_duration_ms=max_call_duration_ms, max_call_duration_seconds=max_call_duration_seconds, max_silence_duration_ms=max_silence_duration_ms, call_policy=call_policy))

    def unassign_number(self, number) -> NumberResponse:
        return self._assign(number, None, None)


class AsyncSavedAgent(_SavedAgentBase):
    def create_session(self, *, channel: str, agent_uid: Optional[Union[str, int]] = None, remote_uids: Optional[List[Union[str, int]]] = None,
                       name=None, client_reference=None, idle_timeout=None,
                       max_duration=None, labels=None, values=None, idempotency_key=None, token=None,
                       encryption: Optional[RtcEncryption] = None, audio_scenario: Optional[AudioScenarioValue] = None, graceful_stop: Optional[GracefulStop] = None, data_policy: Optional[DataPolicy] = None, geofence: Optional[RtcGeofence] = None, debug=None, warn=None):
        from .session_backend import create_session
        return create_session(self, asynchronous=True, channel=channel,
            agent_uid=agent_uid, remote_uids=remote_uids, name=name,
            client_reference=client_reference, idle_timeout=idle_timeout,
            max_duration=max_duration, labels=labels, values=values, idempotency_key=idempotency_key,
            token=token, encryption=encryption, audio_scenario=audio_scenario, graceful_stop=graceful_stop,
            data_policy=data_policy, geofence=geofence, debug=debug, warn=warn)

    create_async_session = create_session

    def call(self, *, from_number: str, to: str, call_policy=None, **options):
        """Configure an outbound phone session; call start() to place the call."""
        from .session_backend import create_call
        return create_call(self, asynchronous=True, from_number=from_number, to=to, call_policy=call_policy, **options)

    @classmethod
    async def get(cls, client, agent_id) -> AsyncSavedAgent:
        return cls(client, await client.agents.with_raw_response.get(agent_id=agent_id))

    async def update(self, config: Agent, *, name: Optional[str] = None) -> AsyncSavedAgent:
        """Save a replacement configuration to this ID, preserving its name."""
        if config._client is not self._client:
            raise V3ValidationError("AsyncSavedAgent.update requires a configuration bound to the same client")
        return await config.save_async(name=self.name if name is None else name, agent_id=self.id)

    async def delete(self):
        return await self.raw.delete(agent_id=self.id)

    async def list_numbers(self) -> List[NumberResponse]:
        """Scan project number pages and return numbers assigned to this agent."""
        return [
            number async for number in self._client.numbers.iter_all(limit=100)
            if (number.get("inbound") or {}).get("agent_id") == self.id
        ]

    async def _resolve_number(self, number):
        identifier = _number_id(number)
        if identifier.startswith("+"):
            cursor = None
            seen = set()
            while True:
                raw = await self._client.numbers.with_raw_response.list(limit=100, cursor=cursor)
                page = raw.data
                for item in page["data"]["list"]:
                    if _normalize(item["number"]) == _normalize(identifier):
                        return item["number_id"]
                if not page.get("has_more"):
                    break
                cursor = page.get("next_cursor")
                if not cursor or cursor in seen:
                    raise contract_violation(raw, "Invalid or repeated number pagination cursor")
                seen.add(cursor)
            raise NumberNotFoundError(f"Number {identifier} not found in project {self._client.app_id}")
        return identifier

    async def _assign(self, number, agent_id, policy):
        identifier = await self._resolve_number(number)
        raw = self._client.numbers.with_raw_response
        for attempt in range(2):
            previous = await raw.get(number_id=identifier)
            if agent_id is None:
                assigned = _inbound_agent_id(previous.data)
                if assigned is not None and assigned != self.id:
                    async def _reload():
                        return (await raw.get(number_id=identifier)).data
                    err = PreconditionFailedError(
                        status_code=412,
                        headers=previous.headers,
                        body={
                            "reason": "PreconditionFailed",
                            "detail": f"Number {identifier} is assigned to agent {assigned}, not {self.id}",
                        },
                    )
                    err._latest = _reload
                    raise err
            inbound = {"agent_id": agent_id}
            if policy is not None:
                inbound["call_policy"] = policy
            try:
                return (await raw.update(number_id=identifier, if_match=_require_etag(previous), inbound=inbound)).data
            except PreconditionFailedError:
                if attempt:
                    raise

    async def assign_number(self, number, *, max_call_duration_ms=None, max_call_duration_seconds=None, max_silence_duration_ms=None, call_policy=None) -> NumberResponse:
        return await self._assign(number, self.id, _policy(max_call_duration_ms=max_call_duration_ms, max_call_duration_seconds=max_call_duration_seconds, max_silence_duration_ms=max_silence_duration_ms, call_policy=call_policy))

    async def unassign_number(self, number) -> NumberResponse:
        return await self._assign(number, None, None)
