"""Tests for provider-agnostic preview routing infrastructure."""

import json
from typing import Dict, List

import httpx
import pytest
from pydantic import ConfigDict, ValidationError

from agora_agent import (
    SONIOX_OMNIO_URL,
    Agent,
    Agora,
    Area,
    AsyncAgora,
    FishAudioRealtime,
    FishAudioRealtimeModels,
    Gemini,
    GoogleTTS,
    OpenAIRealtime,
    SonioxOmnio,
    SonioxOmnioModels,
)
from agora_agent.agentkit import AdvancedFeatures
from agora_agent.agentkit.debug import REDACTED, redact_secrets
from agora_agent.agentkit.preview import (
    PREVIEW_API_BASE_URL,
    PREVIEW_FEATURE_HEADER,
    PreviewFeatures,
    create_preview_session_clients,
    required_preview_features,
)
from agora_agent.agentkit.preview import client as preview_client
from agora_agent.agentkit.vendors import BaseMLLM, BaseSTT

API_KEY = "test-google-api-key"
APP_ID = "0" * 32
APP_CERTIFICATE = "1" * 32
TEST_FEATURE = "future-asr"
TEST_VENDOR = "future_preview"
FISH_AUDIO_URL = "wss://api.fish.audio/v1/realtime"
FISH_AUDIO_MODEL = "realtime-1-mini"


class _PreviewSTT(BaseSTT):
    model_config = ConfigDict(extra="forbid")

    def to_config(self) -> Dict[str, object]:
        return {
            "vendor": TEST_VENDOR,
            "params": {"preview_option": True, "optional": None},
        }


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


@pytest.fixture
def registered_preview_asr(monkeypatch):
    monkeypatch.setitem(preview_client._PREVIEW_FEATURES_BY_CATEGORY["asr"], TEST_VENDOR, TEST_FEATURE)


def _complete_preview_agent(client) -> Agent:
    return (
        Agent(client=client)
        .with_stt(_PreviewSTT())
        .with_llm(Gemini(api_key=API_KEY, model="gemini-2.0-flash"))
        .with_tts(
            GoogleTTS(
                key=API_KEY,
                voice_name="en-US-Chirp3-HD-Charon",
                language_code="en-US",
            )
        )
    )


def test_gemini_is_not_registered_for_preview_routing() -> None:
    assert required_preview_features({"asr": {"vendor": "gemini"}}) == []


def test_gpt_live_is_not_registered_for_preview_routing() -> None:
    assert required_preview_features({"mllm": {"vendor": "openai_gpt_live"}}) == []


@pytest.mark.parametrize(
    ("mllm", "features"),
    [
        ({"vendor": "openai", "url": FISH_AUDIO_URL, "params": {"model": FISH_AUDIO_MODEL}}, ["fish-audio"]),
        ({"vendor": "openai", "url": FISH_AUDIO_URL, "params": {"model": "gpt-realtime"}}, []),
        (
            {"vendor": "openai", "url": "wss://example.test/realtime", "params": {"model": FISH_AUDIO_MODEL}},
            [],
        ),
        ({"vendor": "openai", "params": {"model": FISH_AUDIO_MODEL}}, []),
        ({"vendor": "gemini", "url": FISH_AUDIO_URL, "params": {"model": FISH_AUDIO_MODEL}}, []),
        ({"url": FISH_AUDIO_URL, "params": {"model": FISH_AUDIO_MODEL}}, []),
        ({"vendor": "openai", "url": FISH_AUDIO_URL}, []),
    ],
)
def test_fish_audio_preview_routing_uses_resolved_mllm_config(mllm, features) -> None:
    assert required_preview_features({"mllm": mllm}) == features


def _fish_audio_realtime() -> OpenAIRealtime:
    return OpenAIRealtime(
        api_key="test-fish-key",
        url=FISH_AUDIO_URL,
        model=FISH_AUDIO_MODEL,
        voice="test-fish-voice",
        input_audio_transcription={},
    )


def _assert_fish_audio_start(request: httpx.Request) -> None:
    properties = json.loads(request.content)["properties"]
    assert properties["advanced_features"]["enable_mllm"] is True
    assert properties["mllm"] == {
        "vendor": "openai",
        "url": FISH_AUDIO_URL,
        "api_key": "test-fish-key",
        "params": {
            "model": FISH_AUDIO_MODEL,
            "voice": "test-fish-voice",
            "input_audio_transcription": {},
        },
    }


def test_fish_audio_session_lifecycle_stays_on_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(
            area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
            headers={"x-custom": "kept"}, httpx_client=transport,
        )
        session = (
            Agent(client)
            .with_advanced_features(AdvancedFeatures(enable_rtm=True))
            .with_mllm(_fish_audio_realtime())
            .create_session(channel="fish-preview", agent_uid="1", remote_uids=["100"])
        )
        session.start()
        session.say("hello")
        session.interrupt()
        session.get_history()
        session.stop()

        Agent(client).with_mllm(OpenAIRealtime(api_key="test-openai-key", model="gpt-realtime")).create_session(
            channel="openai-realtime", agent_uid="1", remote_uids=["100"],
        ).start()

    assert len(recorder.requests) == 6
    for request in recorder.requests[:5]:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == ["fish-audio"]
        assert request.headers["x-custom"] == "kept"
    _assert_fish_audio_start(recorder.requests[0])
    properties = json.loads(recorder.requests[0].content)["properties"]
    assert properties["advanced_features"]["enable_rtm"] is True
    assert properties["parameters"]["data_channel"] == "rtm"
    production_request = recorder.requests[-1]
    assert str(production_request.url).startswith(f"{client.get_current_url()}/")
    assert PREVIEW_FEATURE_HEADER not in production_request.headers


@pytest.mark.asyncio
async def test_fish_audio_async_session_uses_preview() -> None:
    recorder = _Recorder()
    async with httpx.AsyncClient(transport=recorder) as transport:
        client = AsyncAgora(
            area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
            headers={"Agora-Feature": "caller-value"}, httpx_client=transport,
        )
        session = Agent(client).with_mllm(_fish_audio_realtime()).create_async_session(
            channel="fish-preview", agent_uid="1", remote_uids=["100"],
        )
        await session.start()
        await session.stop()

    assert len(recorder.requests) == 2
    assert PreviewFeatures.FISH_AUDIO == "fish-audio"
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [PreviewFeatures.FISH_AUDIO]
    _assert_fish_audio_start(recorder.requests[0])


def test_fish_audio_realtime_minimum_config_matches_openai_realtime() -> None:
    config = FishAudioRealtime(api_key="k", voice="v").to_config()
    assert config == {
        "vendor": "openai",
        "api_key": "k",
        "url": FISH_AUDIO_URL,
        "params": {
            "model": FISH_AUDIO_MODEL,
            "voice": "v",
            "input_audio_transcription": {},
        },
    }
    assert FishAudioRealtimeModels.MINI == FISH_AUDIO_MODEL
    assert config == OpenAIRealtime(
        api_key="k", url=FISH_AUDIO_URL, model=FISH_AUDIO_MODEL, voice="v",
        input_audio_transcription={},
    ).to_config()
    assert config["params"]["input_audio_transcription"] == {}
    assert required_preview_features({"mllm": config}) == ["fish-audio"]


def test_fish_audio_realtime_overrides() -> None:
    messages = [{"role": "system", "content": "hi"}]
    kwargs = dict(
        api_key="k", voice="v", greeting_message="hello", messages=messages,
        instructions="be brief", params={"temperature": 0.5},
    )
    config = FishAudioRealtime(**kwargs).to_config()
    assert config["greeting_message"] == "hello"
    assert config["messages"] == messages
    assert config["params"]["input_audio_transcription"] == {}
    assert config == OpenAIRealtime(
        url=FISH_AUDIO_URL, model=FISH_AUDIO_MODEL,
        input_audio_transcription={}, **kwargs,
    ).to_config()


def test_fish_audio_realtime_rejects_input_audio_transcription() -> None:
    with pytest.raises(ValidationError, match="not configurable"):
        FishAudioRealtime(api_key="k", voice="v", input_audio_transcription={"model": "x"})


def test_fish_audio_realtime_default_transcription_is_not_shared() -> None:
    first = FishAudioRealtime(api_key="k", voice="v")
    first.to_config()["params"]["input_audio_transcription"]["model"] = "mutated"
    assert FishAudioRealtime(api_key="k", voice="v").to_config()["params"]["input_audio_transcription"] == {}


@pytest.mark.parametrize("kwargs", [{"voice": "v"}, {"api_key": "k"}, {"api_key": "k", "voice": ""}, {"api_key": "k", "voice": "  "}])
def test_fish_audio_realtime_requires_api_key_and_voice(kwargs) -> None:
    with pytest.raises(ValidationError):
        FishAudioRealtime(**kwargs)


def _fish_audio_realtime_class() -> FishAudioRealtime:
    return FishAudioRealtime(api_key="test-fish-key", voice="test-fish-voice")


def test_fish_audio_realtime_session_lifecycle_stays_on_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = (
            Agent(client)
            .with_mllm(_fish_audio_realtime_class())
            .create_session(channel="fish-preview", agent_uid="1", remote_uids=["100"])
        )
        session.start()
        session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == ["fish-audio"]
    _assert_fish_audio_start(recorder.requests[0])


@pytest.mark.asyncio
async def test_fish_audio_realtime_async_session_uses_preview() -> None:
    recorder = _Recorder()
    async with httpx.AsyncClient(transport=recorder) as transport:
        client = AsyncAgora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = Agent(client).with_mllm(_fish_audio_realtime_class()).create_async_session(
            channel="fish-preview", agent_uid="1", remote_uids=["100"],
        )
        await session.start()
        await session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == ["fish-audio"]
    _assert_fish_audio_start(recorder.requests[0])


def test_fish_audio_realtime_custom_url_falls_back_to_production() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        Agent(client).with_mllm(
            FishAudioRealtime(api_key="k", voice="v", url="wss://example.test/realtime")
        ).create_session(channel="c", agent_uid="1", remote_uids=["100"]).start()

    request = recorder.requests[0]
    assert str(request.url).startswith(f"{client.get_current_url()}/")
    assert PREVIEW_FEATURE_HEADER not in request.headers


def test_registered_provider_routes_session_to_preview(registered_preview_asr) -> None:
    recorder = _Recorder()
    client = Agora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        headers={PREVIEW_FEATURE_HEADER: "caller-value", "x-custom": "kept"},
        httpx_client=httpx.Client(transport=recorder),
    )
    production_url = client.get_current_url()

    _complete_preview_agent(client).create_session(
        channel="preview-channel",
        agent_uid="1",
        remote_uids=["100"],
    ).start()

    request = recorder.requests[0]
    assert str(request.url).startswith(PREVIEW_API_BASE_URL)
    assert request.headers[PREVIEW_FEATURE_HEADER] == TEST_FEATURE
    assert request.headers["x-custom"] == "kept"
    assert client.get_current_url() == production_url
    assert client._client_wrapper.get_base_url() == production_url
    custom_headers = client._client_wrapper.get_custom_headers()
    assert custom_headers is not None
    assert custom_headers[PREVIEW_FEATURE_HEADER] == "caller-value"
    assert b'"preview_option":true' in request.content
    assert b'"optional"' not in request.content


@pytest.mark.asyncio
async def test_registered_provider_routes_async_session_to_preview(registered_preview_asr) -> None:
    recorder = _Recorder()
    client = AsyncAgora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        httpx_client=httpx.AsyncClient(transport=recorder),
    )

    session = _complete_preview_agent(client).create_async_session(
        channel="preview-channel",
        agent_uid="1",
        remote_uids=["100"],
    )
    await session.start()

    request = recorder.requests[0]
    assert str(request.url).startswith(PREVIEW_API_BASE_URL)
    assert request.headers[PREVIEW_FEATURE_HEADER] == TEST_FEATURE


def test_preview_client_factory_supports_sync_and_async_clients() -> None:
    sync_client = Agora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        httpx_client=httpx.Client(transport=_Recorder()),
    )
    async_client = AsyncAgora(
        area=Area.US,
        app_id=APP_ID,
        app_certificate=APP_CERTIFICATE,
        httpx_client=httpx.AsyncClient(transport=_Recorder()),
    )

    sync_agents, sync_management = create_preview_session_clients(sync_client, [TEST_FEATURE])
    async_agents, async_management = create_preview_session_clients(async_client, [TEST_FEATURE])

    for generated_client in (sync_agents, sync_management, async_agents, async_management):
        wrapper = generated_client._raw_client._client_wrapper
        assert wrapper.get_base_url() == PREVIEW_API_BASE_URL
        custom_headers = wrapper.get_custom_headers()
        assert custom_headers is not None
        assert custom_headers[PREVIEW_FEATURE_HEADER] == TEST_FEATURE


def test_sync_preview_gate_survives_case_variant_per_call_headers() -> None:
    recorder = _Recorder()
    client = Agora(
        area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
        headers={"Agora-Feature": "caller-value"},
        httpx_client=httpx.Client(transport=recorder),
    )
    agents, _ = create_preview_session_clients(client, [TEST_FEATURE])
    agents.stop(APP_ID, "agent-1", request_options={"additional_headers": {"AGORA-FEATURE": "wrong", "Authorization": "agora token=fake-token"}})
    assert recorder.requests[0].headers.get_list(PREVIEW_FEATURE_HEADER) == [TEST_FEATURE]
    assert recorder.requests[0].headers["Authorization"] == "agora token=fake-token"
    custom_headers = client._client_wrapper.get_custom_headers()
    assert custom_headers is not None
    assert custom_headers["Agora-Feature"] == "caller-value"


@pytest.mark.asyncio
async def test_async_preview_gate_survives_case_variant_per_call_headers() -> None:
    recorder = _Recorder()
    client = AsyncAgora(
        area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
        headers={"Agora-Feature": "caller-value"},
        httpx_client=httpx.AsyncClient(transport=recorder),
    )
    agents, _ = create_preview_session_clients(client, [TEST_FEATURE])
    await agents.stop(APP_ID, "agent-1", request_options={"additional_headers": {"AGORA-FEATURE": "wrong", "Authorization": "agora token=fake-token"}})
    assert recorder.requests[0].headers.get_list(PREVIEW_FEATURE_HEADER) == [TEST_FEATURE]
    assert recorder.requests[0].headers["Authorization"] == "agora token=fake-token"
    custom_headers = client._client_wrapper.get_custom_headers()
    assert custom_headers is not None
    assert custom_headers["Agora-Feature"] == "caller-value"


SONIOX_URL = "wss://interactions-rt.soniox.com/v1/interactions-websocket"
SONIOX_FEATURE = "avatar-actions"
SONIOX_SYSTEM_PROMPT = "You are Emma, a friendly assistant."
SONIOX_GREETING = "Hi, I'm Emma. How can I help?"


def _soniox_omnio() -> SonioxOmnio:
    return SonioxOmnio(
        api_key="test-soniox-key",
        instructions=SONIOX_SYSTEM_PROMPT,
        greeting_message=SONIOX_GREETING,
    )


def _expected_soniox_mllm() -> Dict[str, object]:
    return {
        "vendor": "soniox",
        "url": SONIOX_URL,
        "api_key": "test-soniox-key",
        "greeting_message": SONIOX_GREETING,
        "messages": [{"role": "system", "content": SONIOX_SYSTEM_PROMPT}],
        "params": {"model": "omnio-v1", "voice": "Emma"},
    }


def _assert_soniox_start(request: httpx.Request) -> None:
    properties = json.loads(request.content)["properties"]
    assert properties["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert properties["mllm"] == _expected_soniox_mllm()
    for absent in ("asr", "llm", "tts", "turn_detection"):
        assert absent not in properties
    body = json.dumps(properties)
    assert '"enable":' not in body
    assert "turn_detection" not in body
    assert "input_audio_transcription" not in body


def test_soniox_omnio_constants() -> None:
    assert SONIOX_OMNIO_URL == SONIOX_URL
    assert SonioxOmnioModels.V1 == "omnio-v1"
    assert PreviewFeatures.SONIOX_OMNIO == SONIOX_FEATURE


def test_soniox_omnio_default_body() -> None:
    assert _soniox_omnio().to_config() == _expected_soniox_mllm()
    assert SonioxOmnio(api_key="k").to_config() == {
        "vendor": "soniox",
        "url": SONIOX_URL,
        "api_key": "k",
        "params": {"model": "omnio-v1", "voice": "Emma"},
    }


def test_soniox_omnio_all_options() -> None:
    tool = {"type": "function", "name": "lookup", "description": "Look up", "parameters": {"type": "object"}}
    config = SonioxOmnio(
        api_key="k",
        voice="Adrian",
        model=SonioxOmnioModels.V1,
        url="wss://example.test/omnio",
        instructions="system prompt",
        messages=[{"role": "user", "content": "earlier turn"}],
        greeting_message="hello",
        failure_message="sorry",
        single_language=True,
        initial_language="en",
        language_hints=["en", "es"],
        speed=1.2,
        params={"custom": 1, "voice": "ignored", "speed": 0.1},
        tools=[tool],
    ).to_config()
    assert config == {
        "vendor": "soniox",
        "url": "wss://example.test/omnio",
        "api_key": "k",
        "greeting_message": "hello",
        "failure_message": "sorry",
        "messages": [
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "earlier turn"},
        ],
        "params": {
            "custom": 1,
            "model": "omnio-v1",
            "voice": "Adrian",
            "single_language": True,
            "initial_language": "en",
            "language_hints": ["en", "es"],
            "speed": 1.2,
        },
        "tools": [tool],
    }


def test_soniox_omnio_messages_without_instructions() -> None:
    messages = [{"role": "system", "content": "only"}]
    assert SonioxOmnio(api_key="k", messages=messages).to_config()["messages"] == messages


def test_soniox_omnio_empty_messages_without_instructions_are_omitted() -> None:
    assert "messages" not in SonioxOmnio(api_key="k", messages=[]).to_config()


def test_soniox_omnio_empty_messages_with_instructions() -> None:
    config = SonioxOmnio(api_key="k", instructions="sys", messages=[]).to_config()
    assert config["messages"] == [{"role": "system", "content": "sys"}]


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_soniox_omnio_blank_voice_model_url_use_defaults(blank: str) -> None:
    config = SonioxOmnio(api_key="k", voice=blank, model=blank, url=blank).to_config()
    assert config["url"] == SONIOX_URL
    assert config["params"] == {"model": "omnio-v1", "voice": "Emma"}


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"api_key": ""},
        {"api_key": "   "},
        {"api_key": "\t\n"},
        {"api_key": "k", "turn_detection": {"type": "server_vad"}},
        {"api_key": "k", "input_audio_transcription": {}},
        {"api_key": "k", "params": {"turn_detection": {}}},
        {"api_key": "k", "params": {"input_audio_transcription": {}}},
    ],
)
def test_soniox_omnio_rejects_invalid_options(kwargs) -> None:
    with pytest.raises(ValidationError):
        SonioxOmnio(**kwargs)


def test_soniox_omnio_debug_redaction_hides_api_key() -> None:
    redacted = redact_secrets({"mllm": _soniox_omnio().to_config()})
    assert redacted["mllm"]["api_key"] == REDACTED
    assert "test-soniox-key" not in json.dumps(redacted)


@pytest.mark.parametrize(
    ("mllm", "features"),
    [
        ({"vendor": "soniox", "url": SONIOX_URL, "params": {"model": "omnio-v1"}}, [SONIOX_FEATURE]),
        ({"vendor": "soniox", "params": {"model": "omnio-v2"}}, [SONIOX_FEATURE]),
        ({"vendor": "soniox", "params": {"model": "some-future-model"}}, [SONIOX_FEATURE]),
        ({"vendor": "soniox", "params": {}}, [SONIOX_FEATURE]),
        ({"vendor": "soniox", "params": None}, [SONIOX_FEATURE]),
        ({"vendor": "soniox"}, [SONIOX_FEATURE]),
        ({"vendor": "openai", "params": {"model": "omnio-v1"}}, []),
        ({"vendor": "openai", "url": SONIOX_URL, "params": {"model": "omnio-v1"}}, []),
    ],
)
def test_soniox_omnio_preview_routing_uses_resolved_mllm_config(mllm, features) -> None:
    assert required_preview_features({"mllm": mllm}) == features


def test_soniox_omnio_session_lifecycle_stays_on_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(
            area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
            headers={"x-custom": "kept"}, httpx_client=transport,
        )
        session = (
            Agent(client)
            .with_advanced_features(AdvancedFeatures(enable_rtm=True))
            .with_mllm(_soniox_omnio())
            .create_session(channel="soniox-preview", agent_uid="1", remote_uids=["100"])
        )
        session.start()
        session.say("hello")
        session.interrupt()
        session.get_history()
        session.stop()

    assert len(recorder.requests) == 5
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [SONIOX_FEATURE]
        assert request.headers["x-custom"] == "kept"
    assert str(recorder.requests[0].url).endswith("/join")
    _assert_soniox_start(recorder.requests[0])


@pytest.mark.asyncio
async def test_soniox_omnio_async_session_uses_preview() -> None:
    recorder = _Recorder()
    async with httpx.AsyncClient(transport=recorder) as transport:
        client = AsyncAgora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = (
            Agent(client)
            .with_advanced_features(AdvancedFeatures(enable_rtm=True))
            .with_mllm(_soniox_omnio())
            .create_async_session(channel="soniox-preview", agent_uid="1", remote_uids=["100"])
        )
        await session.start()
        await session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [SONIOX_FEATURE]
    _assert_soniox_start(recorder.requests[0])


class _RawMLLM(BaseMLLM):
    model_config = ConfigDict(extra="forbid")
    config: Dict[str, object]

    def to_config(self) -> Dict[str, object]:
        return dict(self.config)


def _start_raw_mllm(config: Dict[str, object]) -> httpx.Request:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        Agent(client).with_advanced_features(AdvancedFeatures(enable_rtm=True)).with_mllm(
            _RawMLLM(config=config)
        ).create_session(channel="c", agent_uid="1", remote_uids=["100"]).start()
    return recorder.requests[0]


def test_hand_written_soniox_config_routes_to_preview() -> None:
    request = _start_raw_mllm(_expected_soniox_mllm())
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [SONIOX_FEATURE]
    _assert_soniox_start(request)


@pytest.mark.parametrize(
    "params",
    [{"model": "omnio-v9", "voice": "Emma"}, {"voice": "Emma"}, None],
)
def test_hand_written_soniox_config_with_any_model_routes_to_preview(params) -> None:
    config = _expected_soniox_mllm()
    if params is None:
        del config["params"]
    else:
        config["params"] = params
    request = _start_raw_mllm(config)
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [SONIOX_FEATURE]


def test_hand_written_openai_config_with_omnio_model_stays_on_production() -> None:
    config = _expected_soniox_mllm()
    config["vendor"] = "openai"
    request = _start_raw_mllm(config)
    assert not str(request.url).startswith(PREVIEW_API_BASE_URL)
    assert PREVIEW_FEATURE_HEADER not in request.headers
