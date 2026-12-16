"""Gemini Live preview models: GA Gemini 3.8 body, preview route chosen by model name."""

import json
from typing import Any, Dict, List

import httpx
import pytest

from agora_agent import Agent, Agora, Area, AsyncAgora
from agora_agent.agentkit.preview import (
    PREVIEW_API_BASE_URL,
    PREVIEW_FEATURE_HEADER,
    GeminiLive,
    GeminiLiveModels,
    PreviewFeatures,
    required_preview_features,
)
from agora_agent.agentkit.vendors.mllm import (
    GEMINI_PREVIEW_MLLM_MODELS,
    GEMINI_LIVE_MODEL_TABLE,
    GEMINI_MLLM_URL,
    GEMINI_THINKING_LEVELS,
)
from agora_agent.agents.types.start_agents_request_properties_advanced_features import (
    StartAgentsRequestPropertiesAdvancedFeatures,
)

API_KEY = "test-google-api-key"
PREVIEW_MODELS = [
    GeminiLiveModels.LIVE_4,
    GeminiLiveModels.LIVE_4_TRANSLATE,
    GeminiLiveModels.LIVE_1,
]
THINKING_PREVIEW_MODELS = [GeminiLiveModels.LIVE_4, GeminiLiveModels.LIVE_1]


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


def _client_kwargs() -> Dict[str, Any]:
    return {"area": Area.US, "app_id": "0" * 32, "app_certificate": "1" * 32}


def _session(recorder: _Recorder, **options: Any):
    client = Agora(**_client_kwargs(), httpx_client=httpx.Client(transport=recorder))
    return (
        Agent(client=client)
        .with_mllm(GeminiLive(api_key=API_KEY, **options))
        .create_session(name="preview-test", channel="preview-channel", agent_uid="1", remote_uids=["100"])
    )


def _start(model: str, **options: Any) -> httpx.Request:
    recorder = _Recorder()
    _session(recorder, model=model, **options).start()
    assert len(recorder.requests) == 1
    return recorder.requests[0]


def _properties(request: httpx.Request) -> Dict[str, Any]:
    return json.loads(request.content)["properties"]


def test_model_names_are_exact() -> None:
    assert GeminiLiveModels.LIVE_4 == "gemini-4-live"
    assert GeminiLiveModels.LIVE_4_TRANSLATE == "gemini-4-live-translate"
    assert GeminiLiveModels.LIVE_1 == "models/gemini-live-1"


def test_model_table_and_enum_list_only_the_supported_models() -> None:
    """Retired preview names are gone: no enum member, no table row, no alias."""
    supported = {
        GeminiLiveModels.LIVE_38,
        GeminiLiveModels.LIVE_38_EXTENDED_THINKING,
        GeminiLiveModels.LIVE_4,
        GeminiLiveModels.LIVE_4_TRANSLATE,
        GeminiLiveModels.LIVE_1,
    }
    assert set(GEMINI_LIVE_MODEL_TABLE) == supported
    members = {name: value for name, value in vars(GeminiLiveModels).items() if name.isupper()}
    assert members == {
        "LIVE_38": "models/gemini-3.8-live",
        "LIVE_38_EXTENDED_THINKING": "models/gemini-3.8-live-extended-thinking",
        "LIVE_4": "gemini-4-live",
        "LIVE_4_TRANSLATE": "gemini-4-live-translate",
        "LIVE_1": "models/gemini-live-1",
    }


def test_deprecated_eap_aliases_still_resolve() -> None:
    from agora_agent.agentkit.vendors import GEMINI_EAP_MLLM_MODELS, GEMINI_EAP_PREVIEW_FEATURE, GEMINI_PREVIEW_FEATURE

    assert GEMINI_EAP_MLLM_MODELS is GEMINI_PREVIEW_MLLM_MODELS
    assert GEMINI_EAP_PREVIEW_FEATURE == GEMINI_PREVIEW_FEATURE == "gemini"


def test_preview_models_are_derived_from_the_model_table() -> None:
    assert GEMINI_PREVIEW_MLLM_MODELS == frozenset(PREVIEW_MODELS)
    assert GEMINI_LIVE_MODEL_TABLE[GeminiLiveModels.LIVE_4].extended_thinking is True
    assert GEMINI_LIVE_MODEL_TABLE[GeminiLiveModels.LIVE_4_TRANSLATE].extended_thinking is False
    assert GEMINI_LIVE_MODEL_TABLE[GeminiLiveModels.LIVE_1].extended_thinking is True
    for model in PREVIEW_MODELS:
        assert GEMINI_LIVE_MODEL_TABLE[model].preview == PreviewFeatures.GEMINI
    for model in (GeminiLiveModels.LIVE_38, GeminiLiveModels.LIVE_38_EXTENDED_THINKING):
        assert GEMINI_LIVE_MODEL_TABLE[model].preview is None


@pytest.mark.parametrize("model", PREVIEW_MODELS)
def test_preview_model_routes_to_preview_and_sends_the_ga_body(model: str) -> None:
    ga_request = _start(GeminiLiveModels.LIVE_38)
    preview_request = _start(model)

    assert str(preview_request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert preview_request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    assert not str(ga_request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert PREVIEW_FEATURE_HEADER not in ga_request.headers

    ga_body = json.loads(ga_request.content)
    preview_body = json.loads(preview_request.content)
    assert preview_body["properties"]["mllm"]["params"]["model"] == model
    for body in (ga_body, preview_body):
        assert body["properties"]["advanced_features"] == {"enable_mllm": True}
        assert "enable" not in body["properties"]["mllm"]
    preview_body["properties"]["mllm"]["params"]["model"] = GeminiLiveModels.LIVE_38
    # Tokens are minted per request and differ between the two sessions.
    for body in (ga_body, preview_body):
        body["properties"].pop("token")
    assert preview_body == ga_body


def test_ga_gemini_38_body() -> None:
    request = _start(GeminiLiveModels.LIVE_38)

    assert PREVIEW_FEATURE_HEADER not in request.headers
    body = json.loads(request.content)
    assert sorted(body) == ["name", "properties"]
    properties = body["properties"]
    assert sorted(properties) == [
        "advanced_features",
        "agent_rtc_uid",
        "channel",
        "mllm",
        "parameters",
        "remote_rtc_uids",
        "token",
    ]
    assert properties["parameters"] == {"audio_scenario": "default"}
    # MLLM is enabled through advanced_features; mllm.enable suppresses RTM metrics.
    assert properties["advanced_features"] == {"enable_mllm": True}
    assert properties["mllm"] == {
        "vendor": "gemini",
        "url": "https://generativelanguage.googleapis.com",
        "api_key": API_KEY,
        "params": {"model": "models/gemini-3.8-live", "voice": "Puck"},
    }


def test_translation_options_are_sent_whenever_set() -> None:
    for model in (GeminiLiveModels.LIVE_4_TRANSLATE, GeminiLiveModels.LIVE_38):
        params = _properties(_start(model, translate_to="es", echo_target_language=False))["mllm"]["params"]
        assert params["translate_to"] == "es"
        assert params["echo_target_language"] is False

    params = _properties(_start(GeminiLiveModels.LIVE_4_TRANSLATE))["mllm"]["params"]
    assert "translate_to" not in params
    assert "echo_target_language" not in params


def test_preview_keeps_caller_configured_options() -> None:
    recorder = _Recorder()
    client = Agora(**_client_kwargs(), httpx_client=httpx.Client(transport=recorder))
    features = StartAgentsRequestPropertiesAdvancedFeatures(enable_rtm=True)
    Agent(client=client, greeting="Hello").with_advanced_features(features).with_mllm(
        GeminiLive(api_key=API_KEY, model=GeminiLiveModels.LIVE_4)
    ).create_session(
        channel="preview-channel", agent_uid="1", remote_uids=["100"], idle_timeout=120, enable_string_uid=False
    ).start()

    properties = _properties(recorder.requests[0])
    assert properties["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert properties["parameters"] == {"audio_scenario": "default", "data_channel": "rtm"}
    assert properties["idle_timeout"] == 120
    assert "enable" not in properties["mllm"]
    assert properties["mllm"]["greeting_message"] == "Hello"


def test_preview_session_lifecycle_stays_on_the_preview_route() -> None:
    recorder = _Recorder()
    session = _session(recorder, model=GeminiLiveModels.LIVE_4)

    session.start()
    session.say("hello")
    session.interrupt()
    session.stop()

    assert len(recorder.requests) == 4
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"


@pytest.mark.asyncio
async def test_preview_async_session_uses_the_preview_route() -> None:
    recorder = _Recorder()
    client = AsyncAgora(**_client_kwargs(), httpx_client=httpx.AsyncClient(transport=recorder))
    session = (
        Agent(client=client)
        .with_mllm(GeminiLive(api_key=API_KEY, model=GeminiLiveModels.LIVE_4_TRANSLATE, translate_to="es"))
        .create_async_session(channel="preview-channel", agent_uid="1", remote_uids=["100"])
    )

    await session.start()

    request = recorder.requests[0]
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    properties = _properties(request)
    mllm = properties["mllm"]
    assert "enable" not in mllm
    assert properties["advanced_features"] == {"enable_mllm": True}
    assert mllm["params"]["translate_to"] == "es"


def test_preview_routing_is_derived_from_the_request_body() -> None:
    def config(vendor: str, model: str) -> Dict[str, Any]:
        return {"mllm": {"vendor": vendor, "params": {"model": model}}}

    assert required_preview_features(config("gemini", "gemini-4-live")) == ["gemini"]
    assert required_preview_features(config("gemini", "gemini-4-live-translate")) == ["gemini"]
    assert required_preview_features(config("gemini", "models/gemini-live-1")) == ["gemini"]
    assert required_preview_features(config("gemini_duplex", "models/gemini-live-duplex-1")) == ["gemini"]
    assert required_preview_features(config("gemini_duplex", "anything")) == ["gemini"]
    assert required_preview_features(config("gemini", GeminiLiveModels.LIVE_38)) == []
    assert required_preview_features(config("gemini", "models/gemini-unknown")) == []
    assert required_preview_features(config("gemini", "models/gemini-4-live")) == []
    assert required_preview_features(config("gemini", "gemini-live-1")) == []
    assert required_preview_features(config("openai", "gemini-4-live")) == []
    assert required_preview_features(config("openai", "models/gemini-live-1")) == []


def test_preview_honours_an_explicit_voice_and_url() -> None:
    config = GeminiLive(
        api_key=API_KEY, model=GeminiLiveModels.LIVE_4, voice="Charon", url="https://example.test"
    ).to_config()

    assert config["url"] == "https://example.test"
    assert config["params"]["voice"] == "Charon"


def test_preview_defaults_match_ga() -> None:
    for model in PREVIEW_MODELS:
        config = GeminiLive(api_key=API_KEY, model=model).to_config()
        assert config["url"] == GEMINI_MLLM_URL
        assert config["params"] == {"model": model, "voice": "Puck"}


@pytest.mark.parametrize("model", THINKING_PREVIEW_MODELS)
@pytest.mark.parametrize("level", GEMINI_THINKING_LEVELS)
def test_preview_voice_models_send_thinking_level_when_set(model: str, level: str) -> None:
    request = _start(model, thinking_level=level)

    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    params = _properties(request)["mllm"]["params"]
    assert params == {"model": model, "voice": "Puck", "thinking_level": level}


@pytest.mark.parametrize("model", THINKING_PREVIEW_MODELS)
def test_preview_voice_models_omit_thinking_level_when_unset(model: str) -> None:
    params = _properties(_start(model))["mllm"]["params"]

    assert "thinking_level" not in params
    assert params == {"model": model, "voice": "Puck"}


def test_bare_gemini_live_1_is_not_preview() -> None:
    request = _start("gemini-live-1")

    assert PREVIEW_FEATURE_HEADER not in request.headers
    assert not str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")


@pytest.mark.asyncio
@pytest.mark.parametrize("model", [GeminiLiveModels.LIVE_1])
async def test_live_1_async_session_uses_the_preview_route(model: str) -> None:
    recorder = _Recorder()
    client = AsyncAgora(**_client_kwargs(), httpx_client=httpx.AsyncClient(transport=recorder))
    session = (
        Agent(client=client)
        .with_mllm(GeminiLive(api_key=API_KEY, model=model, thinking_level="low"))
        .create_async_session(channel="preview-channel", agent_uid="1", remote_uids=["100"])
    )

    await session.start()

    request = recorder.requests[0]
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    assert _properties(request)["mllm"]["params"]["thinking_level"] == "low"


def test_gemini_4_live_thinking_level_matches_the_38_extended_thinking_placement() -> None:
    preview = GeminiLive(api_key=API_KEY, model=GeminiLiveModels.LIVE_4, thinking_level="medium").to_config()
    ga = GeminiLive(
        api_key=API_KEY, model=GeminiLiveModels.LIVE_38_EXTENDED_THINKING, thinking_level="medium"
    ).to_config()

    assert preview["params"]["thinking_level"] == ga["params"]["thinking_level"] == "medium"
    preview["params"].pop("model")
    ga["params"].pop("model")
    assert preview == ga


def test_gemini_4_live_rejects_an_unknown_thinking_level() -> None:
    with pytest.raises(ValueError):
        GeminiLive(api_key=API_KEY, model=GeminiLiveModels.LIVE_4, thinking_level="max")  # type: ignore[arg-type]


@pytest.mark.parametrize("model", [GeminiLiveModels.LIVE_4_TRANSLATE, GeminiLiveModels.LIVE_38])
def test_thinking_level_is_dropped_for_models_without_extended_thinking(model: str) -> None:
    params = GeminiLive(
        api_key=API_KEY, model=model, thinking_level="high", additional_params={"thinking_level": "low"}
    ).to_config()["params"]

    assert "thinking_level" not in params


def test_gemini_4_live_translate_sends_translation_options_on_the_preview_route() -> None:
    request = _start(GeminiLiveModels.LIVE_4_TRANSLATE, translate_to="es", echo_target_language=True)

    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    assert _properties(request)["mllm"]["params"] == {
        "model": "gemini-4-live-translate",
        "voice": "Puck",
        "translate_to": "es",
        "echo_target_language": True,
    }


def test_unknown_gemini_models_stay_on_production() -> None:
    """Models outside the table, including retired preview names, use production routing."""
    request = _start("models/gemini-unknown")

    assert not str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert PREVIEW_FEATURE_HEADER not in request.headers


@pytest.mark.parametrize("model", ["models/gemini-live-duplex-1", "gemini-live-duplex-1", " models/gemini-live-duplex-1 "])
def test_gemini_live_rejects_the_duplex_model(model: str) -> None:
    with pytest.raises(ValueError, match="GeminiLiveDuplex"):
        GeminiLive(api_key=API_KEY, model=model)
