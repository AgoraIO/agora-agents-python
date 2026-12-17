"""Tests for Gradium two-voice TTS (speakers)."""

import json
from typing import Dict, List

import httpx
import pytest
from pydantic import ValidationError

from agora_agent import Agent, Agora, Area, AsyncAgora, DeepgramSTT, GradiumSpeaker, GradiumTTS, OpenAI
from agora_agent.agentkit.preview import (
    PREVIEW_API_BASE_URL,
    PREVIEW_FEATURE_HEADER,
    PreviewFeatures,
    required_preview_features,
)
from agora_agent.agentkit.vendors import BaseTTS

APP_ID = "0" * 32
APP_CERTIFICATE = "1" * 32
FEATURE = "avatar-actions"
SPEAKERS = [GradiumSpeaker(name="Harper", voice_id="voice-harper"), GradiumSpeaker(name="Nolan", voice_id="voice-nolan")]
TWO_VOICE_TTS: Dict[str, object] = {
    "vendor": "gradium",
    "params": {
        "api_key": "gradium-key",
        "speakers": [
            {"name": "Harper", "voice_id": "voice-harper"},
            {"name": "Nolan", "voice_id": "voice-nolan"},
        ],
    },
}


class _Recorder(httpx.MockTransport):
    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"agent_id": "agent-1"})


class _RawTTS(BaseTTS):
    config: Dict[str, object]

    def to_config(self) -> Dict[str, object]:
        return dict(self.config)


def _agent(client, tts) -> Agent:
    return (
        Agent(client)
        .with_stt(DeepgramSTT(api_key="k"))
        .with_llm(
            OpenAI(
                model="gpt-4o-mini",
                system_messages=[{"role": "system", "content": "Write {Harper} or {Nolan} before each speaker's words."}],
            )
        )
        .with_tts(tts)
    )


def test_feature_constant() -> None:
    assert PreviewFeatures.GRADIUM_SPEAKERS == FEATURE


def test_speakers_serialize_in_order() -> None:
    reversed_speakers = list(reversed(SPEAKERS))
    assert GradiumTTS(api_key="gradium-key", speakers=reversed_speakers).to_config() == {
        "vendor": "gradium",
        "params": {
            "api_key": "gradium-key",
            "speakers": [
                {"name": "Nolan", "voice_id": "voice-nolan"},
                {"name": "Harper", "voice_id": "voice-harper"},
            ],
        },
    }


def test_speakers_accept_dicts() -> None:
    tts = GradiumTTS(
        api_key="gradium-key",
        speakers=[{"name": "Harper", "voice_id": "voice-harper"}, {"name": "Nolan", "voice_id": "voice-nolan"}],
    )
    assert tts.to_config() == TWO_VOICE_TTS


def test_speakers_win_over_additional_params() -> None:
    tts = GradiumTTS(
        api_key="gradium-key",
        speakers=SPEAKERS[:1],
        additional_params={"speakers": [{"name": "Other", "voice_id": "other"}], "output_format": "pcm"},
    )
    assert tts.to_config()["params"] == {
        "output_format": "pcm",
        "api_key": "gradium-key",
        "speakers": [{"name": "Harper", "voice_id": "voice-harper"}],
    }
    raw = GradiumTTS(api_key="gradium-key", additional_params={"speakers": [{"name": "Raw", "voice_id": "raw"}]})
    assert raw.to_config()["params"] == {"api_key": "gradium-key", "speakers": [{"name": "Raw", "voice_id": "raw"}]}


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"speakers": []}, "GradiumTTS speakers must be a non-empty list"),
        ({"voice_id": "voice", "speakers": SPEAKERS}, "GradiumTTS accepts voice_id or speakers, not both"),
        ({"speakers": [{"name": "  ", "voice_id": "v"}]}, "GradiumSpeaker requires name"),
        ({"speakers": [{"name": "Harper", "voice_id": ""}]}, "GradiumSpeaker requires voice_id"),
        ({"speakers": [{"voice_id": "v"}]}, "name"),
        (
            {"speakers": [*SPEAKERS, {"name": "Harper", "voice_id": "other"}]},
            "GradiumTTS speaker name 'Harper' is duplicated",
        ),
        ({"speakers": [{"name": "{Harper}", "voice_id": "v"}]}, "must not contain { or }"),
        ({"speakers": [{"name": "Nol}an", "voice_id": "v"}]}, "must not contain { or }"),
    ],
)
def test_invalid_speakers_raise(kwargs, message) -> None:
    with pytest.raises(ValidationError, match=message.replace("{", r"\{").replace("}", r"\}")):
        GradiumTTS(api_key="gradium-key", **kwargs)


def test_speaker_names_are_case_sensitive() -> None:
    GradiumTTS(api_key="gradium-key", speakers=[SPEAKERS[0], {"name": "harper", "voice_id": "voice-2"}])


@pytest.mark.parametrize(
    ("properties", "features"),
    [
        ({"tts": TWO_VOICE_TTS}, [FEATURE]),
        ({"tts": {"vendor": "gradium", "params": {"speakers": ({"name": "A", "voice_id": "a"},)}}}, [FEATURE]),
        ({"tts": {"vendor": "gradium", "params": {"api_key": "k"}}}, []),
        ({"tts": {"vendor": "gradium", "params": {"api_key": "k", "voice_id": "v"}}}, []),
        ({"tts": {"vendor": "gradium", "params": {"speakers": []}}}, []),
        ({"tts": {"vendor": "gradium", "params": {"speakers": "Harper"}}}, []),
        ({"tts": {"vendor": "gradium"}}, []),
        ({"tts": {"vendor": "rime", "params": {"speakers": [{"name": "A", "voice_id": "a"}]}}}, []),
        ({"tts": TWO_VOICE_TTS, "mllm": {"vendor": "rime"}}, [FEATURE]),
    ],
)
def test_preview_routing_uses_resolved_config(properties, features) -> None:
    assert required_preview_features(properties) == features


def test_session_with_speakers_uses_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = _agent(client, GradiumTTS(api_key="gradium-key", speakers=SPEAKERS)).create_session(
            channel="c", agent_uid="1", remote_uids=["100"]
        )
        session.start()
        session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]
    assert str(recorder.requests[0].url).endswith("/join")
    assert json.loads(recorder.requests[0].content)["properties"]["tts"] == TWO_VOICE_TTS


@pytest.mark.asyncio
async def test_async_session_with_speakers_uses_preview() -> None:
    recorder = _Recorder()
    async with httpx.AsyncClient(transport=recorder) as transport:
        client = AsyncAgora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        session = _agent(client, GradiumTTS(api_key="gradium-key", speakers=SPEAKERS)).create_async_session(
            channel="c", agent_uid="1", remote_uids=["100"]
        )
        await session.start()
        await session.stop()

    assert len(recorder.requests) == 2
    for request in recorder.requests:
        assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
        assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]


def test_hand_written_two_voice_config_routes_to_preview() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        _agent(client, _RawTTS(config=TWO_VOICE_TTS)).create_session(
            channel="c", agent_uid="1", remote_uids=["100"]
        ).start()
    request = recorder.requests[0]
    assert str(request.url).startswith(f"{PREVIEW_API_BASE_URL}/")
    assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [FEATURE]


def test_single_voice_gradium_stays_on_production() -> None:
    recorder = _Recorder()
    with httpx.Client(transport=recorder) as transport:
        client = Agora(area=Area.US, app_id=APP_ID, app_certificate=APP_CERTIFICATE, httpx_client=transport)
        _agent(client, GradiumTTS(api_key="gradium-key", voice_id="voice")).create_session(
            channel="c", agent_uid="1", remote_uids=["100"]
        ).start()
    request = recorder.requests[0]
    assert not str(request.url).startswith(PREVIEW_API_BASE_URL)
    assert PREVIEW_FEATURE_HEADER not in request.headers
