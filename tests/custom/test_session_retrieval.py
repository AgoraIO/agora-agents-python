import httpx
import pytest
from test_v3_preview import make_client

from agora_agent import AgentSession, AsyncAgentSession
from agora_agent.v3.errors import V3ApiError


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("status", ["running", "stopped", "failed", "missing"])
async def test_retrieve_session(asynchronous, status):
    requests = []

    def handler(request):
        requests.append((request.method, request.url.path))
        if status == "missing":
            return httpx.Response(404, json={"reason": "TaskNotFound", "detail": "unknown session"})
        if request.url.path.endswith((":speak", ":inject", ":interrupt")):
            return httpx.Response(200, json={"agent_session_id": "run", "channel": "room", "start_ts": 1})
        return httpx.Response(200, json={"agent_session_id": "run", "status": status, "create_ts": 1, "stop_ts": None, "failure": None})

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
    assert session.status == ("error" if status == "failed" else status)
    assert requests == [("GET", path)]
    if status == "running":
        if asynchronous:
            await session.update({"token": "renewed"})
            assert (await session.speak("hello"))["agent_session_id"] == "run"
            assert (await session.inject([{"role": "user", "content": "check"}]))["agent_session_id"] == "run"
            assert (await session.interrupt())["agent_session_id"] == "run"
            await session.stop()
        else:
            session.update({"token": "renewed"})
            assert session.speak("hello")["agent_session_id"] == "run"
            assert session.inject([{"role": "user", "content": "check"}])["agent_session_id"] == "run"
            assert session.interrupt()["agent_session_id"] == "run"
            session.stop()
        assert requests[1:] == [
            ("PATCH", path),
            ("POST", path + ":speak"),
            ("POST", path + ":inject"),
            ("POST", path + ":interrupt"),
            ("POST", path + ":stop"),
        ]
    else:
        for action in (
            session.start,
            session.stop,
            lambda: session.update({"token": "renewed"}),
            lambda: session.speak("hello"),
            lambda: session.inject([{"role": "user", "content": "hi"}]),
            session.interrupt,
        ):
            with pytest.raises(RuntimeError):
                result = action()
                if asynchronous:
                    await result
        assert len(requests) == 1
        info = await session.get_info() if asynchronous else session.get_info()
        assert info["status"] == status
