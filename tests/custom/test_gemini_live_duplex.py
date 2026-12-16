"""GeminiLiveDuplex: Interactions API vendor, preview route, server VAD only."""

import json
from typing import Any, Dict, List

import httpx
import pytest

from agora_agent import (
    GEMINI_LIVE_DUPLEX_URL,
    Agent,
    Agora,
    Area,
    AsyncAgora,
    GeminiLiveDuplex,
    GeminiLiveDuplexModels,
)
from agora_agent.agentkit.preview import (
    PREVIEW_API_BASE_URL,
    PREVIEW_FEATURE_HEADER,
    required_preview_features,
)
from agora_agent.agentkit.vendors.catalog import GLOBAL_VENDOR_NAMESPACE
from agora_agent.agentkit.vendors.namespaces import GlobalMLLMVendors

API_KEY = "test-google-api-key"
DEFAULT_URL = "wss://generativelanguage.googleapis.com/v1beta/interactions/live"


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


def _client_kwargs() -> Dict[str, Any]:
    return {"area": Area.US, "app_id": "0" * 32, "app_certificate": "1" * 32}


def _properties(request: httpx.Request) -> Dict[str, Any]:
    return json.loads(request.content)["properties"]


def test_constants() -> None:
    assert GeminiLiveDuplexModels.LIVE_DUPLEX_1 == "models/gemini-live-duplex-1"
    assert GEMINI_LIVE_DUPLEX_URL == DEFAULT_URL


def test_default_body() -> None:
    assert GeminiLiveDuplex(api_key=API_KEY).to_config() == {
        "vendor": "gemini_duplex",
        "url": DEFAULT_URL,
        "api_key": API_KEY,
        "params": {"model": "models/gemini-live-duplex-1"},
        "turn_detection": {"mode": "server_vad"},
    }


def test_all_options() -> None:
    config = GeminiLiveDuplex(
        api_key=API_KEY,
        model="models/custom",
        url="wss://example.test/live",
        voice="Puck",
        language="en-US",
        instructions="Be brief.",
        thinking_level="high",
        google_search=False,
        greeting_message="Hi",
        failure_message="Sorry",
    ).to_config()

    assert config == {
        "vendor": "gemini_duplex",
        "url": "wss://example.test/live",
        "api_key": API_KEY,
        "params": {
            "model": "models/custom",
            "voice": "Puck",
            "language": "en-US",
            "instructions": "Be brief.",
            "thinking_level": "high",
            "google_search": False,
        },
        "turn_detection": {"mode": "server_vad"},
        "greeting_message": "Hi",
        "failure_message": "Sorry",
    }


@pytest.mark.parametrize("level", ["low", "medium", "high"])
def test_thinking_level_sent_when_set(level: str) -> None:
    config = GeminiLiveDuplex(api_key=API_KEY, thinking_level=level).to_config()  # type: ignore[arg-type]
    assert config["params"]["thinking_level"] == level


def test_thinking_level_omitted_when_unset_and_invalid_rejected() -> None:
    assert "thinking_level" not in GeminiLiveDuplex(api_key=API_KEY).to_config()["params"]
    with pytest.raises(ValueError):
        GeminiLiveDuplex(api_key=API_KEY, thinking_level="max")  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [True, False])
def test_google_search_sent_when_set(value: bool) -> None:
    assert GeminiLiveDuplex(api_key=API_KEY, google_search=value).to_config()["params"]["google_search"] is value


def test_google_search_omitted_when_unset() -> None:
    assert "google_search" not in GeminiLiveDuplex(api_key=API_KEY).to_config()["params"]


def test_blank_model_and_url_use_defaults_and_empty_api_key_rejected() -> None:
    config = GeminiLiveDuplex(api_key=API_KEY, model=" ", url="").to_config()
    assert config["url"] == DEFAULT_URL
    assert config["params"]["model"] == "models/gemini-live-duplex-1"
    with pytest.raises(ValueError):
        GeminiLiveDuplex(api_key="  ")


def test_turn_detection_is_always_server_vad() -> None:
    explicit = GeminiLiveDuplex(api_key=API_KEY, turn_detection={"mode": "server_vad"}).to_config()  # type: ignore[arg-type]
    assert explicit["turn_detection"] == {"mode": "server_vad"}
    tuned = GeminiLiveDuplex(
        api_key=API_KEY,
        turn_detection={"mode": "server_vad", "server_vad_config": {"silence_duration_ms": 300}},  # type: ignore[arg-type]
    ).to_config()
    assert tuned["turn_detection"]["mode"] == "server_vad"
    assert tuned["turn_detection"]["server_vad_config"]["silence_duration_ms"] == 300


@pytest.mark.parametrize("mode", ["agora_vad", "semantic_vad"])
def test_other_turn_detection_modes_are_rejected(mode: str) -> None:
    with pytest.raises(ValueError, match="server_vad"):
        GeminiLiveDuplex(api_key=API_KEY, turn_detection={"mode": mode})  # type: ignore[arg-type]


def test_registered_as_a_global_mllm_vendor() -> None:
    assert GLOBAL_VENDOR_NAMESPACE.mllm["gemini_duplex"] is GeminiLiveDuplex
    assert GlobalMLLMVendors.gemini_duplex is GeminiLiveDuplex


def test_preview_routing_is_derived_from_the_vendor() -> None:
    for model in ("models/gemini-live-duplex-1", "anything"):
        config = {"mllm": {"vendor": "gemini_duplex", "params": {"model": model}}}
        assert required_preview_features(config) == ["gemini"]


def _agent(client: Any) -> Agent:
    return Agent(client=client).with_mllm(GeminiLiveDuplex(api_key=API_KEY))


def test_sync_session_lifecycle_uses_the_preview_route() -> None:
    recorder = _Recorder()
    client = Agora(**_client_kwargs(), httpx_client=httpx.Client(transport=recorder))
    session = _agent(client).create_session(
        name="duplex", channel="preview-channel", agent_uid="1", remote_uids=["100"]
    )

    session.start()
    session.say("hello")
    session.interrupt()
    session.stop()

    assert len(recorder.requests) == 4
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    properties = _properties(recorder.requests[0])
    assert properties["advanced_features"] == {"enable_mllm": True}
    assert properties["mllm"] == {
        "vendor": "gemini_duplex",
        "url": DEFAULT_URL,
        "api_key": API_KEY,
        "params": {"model": "models/gemini-live-duplex-1"},
        "turn_detection": {"mode": "server_vad"},
    }


@pytest.mark.asyncio
async def test_async_session_uses_the_preview_route() -> None:
    recorder = _Recorder()
    client = AsyncAgora(**_client_kwargs(), httpx_client=httpx.AsyncClient(transport=recorder))
    session = _agent(client).create_async_session(channel="preview-channel", agent_uid="1", remote_uids=["100"])

    await session.start()

    request = recorder.requests[0]
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers[PREVIEW_FEATURE_HEADER] == "gemini"
    assert _properties(request)["mllm"]["vendor"] == "gemini_duplex"
