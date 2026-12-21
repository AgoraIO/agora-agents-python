"""Mapping of AgentKit builders onto saved-agent and session requests."""
import pytest
from test_v3_preview import configured, make_client

from agora_agent.agentkit.v3 import build_body, replacement_patch


def test_tts_vendor_change_clears_params_model_only():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1", "voice": "alloy"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "microsoft", "params": {"voice_name": "en-US-AvaNeural"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts["params"] == {"voice_name": "en-US-AvaNeural", "model": None, "voice": None}
    assert "model" not in tts


def test_tts_read_only_model_is_not_patched_when_params_model_is_kept():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "params": {"model": "tts-1-hd"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts == {"vendor": "openai", "params": {"model": "tts-1-hd"}}


@pytest.mark.parametrize("level", ["high", "low"])
@pytest.mark.parametrize("nested", [False, True])
def test_gemini_sensitivity_values_are_normalized(level, nested):
    from agora_agent import Agent, GeminiLive

    values = {
        "start_of_speech_sensitivity": f"START_SENSITIVITY_{level.upper()}",
        "end_of_speech_sensitivity": f"END_SENSITIVITY_{level.upper()}",
    }
    turn = {"mode": "server_vad", "server_vad_config": values} if nested else {"type": "server_vad", **values}
    client = make_client(lambda _: pytest.fail("must not send"))
    agent = Agent(client=client).with_mllm(GeminiLive(api_key="key")).with_turn_detection(turn)
    assert build_body(agent)["pipeline"]["turn_detection"] == {
        "type": "server_vad", "start_of_speech_sensitivity": level, "end_of_speech_sensitivity": level,
    }


def test_tencent_tts_credentials_leave_params():
    from agora_agent.cn import TencentTTS

    from agora_agent.agentkit.v3 import module

    errors = []
    tts = module(TencentTTS(app_id="app", secret_id="id", secret_key="key", voice_type=1).to_config(), "tts", errors)
    assert errors == []
    assert tts["credential"] == {"mode": "byok", "fields": {"secret_id": "id", "secret_key": "key"}}
    assert tts["params"] == {"app_id": "app", "voice_type": 1}
