import httpx
import pytest

from agora_agent import Agent, Agora, Area, AsyncAgora

TURN_ENDS = [
    pytest.param({"type": "ok", "metadata": {"playback_duration_ms": 300}}, id="normal-completion"),
    pytest.param(
        {
            "type": "interrupted",
            "metadata": {
                "playback_duration_ms": 120,
                "intended_playback_duration_ms": 300,
                "caused_by": "start_of_speech",
            },
        },
        id="interrupted-playback",
    ),
    pytest.param(
        {"type": "interrupted", "metadata": {"playback_duration_ms": 0, "intended_playback_duration_ms": 0}},
        id="zero-durations",
    ),
    pytest.param({"type": "interrupted", "metadata": {"caused_by": "api_interrupt"}}, id="legacy-response"),
]


@pytest.mark.parametrize("end", TURN_ENDS)
def test_turn_response_metadata(end):
    from agora_agent.agents.types.get_turns_agents_response import GetTurnsAgentsResponse

    assert_playback(GetTurnsAgentsResponse.model_validate({"turns": [{"turn_id": 1, "end": end}]}), end, 1)


def turn_transport(requests):
    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_session_id": "s", "create_ts": 1, "status": "RUNNING"})

    return httpx.MockTransport(handle)


def assert_playback(response, end, turn_count):
    assert len(response.turns) == turn_count
    for turn in response.turns:
        metadata = turn.end.metadata
        assert metadata.playback_duration_ms == end["metadata"].get("playback_duration_ms")
        assert metadata.intended_playback_duration_ms == end["metadata"].get("intended_playback_duration_ms")
        assert turn.end.model_dump(exclude_none=True) == end


def test_sync_v3_rejects_turn_playback():
    requests = []
    with httpx.Client(transport=turn_transport(requests)) as http_client:
        client = Agora(area=Area.US, app_id="0" * 32, app_certificate="1" * 32, httpx_client=http_client)
        session = Agent(client).create_session(channel="test", token="rtc-token", agent_uid="1", remote_uids=["100"])
        session.start()
        with pytest.raises(NotImplementedError):
            session.get_turns(page_index=1, page_size=1)
        with pytest.raises(NotImplementedError):
            session.get_all_turns(page_size=1)
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/sessions/ephemeral")


@pytest.mark.asyncio
async def test_async_v3_rejects_turn_playback():
    requests = []
    async with httpx.AsyncClient(transport=turn_transport(requests)) as http_client:
        client = AsyncAgora(area=Area.US, app_id="0" * 32, app_certificate="1" * 32, httpx_client=http_client)
        session = Agent(client).create_async_session(
            channel="test", token="rtc-token", agent_uid="1", remote_uids=["100"]
        )
        await session.start()
        with pytest.raises(NotImplementedError):
            await session.get_turns(page_index=1, page_size=1)
        with pytest.raises(NotImplementedError):
            await session.get_all_turns(page_size=1)
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/sessions/ephemeral")
