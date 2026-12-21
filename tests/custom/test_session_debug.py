"""``debug=True`` on a session prints each API call, without credentials."""
import asyncio
import json

import httpx
import pytest

from agora_agent import Agent, Agora, Area, AsyncAgora, DeepgramSTT
from agora_agent.agentkit.vendors import AmazonBedrock, AmazonTTS

SECRETS = ("secret-llm-access", "secret-llm-key", "secret-header", "secret-tts-access", "secret-tts-key")


def _session(client, debug):
    agent = (
        Agent(client=client)
        .with_stt(DeepgramSTT(model="nova-3", language="en"))
        .with_llm(AmazonBedrock(access_key="secret-llm-access", secret_key="secret-llm-key", region="us-east-1", model="m",
                                headers={"X-Custom": "secret-header"}))
        .with_tts(AmazonTTS(access_key="secret-tts-access", secret_key="secret-tts-key", region="us-east-1",
                            voice_id="Joanna", engine="neural"))
    )
    create = agent.create_async_session if isinstance(client, AsyncAgora) else agent.create_session
    return create(channel="demo", agent_uid="1", remote_uids=["100"], debug=debug)


@pytest.mark.parametrize("is_async", [False, True])
@pytest.mark.parametrize("debug", [True, False])
def test_session_debug_prints_redacted_requests(capsys, is_async, debug):
    sent = []

    def handler(request):
        sent.append(request.content.decode())
        return httpx.Response(200, json={"agent_session_id": "run", "status": "RUNNING", "create_ts": 1})

    options = dict(area=Area.US, app_id="abcdef0123456789abcdef0123456789", app_certificate="1" * 32)
    transport = httpx.MockTransport(handler)
    if is_async:
        async def run():
            async with httpx.AsyncClient(transport=transport) as http:
                session = _session(AsyncAgora(httpx_client=http, **options), debug)
                await session.start()
                await session.stop()
        asyncio.run(run())
    else:
        with httpx.Client(transport=transport) as http:
            session = _session(Agora(httpx_client=http, **options), debug)
            session.start()
            session.stop()

    output = capsys.readouterr().out
    if not debug:
        assert output == ""
        return
    assert "[Agora Debug] POST https://agents.api.agora.io/v1/projects/" in output
    assert "/sessions/ephemeral" in output and "/sessions/run" in output
    assert '"channel": "demo"' in output and '"authorization"' in output
    assert "abcdef0123456789abcdef0123456789" not in output
    assert json.loads(sent[0])["transport"]["token"] not in output
    for secret in SECRETS:
        assert secret not in output
        assert secret in sent[0]
