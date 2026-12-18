"""Gradium speaker validation and Platform serialization."""
from typing import Dict

import pytest
from pydantic import ValidationError

from agora_agent import GradiumSpeaker, GradiumTTS
from agora_agent.agentkit.v3 import module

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


def test_platform_preserves_speaker_order_and_moves_key():
    errors = []
    stage = module(GradiumTTS(api_key="gradium-key", speakers=SPEAKERS).to_config(), "tts", errors)
    assert not errors
    assert stage["params"] == {"speakers": TWO_VOICE_TTS["params"]["speakers"]}
    assert stage["credential"]["fields"] == {"api_key": "gradium-key"}
