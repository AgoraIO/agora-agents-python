"""Tests for the Rime Prism speech-to-speech MLLM vendor."""

import json
from typing import Dict, List

import httpx
import pytest

from agora_agent import (
    RIME_PRISM_URL,
    Agent,
    Agora,
    Area,
    AsyncAgora,
    DeepgramSTT,
    OpenAI,
    RimePrism,
    RimeTTS,
)
from agora_agent.agentkit import AdvancedFeatures
from agora_agent.agentkit.debug import REDACTED, redact_secrets
from agora_agent.agentkit.preview import PREVIEW_API_BASE_URL, PREVIEW_FEATURE_HEADER, PreviewFeatures, required_preview_features
from agora_agent.agentkit.vendors import BaseMLLM

APP_ID = "0" * 32
APP_CERTIFICATE = "1" * 32
URL = "wss://prism.api.rime.ai/v1/realtime"
FEATURE = "avatar-actions"
PROMPT = "You are Emma, a friendly assistant."
GREETING = "Hi, I'm Emma. How can I help?"
PARAMETERS = {"mllm_direct_audio": True}


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


def _prism() -> RimePrism:
    return RimePrism(api_key="test-rime-key", instructions=PROMPT, greeting_message=GREETING)


def _expected_mllm() -> Dict[str, object]:
    return {
        "vendor": "rime",
        "url": URL,
        "api_key": "test-rime-key",
        "greeting_message": GREETING,
        "messages": [{"role": "system", "content": PROMPT}],
        "params": {"voice": "aurora"},
        "turn_detection": {"mode": "server_vad"},
    }


def _assert_start(request: httpx.Request) -> None:
    properties = json.loads(request.content)["properties"]
    assert properties["advanced_features"] == {"enable_rtm": True, "enable_mllm": True}
    assert properties["mllm"] == _expected_mllm()
    assert properties["parameters"]["mllm_direct_audio"] is True
    for absent in ("asr", "llm", "tts"):
        assert absent not in properties
    assert '"enable":' not in json.dumps(properties["mllm"])


def test_constants() -> None:
    assert RIME_PRISM_URL == URL
    assert PreviewFeatures.RIME_PRISM == FEATURE


def test_default_body() -> None:
    assert RimePrism(api_key="k").to_config() == {
        "vendor": "rime",
        "url": URL,
        "api_key": "k",
        "params": {"voice": "aurora"},
        "turn_detection": {"mode": "server_vad"},
    }
    assert _prism().to_config() == _expected_mllm()


def test_all_options() -> None:
    tool = {"type": "function", "name": "lookup", "description": "Look up", "parameters": {"type": "object"}}
    config = RimePrism(
        api_key="k",
        url="wss://example.test/realtime",
        voice="river",
        instructions="sys",
        messages=[{"role": "user", "content": "hi"}],
        greeting_message="hello",
        failure_message="sorry",
        turn_detection={"mode": "server_vad", "interrupt_mode": "interrupt"},
        params={"extra": 1},
        tools=[tool],
    ).to_config()
    assert config["vendor"] == "rime"
    assert config["url"] == "wss://example.test/realtime"
    assert config["api_key"] == "k"
    assert config["greeting_message"] == "hello"
    assert config["failure_message"] == "sorry"
    assert config["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
    ]
    assert config["params"] == {"extra": 1, "voice": "river"}
    td = config["turn_detection"]
    td = td if isinstance(td, dict) else td.model_dump(exclude_none=True)
    assert td["mode"] == "server_vad"
    assert "tools" in json.dumps(config, default=str)
    assert "enable" not in config


@pytest.mark.parametrize("kwargs", [{}, {"api_key": ""}, {"api_key": "   "}])
def test_api_key_required(kwargs) -> None:
    with pytest.raises(ValueError, match="RimePrism requires api_key"):
        RimePrism(**kwargs)


@pytest.mark.parametrize("blank", ["", "   ", None])
def test_blank_voice_and_url_use_defaults(blank) -> None:
    config = RimePrism(api_key="k", voice=blank, url=blank).to_config()
    assert config["url"] == URL
    assert config["params"] == {"voice": "aurora"}


def test_instructions_precede_messages_and_empty_messages_omitted() -> None:
    msgs = [{"role": "user", "content": "a"}]
    assert RimePrism(api_key="k", instructions="sys", messages=msgs).to_config()["messages"] == [
        {"role": "system", "content": "sys"},
        *msgs,
    ]
    assert RimePrism(api_key="k", messages=msgs).to_config()["messages"] == msgs
    assert "messages" not in RimePrism(api_key="k", messages=[]).to_config()
    assert RimePrism(api_key="k", instructions="sys", messages=[]).to_config()["messages"] == [
        {"role": "system", "content": "sys"}
    ]


def test_params_voice_used_when_no_typed_voice() -> None:
    assert RimePrism(api_key="k", params={"voice": "x"}).to_config()["params"] == {"voice": "x"}
    assert RimePrism(api_key="k", voice="  ", params={"voice": "x"}).to_config()["params"] == {"voice": "x"}


@pytest.mark.parametrize("blank", ["  ", "", None, 5])
def test_blank_params_voice_falls_back_to_default(blank) -> None:
    assert RimePrism(api_key="k", params={"voice": blank}).to_config()["params"] == {"voice": "aurora"}


def test_typed_options_win_over_params() -> None:
    config = RimePrism(api_key="k", voice="river", params={"voice": "other", "x": "y"}).to_config()
    assert config["params"] == {"voice": "river", "x": "y"}


def test_debug_redaction_hides_api_key() -> None:
    redacted = redact_secrets({"mllm": _prism().to_config()})
    assert redacted["mllm"]["api_key"] == REDACTED
    assert "test-rime-key" not in json.dumps(redacted)


@pytest.mark.parametrize(
    ("properties", "features"),
    [
        ({"mllm": {"vendor": "rime"}}, [FEATURE]),
        ({"mllm": {"vendor": "rime", "url": URL, "params": {"voice": "aurora"}}}, [FEATURE]),
        ({"tts": {"vendor": "rime", "params": {"modelId": "mist"}}}, []),
        ({"mllm": {"vendor": "openai"}}, []),
    ],
)
def test_preview_routing_uses_resolved_config(properties, features) -> None:
    assert required_preview_features(properties) == features


def _session(client, create):
    agent = Agent(client).with_advanced_features(AdvancedFeatures(enable_rtm=True)).with_mllm(_prism())
    agent = agent.with_parameters(PARAMETERS)  # type: ignore[arg-type]
    return getattr(agent, create)(channel="rime-prism", agent_uid="1", remote_uids=["100"])


def test_session_lifecycle_stays_on_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(
            area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE,
            headers={"x-custom": "kept"}, httpx_client=transport,
        )
        session = _session(client, "create_session")
        session.start()
        session.say("hello")
        session.interrupt()
        session.get_history()
        session.stop()

    assert len(recorder.requests) == 5
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]
        assert request.headers["x-custom"] == "kept"
    assert str(recorder.requests[0].url).endswith("/join")
    _assert_start(recorder.requests[0])


@pytest.mark.asyncio
async def test_async_session_uses_preview() -> None:
    recorder = _Recorder()
    async with httpx.AsyncClient(transport=recorder) as transport:
        client = AsyncAgora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = _session(client, "create_async_session")
        await session.start()
        await session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]
    _assert_start(recorder.requests[0])


class _RawMLLM(BaseMLLM):
    config: Dict[str, object]

    def to_config(self) -> Dict[str, object]:
        return dict(self.config)


def test_hand_written_rime_config_routes_to_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        Agent(client).with_advanced_features(AdvancedFeatures(enable_rtm=True)).with_mllm(
            _RawMLLM(config=_expected_mllm())
        ).create_session(channel="c", agent_uid="1", remote_uids=["100"]).start()
    request = recorder.requests[0]
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]


def test_session_with_rime_tts_stays_on_production() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = (
            Agent(client)
            .with_stt(DeepgramSTT(api_key="k"))
            .with_llm(OpenAI(model="gpt-4o-mini"))
            .with_tts(RimeTTS(key="k", speaker="astra", model_id="mist"))
            .create_session(channel="c", agent_uid="1", remote_uids=["100"])
        )
        session.start()
    request = recorder.requests[0]
    assert not str(request.url).startswith(PREVIEW_API_BASE_URL)
    assert PREVIEW_FEATURE_HEADER not in request.headers
