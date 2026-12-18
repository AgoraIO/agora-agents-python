import pytest
from test_helpers import start_session
from test_helpers import test_client as make_client

from agora_agent import Agent, OpenAI, OpenAITTS, RtzrSTT
from agora_agent.agentkit.v3 import module


def test_rtzr_ephemeral_credentials():
    agent = (
        Agent(make_client())
        .with_stt(RtzrSTT(client_id="id", client_secret="secret", language="ko", use_disfluency_filter=False))
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(OpenAITTS(voice="alloy"))
    )
    asr = start_session(agent)["agent"]["pipeline"]["asr"]
    assert asr["credential"] == {"mode": "byok", "fields": {"client_id": "id", "client_secret": "secret"}}
    assert asr["language"] == "ko"
    assert asr["params"] == {"use_disfluency_filter": False}


@pytest.mark.parametrize(("mode", "params"), [("managed", {"api_key": "unexpected"}), ("byok", {})])
def test_conflicting_credentials(mode, params):
    errors = []
    module({"vendor": "cartesia", "credential_mode": mode, "params": params}, "tts", errors)
    assert "tts.credential_mode" in errors
