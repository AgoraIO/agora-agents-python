import pytest
from test_helpers import start_async_session, start_session, test_client

from agora_agent import Agent, OpenAI, OpenAITTS


@pytest.mark.parametrize("source", ["agent", "session", "both"])
@pytest.mark.parametrize("stages", [0, 1, 2])
def test_v3_rejects_pipeline_id(source, stages):
    agent = Agent(test_client(), pipeline_id="studio" if source != "session" else None)
    if stages:
        agent = agent.with_llm(OpenAI(model="gpt-4o-mini"))
    if stages == 2:
        agent = agent.with_tts(OpenAITTS(voice="alloy"))
    with pytest.raises(ValueError, match="pipeline_id"):
        start_session(agent, **({"pipeline_id": "override"} if source != "agent" else {}))


@pytest.mark.asyncio
async def test_async_rejects_pipeline_id():
    with pytest.raises(ValueError, match="pipeline_id"):
        await start_async_session(Agent(test_client(), pipeline_id="studio"))


def test_skip_vendor_validation_boolean_is_deprecated() -> None:
    with pytest.warns(DeprecationWarning, match="skip_vendor_validation is deprecated"):
        properties = Agent(test_client()).to_properties(
            channel="channel",
            token="token",
            agent_uid="1",
            remote_uids=["100"],
            skip_vendor_validation=True,
        )

    payload = properties.model_dump(exclude_none=True)
    assert "asr" not in payload
    assert "llm" not in payload
    assert "tts" not in payload
