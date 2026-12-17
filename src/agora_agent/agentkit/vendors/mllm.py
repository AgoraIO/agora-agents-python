import json
import warnings
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlsplit, urlunsplit

from ...types.llm_tool import LlmTool
from ...types.mllm_turn_detection import MllmTurnDetection
from .base import BaseMLLM, McpServerInput, dump_config_models, ensure_mcp_transport
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator
from typing_extensions import Literal

MllmTurnDetectionConfig = MllmTurnDetection
MllmToolInput = Union[Dict[str, Any], LlmTool]


class GeminiLiveModels:
    """Supported Gemini Live model names."""

    LIVE_38 = "models/gemini-3.8-live"
    LIVE_38_EXTENDED_THINKING = "models/gemini-3.8-live-extended-thinking"
    #: Gemini Live preview voice model. Accepts ``thinking_level``.
    LIVE_4 = "gemini-4-live"
    #: Gemini Live preview translation model. Set ``translate_to`` to use it.
    LIVE_4_TRANSLATE = "gemini-4-live-translate"
    #: Gemini Live 1 preview voice model. Accepts ``thinking_level``.
    LIVE_1 = "models/gemini-live-1"


GEMINI_MLLM_DEFAULT_MODEL = GeminiLiveModels.LIVE_38
GEMINI_THINKING_LEVELS = ("low", "medium", "high")
GeminiThinkingLevel = Literal["low", "medium", "high"]
GEMINI_MLLM_URL = "https://generativelanguage.googleapis.com"

#: ``agora-feature`` value that routes a session to the preview endpoint for
#: the Gemini Live preview models. Re-exported as ``PreviewFeatures.GEMINI``.
GEMINI_PREVIEW_FEATURE = "gemini"
GEMINI_EAP_PREVIEW_FEATURE = GEMINI_PREVIEW_FEATURE  # Deprecated: use GEMINI_PREVIEW_FEATURE.


@dataclass(frozen=True)
class GeminiLiveModelSpec:
    """One row of :data:`GEMINI_LIVE_MODEL_TABLE`.

    Every model in the table uses the Gemini 3.8 Live builder: the Developer
    API host and the ``Puck`` default voice. Like every MLLM, the session is
    turned on through ``advanced_features.enable_mllm``, never ``mllm.enable``.

    ``preview`` is the ``agora-feature`` value that routes the session to the
    preview endpoint, or ``None`` for production. ``extended_thinking`` lets
    ``thinking_level`` through as ``mllm.params.thinking_level``.
    """

    preview: Optional[str] = None
    extended_thinking: bool = False


#: Gemini Live models the SDK knows, keyed by the name callers pass as ``model``.
#:
#: The model name alone picks the builder and the route. The preview rows are
#: served only by the preview endpoint.
GEMINI_LIVE_MODEL_TABLE: Dict[str, GeminiLiveModelSpec] = {
    GeminiLiveModels.LIVE_38: GeminiLiveModelSpec(),
    GeminiLiveModels.LIVE_38_EXTENDED_THINKING: GeminiLiveModelSpec(extended_thinking=True),
    GeminiLiveModels.LIVE_4: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE, extended_thinking=True),
    GeminiLiveModels.LIVE_4_TRANSLATE: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE),
    GeminiLiveModels.LIVE_1: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE, extended_thinking=True),
}


def resolve_gemini_live_model(model: str) -> Tuple[str, Optional[GeminiLiveModelSpec]]:
    """Return the stripped model name and its table row.

    A model missing from the table comes back with ``None``.
    """
    name = model.strip()
    return name, GEMINI_LIVE_MODEL_TABLE.get(name)


def gemini_live_preview_feature(model: Any) -> Optional[str]:
    """Return the ``agora-feature`` value a Gemini Live model needs, if any."""
    if not isinstance(model, str):
        return None
    spec = resolve_gemini_live_model(model)[1]
    return spec.preview if spec is not None else None


#: Gemini Live preview model names. Derived from
#: :data:`GEMINI_LIVE_MODEL_TABLE`; these are served only by the preview endpoint.
GEMINI_PREVIEW_MLLM_MODELS = frozenset(
    name for name in GEMINI_LIVE_MODEL_TABLE if gemini_live_preview_feature(name) == GEMINI_PREVIEW_FEATURE
)
GEMINI_EAP_MLLM_MODELS = GEMINI_PREVIEW_MLLM_MODELS  # Deprecated: use GEMINI_PREVIEW_MLLM_MODELS.


class OpenAIGPTLive(BaseMLLM):
    """OpenAI GPT Live v3 MLLM configuration."""

    model_config = ConfigDict(extra="forbid")
    api_key: str = Field(..., min_length=1, description="OpenAI API key")
    url: Optional[str] = None
    instructions: Optional[str] = None
    greeting: Optional[str] = None
    failure_message: Optional[str] = None
    input_modalities: Optional[List[str]] = None
    output_modalities: Optional[List[str]] = None
    messages: Optional[List[Dict[str, Any]]] = None
    mcp_servers: Optional[List[McpServerInput]] = None
    tools: Optional[List[MllmToolInput]] = None
    params: Optional[Dict[str, Any]] = None
    input_audio_transcription: Optional[Dict[str, Any]] = None
    turn_detection: Optional[Any] = None
    model: Optional[str] = Field(default=None, description="Defaults to gpt-live-1.")
    voice: Optional[str] = None
    prompt: Optional[str] = None
    base_url: Optional[str] = None
    path: Optional[str] = None
    alpha_selector: Optional[str] = None
    headers: Optional[str] = None
    output_idle_end_ms: Optional[int] = None
    input_idle_end_ms: Optional[int] = None
    output_silence_peak: Optional[int] = None
    output_sample_rate: Optional[int] = None
    output_buffer_ms: Optional[int] = None
    input_batch_ms: Optional[int] = None
    tool_enabled: Optional[bool] = None
    delegation: Optional[Literal["client", "responses"]] = None
    responses_model: Optional[str] = None
    interrupt_on_user_turn: Optional[bool] = None
    session_params: Optional[Dict[str, Any]] = None

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {"model": "gpt-live-1", **(self.params or {})}
        if self.instructions is not None:
            params["prompt"] = self.instructions
        for name in (
            "model", "voice", "prompt", "base_url", "path", "alpha_selector", "headers",
            "output_idle_end_ms", "input_idle_end_ms", "output_silence_peak", "output_sample_rate",
            "output_buffer_ms", "input_batch_ms", "tool_enabled", "delegation", "responses_model",
            "interrupt_on_user_turn", "session_params",
        ):
            value = getattr(self, name)
            if value is not None:
                params[name] = value
        if self.input_audio_transcription is not None or "input_audio_transcription" in params:
            raise ValueError("GPT Live v3 does not support input_audio_transcription")
        if self.turn_detection is not None or "turn_detection" in params:
            warnings.warn("GPT Live v3 ignores turn_detection; endpointing is internal", UserWarning, stacklevel=2)
            params.pop("turn_detection", None)
        if "delegation" in params and params["delegation"] not in ("client", "responses"):
            raise ValueError("GPT Live delegation must be client or responses")
        if "headers" in params:
            try:
                headers = json.loads(params["headers"])
            except (TypeError, ValueError) as exc:
                raise ValueError("GPT Live headers must be a JSON object string") from exc
            if not isinstance(headers, dict):
                raise ValueError("GPT Live headers must be a JSON object string")
        session = params.get("session_params", {})
        if not isinstance(session, dict):
            raise ValueError("GPT Live session_params must be an object")
        for name in ("model", "delegation", "audio", "instructions", "input"):
            if name in session:
                raise ValueError(f"GPT Live session_params cannot override {name}")
        url = self.url or (str(params.get("base_url", "wss://api.openai.com")).rstrip("/") + "/" + str(params.get("path", "/v1/live/sessions")).lstrip("/"))
        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname
        except ValueError as exc:
            raise ValueError("GPT Live url must be a full ws:// or wss:// endpoint") from exc
        if parsed.scheme not in ("ws", "wss") or not hostname:
            raise ValueError("GPT Live url must be a full ws:// or wss:// endpoint")
        if parsed.hostname == "api.openai.com" and parsed.path == "/v1/live":
            url = urlunsplit(parsed._replace(path="/v1/live/sessions"))
        config: Dict[str, Any] = {"vendor": "openai_gpt_live", "api_key": self.api_key, "url": url, "params": params}
        for name in ("failure_message", "input_modalities", "output_modalities", "messages"):
            value = getattr(self, name)
            if value is not None:
                config[name] = value
        if self.greeting is not None:
            config["greeting_message"] = self.greeting
        _add_tool_configs(config, self.mcp_servers, self.tools)
        return config


def _add_tool_configs(
    config: Dict[str, Any],
    mcp_servers: Optional[List[McpServerInput]],
    tools: Optional[List[MllmToolInput]],
) -> None:
    if mcp_servers is not None:
        config["mcp_servers"] = ensure_mcp_transport(mcp_servers)
    if tools is not None:
        config["tools"] = dump_config_models(tools)


class FishAudioRealtimeModels:
    """Supported Fish Audio Realtime model names."""

    #: Fish Realtime-1 Mini (preview).
    MINI = "realtime-1-mini"


#: Fish Audio Realtime WebSocket URL (the default for :class:`FishAudioRealtime`).
FISH_AUDIO_REALTIME_URL = "wss://api.fish.audio/v1/realtime"
_FISH_AUDIO_REALTIME_DEFAULT_MODEL = FishAudioRealtimeModels.MINI
# An empty object turns caller transcripts on; Fish always transcribes with its own
# model. The Agora start request needs the object present (a missing key or null
# gives no caller transcripts) until product makes transcription on by default, so
# FishAudioRealtime always sends it and does not let callers set it.
_FISH_AUDIO_REALTIME_DEFAULT_INPUT_AUDIO_TRANSCRIPTION: Dict[str, Any] = {}


def _is_fish_audio_preview_model(model: Any) -> bool:
    return isinstance(model, str) and model == _FISH_AUDIO_REALTIME_DEFAULT_MODEL


class OpenAIRealtimeOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="OpenAI API key")
    model: Optional[str] = Field(default=None, description="Model name (e.g., gpt-4o-realtime-preview)")
    voice: Optional[str] = Field(default=None, description="Voice identifier")
    instructions: Optional[str] = Field(default=None, description="System instructions")
    input_audio_transcription: Optional[Dict[str, Any]] = Field(default=None, description="Audio transcription settings")
    url: str = Field(
        default="wss://api.openai.com/v1/realtime",
        description="OpenAI Realtime WebSocket URL",
    )
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    input_modalities: Optional[List[str]] = Field(default=None, description="Input modalities")
    output_modalities: Optional[List[str]] = Field(default=None, description="Output modalities")
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    params: Optional[Dict[str, Any]] = Field(default=None, description="Additional parameters")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(default=None, description="MLLM turn detection configuration")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)


class OpenAIRealtime(OpenAIRealtimeOptions, BaseMLLM):
    def to_config(self) -> Dict[str, Any]:
        config: Dict[str, Any] = {
            "vendor": "openai",
            "api_key": self.api_key,
            "url": self.url,
        }

        if (
            self.model is not None
            or self.params is not None
            or self.voice is not None
            or self.instructions is not None
            or self.input_audio_transcription is not None
        ):
            inner_params: Dict[str, Any] = {}
            if self.model is not None:
                inner_params["model"] = self.model
            if self.params is not None:
                inner_params.update(self.params)
            if self.voice is not None:
                inner_params["voice"] = self.voice
            if self.instructions is not None:
                inner_params["instructions"] = self.instructions
            if self.input_audio_transcription is not None:
                inner_params["input_audio_transcription"] = self.input_audio_transcription
            config["params"] = inner_params
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.input_modalities is not None:
            config["input_modalities"] = self.input_modalities
        if self.output_modalities is not None:
            config["output_modalities"] = self.output_modalities
        if self.messages is not None:
            config["messages"] = self.messages
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection
        _add_tool_configs(config, self.mcp_servers, self.tools)

        return config


class FishAudioRealtime(OpenAIRealtime):
    """Fish Audio Realtime MLLM vendor (preview).

    Fish Realtime-1 Mini speaks the OpenAI Realtime protocol, so the REST body
    is identical to ``OpenAIRealtime`` with the Fish URL (``mllm.vendor`` is
    ``"openai"``). Preview routing is detected from that resolved body. Caller
    transcripts are on by default; Fish transcribes with its own model and
    delivers one transcript per completed turn.
    """

    api_key: str = Field(..., description="Fish Audio API key")
    voice: str = Field(..., description="Fish voice ID")  # type: ignore[assignment]
    model: str = Field(default=_FISH_AUDIO_REALTIME_DEFAULT_MODEL, description="Fish Realtime model")  # type: ignore[assignment]
    url: str = Field(default=FISH_AUDIO_REALTIME_URL, description="Fish Realtime WebSocket URL")
    # Inherited from OpenAIRealtime so isinstance and the wire body stay identical.
    # Not settable: the validator below rejects it and the default is always sent.
    input_audio_transcription: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: dict(_FISH_AUDIO_REALTIME_DEFAULT_INPUT_AUDIO_TRANSCRIPTION),
        description="Not configurable; caller transcripts are always on",
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_input_audio_transcription(cls, data: Any) -> Any:
        if isinstance(data, dict) and "input_audio_transcription" in data:
            raise ValueError(
                "input_audio_transcription is not configurable for FishAudioRealtime; "
                "caller transcripts are on by default and Fish uses its own transcription model"
            )
        return data

    @field_validator("voice")
    @classmethod
    def _voice_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("voice must be a non-empty Fish voice ID")
        return value


class SonioxOmnioModels:
    """Supported Soniox Omnio model names."""

    #: Soniox Omnio v1 (the default).
    V1 = "omnio-v1"


#: Soniox Omnio WebSocket URL (the default for :class:`SonioxOmnio`).
SONIOX_OMNIO_URL = "wss://interactions-rt.soniox.com/v1/interactions-websocket"
_SONIOX_OMNIO_DEFAULT_MODEL = SonioxOmnioModels.V1
_SONIOX_OMNIO_DEFAULT_VOICE = "Emma"
# Omnio decides end of turn and transcribes callers itself.
_SONIOX_OMNIO_UNSUPPORTED_PARAMS = {
    "turn_detection": "Omnio handles turn-taking itself",
    "input_audio_transcription": "Omnio transcribes the caller with its own model",
}


class SonioxOmnio(BaseMLLM):
    """Soniox Omnio speech-to-speech MLLM vendor.

    Sends ``mllm.vendor: "soniox"``. Soniox Omnio is served through Agora's
    preview endpoint, so sessions route there with
    ``agora-feature: avatar-actions``. Omnio decides end of turn itself, so
    there is no ``turn_detection`` or ``input_audio_transcription`` option.

    Empty or whitespace-only ``voice``, ``model`` and ``url`` fall back to
    the defaults. ``params`` entries are sent in ``mllm.params`` unchanged
    (typed options win on conflict); Soniox ignores fields it does not
    recognise. ``speed`` accepts 0.7 to 1.3 and Soniox rejects other values.
    """

    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Soniox API key")
    voice: str = Field(default=_SONIOX_OMNIO_DEFAULT_VOICE, description="Soniox Omnio voice")
    model: str = Field(default=_SONIOX_OMNIO_DEFAULT_MODEL, description="Soniox Omnio model")
    url: str = Field(default=SONIOX_OMNIO_URL, description="Soniox Omnio WebSocket URL")
    instructions: Optional[str] = Field(
        default=None, description="System prompt, sent as the first system message in mllm.messages"
    )
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    single_language: Optional[bool] = Field(
        default=None, description="Keep the whole call in the initial language"
    )
    initial_language: Optional[str] = Field(default=None, description="Initial language code, e.g. 'en'")
    language_hints: Optional[List[str]] = Field(default=None, description="Expected language codes")
    speed: Optional[float] = Field(default=None, description="Speech speed; Soniox accepts 0.7 to 1.3")
    params: Optional[Dict[str, Any]] = Field(default=None, description="Additional parameters")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)

    @field_validator("api_key")
    @classmethod
    def _api_key_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("api_key must be a non-empty Soniox API key")
        return value

    @field_validator("voice", "model", "url", mode="before")
    @classmethod
    def _blank_uses_default(cls, value: Any, info: ValidationInfo) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return {
                "voice": _SONIOX_OMNIO_DEFAULT_VOICE,
                "model": _SONIOX_OMNIO_DEFAULT_MODEL,
                "url": SONIOX_OMNIO_URL,
            }[info.field_name or ""]
        return value

    @field_validator("params")
    @classmethod
    def _reject_unsupported_params(cls, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        for name, reason in _SONIOX_OMNIO_UNSUPPORTED_PARAMS.items():
            if value is not None and name in value:
                raise ValueError(f"SonioxOmnio does not support params.{name}; {reason}")
        return value

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.params or {})
        params["model"] = self.model
        params["voice"] = self.voice
        for name in ("single_language", "initial_language", "language_hints", "speed"):
            value = getattr(self, name)
            if value is not None:
                params[name] = value

        config: Dict[str, Any] = {
            "vendor": "soniox",
            "url": self.url,
            "api_key": self.api_key,
        }
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        messages: List[Dict[str, Any]] = []
        if self.instructions is not None:
            messages.append({"role": "system", "content": self.instructions})
        if self.messages is not None:
            messages.extend(self.messages)
        if messages:
            config["messages"] = messages
        config["params"] = params
        _add_tool_configs(config, self.mcp_servers, self.tools)
        return config


#: Rime Prism WebSocket URL (the default for :class:`RimePrism`).
RIME_PRISM_URL = "wss://prism.api.rime.ai/v1/realtime"
_RIME_PRISM_DEFAULT_VOICE = "aurora"
_RIME_PRISM_DEFAULT_TURN_DETECTION: Dict[str, Any] = {"mode": "server_vad"}


class RimePrism(BaseMLLM):
    """Rime Prism speech-to-speech MLLM vendor.

    Sends ``mllm.vendor: "rime"``. Rime Prism is served through Agora's
    preview endpoint, so sessions route there with
    ``agora-feature: avatar-actions``. Prism waits for the caller to finish
    speaking; short backchannels such as "mm-hm" do not cut its reply, while
    an explicit interruption such as "wait, stop" does.

    An empty or whitespace-only ``url`` falls back to :data:`RIME_PRISM_URL`.
    The voice is ``voice`` if non-blank, else ``params["voice"]`` if it is a
    non-blank string, else ``aurora``. ``turn_detection`` defaults to
    ``{"mode": "server_vad"}``. The session parameter
    ``mllm_direct_audio`` (set through ``parameters``) sends caller audio
    straight to Prism for lower latency; it only applies with
    ``server_vad`` turn detection. ``params`` entries are merged into
    ``mllm.params`` (typed options win on conflict).
    """

    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Rime API key")
    url: str = Field(default=RIME_PRISM_URL, description="Rime Prism WebSocket URL")
    voice: Optional[str] = Field(
        default=None,
        description='Rime Prism voice. Defaults to "aurora" when neither voice nor params["voice"] is set',
    )
    instructions: Optional[str] = Field(
        default=None, description="System prompt, sent as the first system message in mllm.messages"
    )
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(
        default=None,
        description='MLLM turn detection configuration; defaults to {"mode": "server_vad"}',
    )
    params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Prism session fields")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)

    @model_validator(mode="before")
    @classmethod
    def _api_key_required(cls, data: Any) -> Any:
        if isinstance(data, dict):
            key = data.get("api_key")
            if not isinstance(key, str) or not key.strip():
                raise ValueError("RimePrism requires api_key")
        return data

    @field_validator("url", mode="before")
    @classmethod
    def _blank_url_uses_default(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return RIME_PRISM_URL
        return value

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.params or {})
        param_voice = params.get("voice")
        if self.voice is not None and self.voice.strip():
            params["voice"] = self.voice
        elif isinstance(param_voice, str) and param_voice.strip():
            params["voice"] = param_voice
        else:
            params["voice"] = _RIME_PRISM_DEFAULT_VOICE

        config: Dict[str, Any] = {
            "vendor": "rime",
            "url": self.url,
            "api_key": self.api_key,
        }
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        messages: List[Dict[str, Any]] = []
        if self.instructions is not None:
            messages.append({"role": "system", "content": self.instructions})
        if self.messages is not None:
            messages.extend(self.messages)
        if messages:
            config["messages"] = messages
        config["params"] = params
        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection
        else:
            config["turn_detection"] = dict(_RIME_PRISM_DEFAULT_TURN_DETECTION)
        _add_tool_configs(config, self.mcp_servers, self.tools)
        return config


class AzureOpenAIRealtimeOptions(BaseModel):
    """Azure OpenAI Realtime MLLM vendor (`mllm.vendor`: ``azure``)."""

    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Azure OpenAI API key")
    url: str = Field(..., description="Azure OpenAI Realtime WebSocket URL")
    model: Optional[str] = Field(default=None, description="Azure OpenAI Realtime model or deployment name")
    voice: Optional[str] = Field(default=None, description="Voice identifier")
    instructions: Optional[str] = Field(default=None, description="System instructions")
    input_audio_transcription: Optional[Dict[str, Any]] = Field(
        default=None, description="Audio transcription settings"
    )
    max_history: Optional[int] = Field(
        default=None, gt=0, description="Number of conversation history messages to cache"
    )
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    output_modalities: Optional[List[str]] = Field(default=None, description="Output modalities")
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    params: Optional[Dict[str, Any]] = Field(default=None, description="Additional Azure OpenAI parameters")
    turn_detection: MllmTurnDetectionConfig = Field(..., description="MLLM turn detection configuration")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)


class AzureOpenAIRealtime(AzureOpenAIRealtimeOptions, BaseMLLM):
    """Azure OpenAI Realtime MLLM vendor (`mllm.vendor`: ``azure``)."""

    def to_config(self) -> Dict[str, Any]:
        inner_params: Dict[str, Any] = dict(self.params or {})
        if self.model is not None:
            inner_params["model"] = self.model
        if self.voice is not None:
            inner_params["voice"] = self.voice
        if self.instructions is not None:
            inner_params["instructions"] = self.instructions
        if self.input_audio_transcription is not None:
            inner_params["input_audio_transcription"] = self.input_audio_transcription

        config: Dict[str, Any] = {
            "vendor": "azure",
            "api_key": self.api_key,
            "url": self.url,
        }
        if inner_params:
            config["params"] = inner_params
        if self.max_history is not None:
            config["max_history"] = self.max_history
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.output_modalities is not None:
            config["output_modalities"] = self.output_modalities
        if self.messages is not None:
            config["messages"] = self.messages
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        config["turn_detection"] = self.turn_detection
        _add_tool_configs(config, self.mcp_servers, self.tools)
        return config


# xAI MLLM: use XaiGrok (product name, mllm.vendor "xai"). Do not use XaiRealtime—that name
# is deprecated and reserved naming for future XaiSTT / XaiTTS cascading vendors.


class XaiGrokOptions(BaseModel):
    """xAI Grok MLLM vendor (`mllm.vendor`: ``xai``)."""

    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="xAI API key")
    url: str = Field(default="wss://api.x.ai/v1/realtime", description="xAI Realtime WebSocket URL")
    voice: Optional[str] = Field(default=None, description="Voice identifier (e.g., eve or rex)")
    language: Optional[str] = Field(default=None, description="Language code (e.g., en)")
    sample_rate: Optional[int] = Field(default=None, description="Audio sample rate in Hz")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    input_modalities: Optional[List[str]] = Field(default=None, description="Input modalities")
    output_modalities: Optional[List[str]] = Field(default=None, description="Output modalities")
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    params: Optional[Dict[str, Any]] = Field(default=None, description="Additional xAI parameters")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(default=None, description="MLLM turn detection configuration")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)


class XaiGrok(XaiGrokOptions, BaseMLLM):
    """xAI Grok MLLM vendor (`mllm.vendor`: ``xai``)."""

    def to_config(self) -> Dict[str, Any]:
        inner_params: Dict[str, Any] = dict(self.params or {})
        if self.voice is not None:
            inner_params["voice"] = self.voice
        if self.language is not None:
            inner_params["language"] = self.language
        if self.sample_rate is not None:
            inner_params["sample_rate"] = self.sample_rate

        config: Dict[str, Any] = {
            "vendor": "xai",
            "api_key": self.api_key,
            "url": self.url,
            "params": inner_params,
        }

        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.input_modalities is not None:
            config["input_modalities"] = self.input_modalities
        if self.output_modalities is not None:
            config["output_modalities"] = self.output_modalities
        if self.messages is not None:
            config["messages"] = self.messages
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection
        _add_tool_configs(config, self.mcp_servers, self.tools)

        return config


class VertexAIOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = Field(..., description="Model name")
    url: Optional[str] = Field(default=None, description="WebSocket URL")
    project_id: str = Field(..., description="Google Cloud project ID")
    location: str = Field(..., description="Google Cloud location/region")
    adc_credentials_string: str = Field(..., description="Application Default Credentials JSON string")
    instructions: Optional[str] = Field(default=None, description="System instructions")
    voice: Optional[str] = Field(default=None, description="Voice name (e.g., Aoede, Charon)")
    affective_dialog: Optional[bool] = Field(default=None, description="Enable affective dialog")
    proactive_audio: Optional[bool] = Field(default=None, description="Enable proactive audio")
    transcribe_agent: Optional[bool] = Field(default=None, description="Transcribe agent speech")
    transcribe_user: Optional[bool] = Field(default=None, description="Transcribe user speech")
    http_options: Optional[Dict[str, Any]] = Field(default=None, description="HTTP options")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    input_modalities: Optional[List[str]] = Field(default=None, description="Input modalities")
    output_modalities: Optional[List[str]] = Field(default=None, description="Output modalities")
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional parameters")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(default=None, description="MLLM turn detection configuration")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)


class VertexAI(VertexAIOptions, BaseMLLM):
    def to_config(self) -> Dict[str, Any]:
        # additional_params spread first so that explicit fields always win,
        # matching the TypeScript SDK.
        inner_params: Dict[str, Any] = dict(self.additional_params or {})
        inner_params["model"] = self.model
        inner_params["project_id"] = self.project_id
        inner_params["location"] = self.location
        inner_params["adc_credentials_string"] = self.adc_credentials_string
        if self.instructions is not None:
            inner_params["instructions"] = self.instructions
        if self.voice is not None:
            inner_params["voice"] = self.voice
        if self.affective_dialog is not None:
            inner_params["affective_dialog"] = self.affective_dialog
        if self.proactive_audio is not None:
            inner_params["proactive_audio"] = self.proactive_audio
        if self.transcribe_agent is not None:
            inner_params["transcribe_agent"] = self.transcribe_agent
        if self.transcribe_user is not None:
            inner_params["transcribe_user"] = self.transcribe_user
        if self.http_options is not None:
            inner_params["http_options"] = self.http_options

        config: Dict[str, Any] = {
            "vendor": "vertexai",
            "url": self.url if self.url is not None else "",
            "params": inner_params,
        }
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.input_modalities is not None:
            config["input_modalities"] = self.input_modalities
        if self.output_modalities is not None:
            config["output_modalities"] = self.output_modalities
        if self.messages is not None:
            config["messages"] = self.messages
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection
        _add_tool_configs(config, self.mcp_servers, self.tools)

        return config


_GEMINI_DUPLEX_MODEL_NAMES = frozenset({"models/gemini-live-duplex-1", "gemini-live-duplex-1"})


class GeminiLiveOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Google API key")
    model: str = Field(default="models/gemini-3.8-live", description="Gemini Live model name")
    thinking_level: Optional[GeminiThinkingLevel] = Field(
        default=None,
        description=(
            "Reasoning budget (low, medium, high), sent as params.thinking_level for models that support it: "
            "models/gemini-3.8-live-extended-thinking and the gemini-4-live and models/gemini-live-1 preview models. Omitted when unset"
        ),
    )
    language_codes: Optional[List[str]] = Field(default=None, description="Languages for Gemini 3.8")
    translate_to: Optional[str] = Field(
        default=None,
        description=(
            "Sent as params.translate_to. Switches a translation model such as the gemini-4-live-translate preview model to speech "
            "translation. Codes are a vendor allow-list the SDK does not validate: es and pt-BR work, es-ES does "
            "not. A rejected code closes the session with a 1007."
        ),
    )
    echo_target_language: Optional[bool] = Field(
        default=None, description="Sent as params.echo_target_language"
    )
    url: Optional[str] = Field(default=None, description="Endpoint override; Gemini 3.8 defaults to the Developer API host")
    instructions: Optional[str] = Field(default=None, description="System instructions")
    voice: Optional[str] = Field(default=None, description="Voice name")
    affective_dialog: Optional[bool] = Field(default=None, description="Enable affective dialog")
    proactive_audio: Optional[bool] = Field(default=None, description="Enable proactive audio")
    transcribe_agent: Optional[bool] = Field(default=None, description="Transcribe agent speech")
    transcribe_user: Optional[bool] = Field(default=None, description="Transcribe user speech")
    http_options: Optional[Dict[str, Any]] = Field(default=None, description="HTTP options")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    input_modalities: Optional[List[str]] = Field(default=None, description="Input modalities")
    output_modalities: Optional[List[str]] = Field(default=None, description="Output modalities")
    messages: Optional[List[Dict[str, Any]]] = Field(default=None, description="Conversation messages")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional parameters")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(default=None, description="MLLM turn detection configuration")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)

    @field_validator("api_key")
    @classmethod
    def _validate_api_key(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("GeminiLive requires api_key")
        return value

    @field_validator("model")
    @classmethod
    def _reject_duplex_model(cls, value: str) -> str:
        if value.strip() in _GEMINI_DUPLEX_MODEL_NAMES:
            raise ValueError(
                "Gemini Live Duplex models only work with the Interactions API; use GeminiLiveDuplex instead of GeminiLive"
            )
        return value


class GeminiLive(GeminiLiveOptions, BaseMLLM):
    def to_config(self) -> Dict[str, Any]:
        requested_model = self.model.strip() or GEMINI_MLLM_DEFAULT_MODEL
        spec = resolve_gemini_live_model(requested_model)[1]
        inner_params: Dict[str, Any] = dict(self.additional_params or {})
        inner_params["model"] = requested_model
        if spec is not None:
            inner_params.pop("api_key", None)
            inner_params["voice"] = self.voice if self.voice is not None else "Puck"
            if self.language_codes is not None:
                inner_params["language_codes"] = list(self.language_codes)
            if spec.extended_thinking:
                if self.thinking_level is not None:
                    inner_params["thinking_level"] = self.thinking_level
            else:
                inner_params.pop("thinking_level", None)
        if self.translate_to is not None:
            inner_params["translate_to"] = self.translate_to
        if self.echo_target_language is not None:
            inner_params["echo_target_language"] = self.echo_target_language
        if self.instructions is not None:
            inner_params["instructions"] = self.instructions
        if self.voice is not None and spec is None:
            inner_params["voice"] = self.voice
        if self.affective_dialog is not None:
            inner_params["affective_dialog"] = self.affective_dialog
        if self.proactive_audio is not None:
            inner_params["proactive_audio"] = self.proactive_audio
        if self.transcribe_agent is not None:
            inner_params["transcribe_agent"] = self.transcribe_agent
        if self.transcribe_user is not None:
            inner_params["transcribe_user"] = self.transcribe_user
        if self.http_options is not None:
            inner_params["http_options"] = self.http_options

        config: Dict[str, Any] = {
            "vendor": "gemini",
            "api_key": self.api_key,
            "url": self.url if self.url is not None else (GEMINI_MLLM_URL if spec is not None else ""),
            "params": inner_params,
        }
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.input_modalities is not None:
            config["input_modalities"] = self.input_modalities
        if self.output_modalities is not None:
            config["output_modalities"] = self.output_modalities
        if self.messages is not None:
            config["messages"] = self.messages
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        if self.turn_detection is not None:
            config["turn_detection"] = self.turn_detection
        _add_tool_configs(config, self.mcp_servers, self.tools)

        return config


class GeminiLiveDuplexModels:
    """Supported Gemini Live Duplex model names."""

    #: Gemini Live Duplex 1 preview full-duplex voice model.
    LIVE_DUPLEX_1 = "models/gemini-live-duplex-1"


#: Gemini Interactions live WebSocket URL (the default for :class:`GeminiLiveDuplex`).
GEMINI_LIVE_DUPLEX_URL = "wss://generativelanguage.googleapis.com/v1beta/interactions/live"
GEMINI_LIVE_DUPLEX_DEFAULT_MODEL = GeminiLiveDuplexModels.LIVE_DUPLEX_1


class GeminiLiveDuplex(BaseMLLM):
    """Gemini Live Duplex 1 preview full-duplex voice MLLM vendor.

    Sends ``mllm.vendor: "gemini_duplex"``. The model only works with the
    Interactions API, so it cannot run on :class:`GeminiLive`. Sessions route
    to the preview endpoint with ``agora-feature: gemini``.

    Limits: English (en-US) only, server VAD only, no conversation history or
    text input, prebuilt voices only. ``turn_detection`` is always sent as
    ``{"mode": "server_vad"}``; any other mode is rejected.
    """

    model_config = ConfigDict(extra="forbid")

    api_key: str = Field(..., description="Google API key")
    model: str = Field(default=GEMINI_LIVE_DUPLEX_DEFAULT_MODEL, description="Gemini Live Duplex model name")
    url: str = Field(default=GEMINI_LIVE_DUPLEX_URL, description="Interactions live WebSocket URL")
    voice: Optional[str] = Field(default=None, description="Prebuilt voice name")
    language: Optional[str] = Field(default=None, description="Language code; the preview supports en-US only")
    instructions: Optional[str] = Field(default=None, description="System instructions")
    thinking_level: Optional[GeminiThinkingLevel] = Field(
        default=None, description="Reasoning budget (low, medium, high), sent as params.thinking_level"
    )
    google_search: Optional[bool] = Field(default=None, description="Enable Google Search, sent as params.google_search")
    greeting_message: Optional[str] = Field(default=None, description="Agent greeting message")
    failure_message: Optional[str] = Field(default=None, description="Message played on failure")
    additional_params: Optional[Dict[str, Any]] = Field(default=None, description="Additional parameters")
    turn_detection: Optional[MllmTurnDetectionConfig] = Field(
        default=None, description="Must use mode server_vad; server_vad is sent when unset"
    )
    mcp_servers: Optional[List[McpServerInput]] = Field(default=None)
    tools: Optional[List[MllmToolInput]] = Field(default=None)

    @field_validator("api_key")
    @classmethod
    def _validate_api_key(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("GeminiLiveDuplex requires api_key")
        return value

    @field_validator("model", "url", mode="before")
    @classmethod
    def _blank_uses_default(cls, value: Any, info: ValidationInfo) -> Any:
        if value is None or (isinstance(value, str) and not value.strip()):
            return {"model": GEMINI_LIVE_DUPLEX_DEFAULT_MODEL, "url": GEMINI_LIVE_DUPLEX_URL}[info.field_name or ""]
        return value.strip() if isinstance(value, str) else value

    @field_validator("turn_detection")
    @classmethod
    def _server_vad_only(cls, value: Optional[MllmTurnDetectionConfig]) -> Optional[MllmTurnDetectionConfig]:
        if value is not None and value.mode not in (None, "server_vad"):
            raise ValueError("GeminiLiveDuplex supports turn_detection mode server_vad only")
        return value

    def to_config(self) -> Dict[str, Any]:
        params: Dict[str, Any] = dict(self.additional_params or {})
        params["model"] = self.model
        for name in ("voice", "language", "instructions", "thinking_level", "google_search"):
            value = getattr(self, name)
            if value is not None:
                params[name] = value

        turn_detection: Dict[str, Any] = {"mode": "server_vad"}
        if self.turn_detection is not None:
            turn_detection.update(dump_config_models(self.turn_detection))
            turn_detection["mode"] = "server_vad"

        config: Dict[str, Any] = {
            "vendor": "gemini_duplex",
            "url": self.url,
            "api_key": self.api_key,
            "params": params,
            "turn_detection": turn_detection,
        }
        if self.greeting_message is not None:
            config["greeting_message"] = self.greeting_message
        if self.failure_message is not None:
            config["failure_message"] = self.failure_message
        _add_tool_configs(config, self.mcp_servers, self.tools)
        return config
