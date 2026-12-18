"""Shared helpers for AgentKit unit tests."""

import json

import httpx

from agora_agent import AgentClient, Agora, Area, AsyncAgora

TEST_APP_ID = "0" * 32
TEST_APP_CERTIFICATE = "1" * 32


def test_client(area: Area = Area.US) -> AgentClient:
    return AgentClient(area=area, app_id=TEST_APP_ID, app_certificate=TEST_APP_CERTIFICATE)


# Capture the actual v3 request after serialization.
def capture_client(calls, async_=False):
    def handle(request):
        assert request.method == "POST"
        assert request.url.path.endswith("/sessions/ephemeral")
        calls.append(json.loads(request.content))
        return httpx.Response(201, json={"agent_session_id": "session-id", "create_ts": 1, "status": "running"})

    client, transport = (AsyncAgora, httpx.AsyncClient) if async_ else (Agora, httpx.Client)
    return client(
        area=Area.US,
        app_id=TEST_APP_ID,
        app_certificate=TEST_APP_CERTIFICATE,
        httpx_client=transport(transport=httpx.MockTransport(handle)),
    )


def start_session(agent, **session_kwargs):
    calls = []
    agent = agent._clone()
    agent._client = capture_client(calls)
    agent.create_session(
        channel="channel", token="test-token", agent_uid="1", remote_uids=["100"], **session_kwargs
    ).start()
    return calls[0]


async def start_async_session(agent, **session_kwargs):
    calls = []
    agent = agent._clone()
    agent._client = capture_client(calls, True)
    await agent.create_async_session(
        channel="channel", token="test-token", agent_uid="1", remote_uids=["100"], **session_kwargs
    ).start()
    return calls[0]
