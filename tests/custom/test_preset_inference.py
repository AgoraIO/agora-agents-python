import pytest
from test_helpers import start_async_session, start_session, test_client

from agora_agent import Agent, DeepgramSTT, MiniMaxTTS, OpenAI, OpenAITTS
from agora_agent.agentkit.presets import resolve_session_presets


def test_infers_minimax_tts_preset_for_managed_model() -> None:
    tts = MiniMaxTTS(model="speech_2_8_turbo", voice_id="English_captivating_female1")
    preset, properties = resolve_session_presets(None, {"tts": tts.to_config()})

    assert preset == "minimax_speech_2_8_turbo"
    assert properties["tts"]["vendor"] == "minimax"
    assert properties["tts"]["params"] == {"voice_setting": {"voice_id": "English_captivating_female1"}}


def test_infers_hyphenated_minimax_tts_preset_model() -> None:
    tts = MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1")
    preset, properties = resolve_session_presets(None, {"tts": tts.to_config()})

    assert preset == "minimax_speech_2_6_turbo"
    assert properties["tts"]["vendor"] == "minimax"
    assert properties["tts"]["params"] == {"voice_setting": {"voice_id": "English_captivating_female1"}}


def test_infers_openai_tts_preset_when_model_omitted() -> None:
    tts = OpenAITTS(voice="alloy")
    preset, properties = resolve_session_presets(None, {"tts": tts.to_config()})

    assert preset == "openai_tts_1"
    assert properties["tts"]["vendor"] == "openai"
    assert properties["tts"]["params"] == {"voice": "alloy"}


def managed_agent():
    return (
        Agent(test_client())
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(OpenAITTS(voice="alloy"))
    )


@pytest.mark.asyncio
async def test_managed_credentials_sync_async():
    body = start_session(managed_agent())
    assert body == await start_async_session(managed_agent())
    assert "preset" not in body
    pipeline = body["agent"]["pipeline"]
    assert pipeline["asr"]["model"] == "nova-3"
    assert pipeline["llm"]["model"] == "gpt-4o-mini"
    assert pipeline["tts"]["params"]["voice"] == "alloy"
    for stage in ("asr", "llm", "tts"):
        assert pipeline[stage]["credential"] == {"mode": "managed"}


@pytest.mark.parametrize("preset", ["openai_tts_1", "openai_gpt_4o_mini", "deepgram_nova_3"])
def test_reject_legacy_preset(preset):
    with pytest.raises(ValueError, match="preset"):
        start_session(managed_agent(), preset=preset)


def test_minimax_speech_02_turbo_requires_byok() -> None:
    with pytest.raises(ValueError, match="MiniMaxTTS requires key unless using a supported Agora-managed model"):
        MiniMaxTTS(model="speech-02-turbo", voice_id="English_captivating_female1")


def test_absent_pipeline_categories_are_not_sent_as_null() -> None:
    from agora_agent.agentkit import presets

    _, properties = presets.resolve_session_presets(None, {"channel": "support", "mllm": {"vendor": "openai"}})
    assert not {"asr", "llm", "tts"} & set(properties)
