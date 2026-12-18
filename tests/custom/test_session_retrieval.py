import httpx
import pytest
from test_v3_preview import make_client

from agora_agent import AgentSession, AsyncAgentSession
from agora_agent.v3.errors import V3ApiError


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("status", ["RUNNING", "STOPPED", "FAILED", "missing"])
async def test_retrieve_session(asynchronous, status):
    requests = []

    def handler(request):
        requests.append((request.method, request.url.path))
        if status == "missing":
            return httpx.Response(404, json={"reason": "TaskNotFound", "detail": "unknown session"})
        return httpx.Response(200, json={"agent_session_id": "run", "status": status, "create_ts": 1})

    client = make_client(handler, asynchronous, basic=True)

    async def retrieve():
        if asynchronous:
            return await AsyncAgentSession.get(client, "run")
        return AgentSession.get(client, "run")

    if status == "missing":
        with pytest.raises(V3ApiError) as error:
            await retrieve()
        assert error.value.status_code == 404
        return

    session = await retrieve()
    path = "/conversational-ai/v1/projects/project/sessions/run"
    assert session.id == "run"
    assert session.status == ("error" if status == "FAILED" else status.lower())
    assert requests == [("GET", path)]
    if status == "RUNNING":
        if asynchronous:
            await session.update({"token": "renewed"})
            await session.stop()
        else:
            session.update({"token": "renewed"})
            session.stop()
        assert requests[1:] == [("PATCH", path), ("POST", path + ":stop")]
    else:
        for action in (session.start, session.stop, lambda: session.update({"token": "renewed"})):
            with pytest.raises(RuntimeError):
                result = action()
                if asynchronous:
                    await result
        assert len(requests) == 1
        info = await session.get_info() if asynchronous else session.get_info()
        assert info["status"] == status
