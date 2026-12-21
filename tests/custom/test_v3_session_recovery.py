"""Stopping and restarting sessions must never lose a live session or block a legitimate start."""
import asyncio
import inspect

import httpx
import pytest
from test_v3_preview import configured, make_client

from agora_agent.core.api_error import ApiError

both = pytest.mark.parametrize("async_", [False, True])
pytestmark = pytest.mark.asyncio


class Server:
    """Replays queued replies per operation and records requests."""

    def __init__(self, **replies):
        self.replies = {key: list(value) for key, value in replies.items()}
        self.calls = []

    def __call__(self, request):
        path = request.url.path
        op = "stop" if path.endswith(":stop") else "get" if request.method == "GET" else "start"
        target = path.rsplit("/", 1)[-1].split(":")[0]
        self.calls.append(op if op == "start" else f"{op} {target}")
        self.keys = [*getattr(self, "keys", []), request.headers.get("Idempotency-Key")]
        reply = self.replies[op].pop(0)
        if isinstance(reply, Exception):
            raise reply
        code, body = reply
        return httpx.Response(code, json=body)


def ok(id_="s1", status="running", code=201):
    return code, {"agent_session_id": id_, "status": status, "create_ts": 1}


def problem(code, reason):
    return code, {"reason": reason}


TIMEOUT = httpx.ReadTimeout("slow")


async def call(result):
    return await result if inspect.isawaitable(result) else result


def rtc(server, async_):
    agent = configured(make_client(server, async_))
    return (agent.create_async_session if async_ else agent.create_session)(channel="r", agent_uid="1", remote_uids=["2"])


def phone(server, async_, **options):
    from agora_agent.agentkit.session_backend import create_call
    agent = configured(make_client(server, async_, basic=True))
    return create_call(agent, from_number="11111111-1111-4111-8111-111111111111", to="+14155550100", asynchronous=async_, **options)


@both
@pytest.mark.parametrize("failure", [TIMEOUT, httpx.ConnectError("down"), problem(429, "Busy"), problem(500, "X"), problem(504, "TaskOperationTimeout"), problem(404, "ProjectNotFound")])
async def test_failed_stop_keeps_the_session_and_can_be_retried(async_, failure):
    server = Server(start=[ok()], stop=[failure, ok(status="stopped", code=200)])
    session = rtc(server, async_)
    errors, stopped = [], []
    session.on("error", errors.append)
    session.on("stopped", stopped.append)
    await call(session.start())
    with pytest.raises(Exception):
        await call(session.stop())
    assert (session.id, session.status, len(errors), stopped) == ("s1", "error", 1, [])
    await call(session.stop())
    assert (session.status, len(stopped)) == ("stopped", 1)
    assert server.calls == ["start", "stop s1", "stop s1"]
    with pytest.raises(RuntimeError, match="stopped"):
        await call(session.stop())


@both
@pytest.mark.parametrize("reply,status,events", [
    (ok(status="stopping", code=200), "stopping", 0),
    (ok(status="stopped", code=200), "stopped", 1),
    (problem(404, "TaskNotFound"), "stopped", 1),
    (problem(409, "TaskNotRunning"), "stopped", 1),
    (problem(409, "TaskConflict"), "stopping", 0),
])
async def test_stop_outcomes(async_, reply, status, events):
    session = rtc(Server(start=[ok()], stop=[reply]), async_)
    stopped = []
    session.on("stopped", stopped.append)
    await call(session.start())
    await call(session.stop())
    assert (session.status, len(stopped)) == (status, events)


@both
@pytest.mark.parametrize("reply,raises", [
    (problem(404, "TaskNotFound"), False), (problem(409, "TaskNotRunning"), False), (problem(409, "TaskConflict"), False),
    (problem(404, "ProjectNotFound"), True), (problem(409, "Other"), True), (problem(504, "TaskOperationTimeout"), True),
])
async def test_client_stop_agent_outcomes(async_, reply, raises):
    client = make_client(Server(stop=[reply]), async_)
    if raises:
        with pytest.raises(ApiError):
            await call(client.stop_agent("s1"))
    else:
        await call(client.stop_agent("s1"))


@both
@pytest.mark.parametrize("make", [rtc, phone])
@pytest.mark.parametrize("stop", [ok(status="stopping", code=200), TIMEOUT])
@pytest.mark.parametrize("lookup", [ok(status="stopped", code=200), ok(status="failed", code=200), problem(404, "TaskNotFound")])
async def test_restart_proceeds_once_the_previous_session_has_ended(async_, make, stop, lookup):
    server = Server(start=[ok(), ok("s2")], stop=[stop], get=[lookup])
    session = make(server, async_)
    await call(session.start())
    try:
        await call(session.stop())
    except Exception:
        pass
    assert await call(session.start()) == "s2"
    assert server.calls == ["start", "stop s1", "get s1", "start"]


@both
@pytest.mark.parametrize("status", ["running", "stopping", "queued"])
async def test_restart_is_refused_while_the_previous_session_is_active(async_, status):
    server = Server(start=[ok()], stop=[TIMEOUT, ok(status="stopped", code=200)], get=[ok(status=status, code=200)])
    session = rtc(server, async_)
    await call(session.start())
    with pytest.raises(Exception):
        await call(session.stop())
    with pytest.raises(RuntimeError, match="s1 is still active"):
        await call(session.start())
    await call(session.stop())
    assert server.calls == ["start", "stop s1", "get s1", "stop s1"]


@both
async def test_failed_lookup_lets_rtc_restart(async_):
    server = Server(start=[ok(), problem(409, "TaskConflict"), ok("s2")], stop=[TIMEOUT], get=[TIMEOUT, TIMEOUT])
    session = rtc(server, async_)
    await call(session.start())
    with pytest.raises(Exception):
        await call(session.stop())
    with pytest.raises(ApiError):
        await call(session.start())
    # The failed start leaves the previous session reachable.
    assert session.id == "s1"
    assert await call(session.start()) == "s2"


@both
async def test_failed_restart_leaves_the_previous_session_stoppable(async_):
    server = Server(start=[ok(), problem(409, "TaskConflict")], stop=[TIMEOUT, ok(status="stopped", code=200)], get=[TIMEOUT])
    session = rtc(server, async_)
    await call(session.start())
    with pytest.raises(Exception):
        await call(session.stop())
    with pytest.raises(ApiError):
        await call(session.start())
    await call(session.stop())
    assert server.calls[-1] == "stop s1"


@both
async def test_failed_lookup_blocks_a_phone_restart(async_):
    server = Server(start=[ok()], stop=[TIMEOUT, ok(status="stopped", code=200)], get=[TIMEOUT])
    session = phone(server, async_)
    await call(session.start())
    with pytest.raises(Exception):
        await call(session.stop())
    with pytest.raises(RuntimeError, match="s1 has ended"):
        await call(session.start())
    await call(session.stop())
    assert server.calls.count("start") == 1


@both
@pytest.mark.parametrize("failure", [TIMEOUT, httpx.ConnectError("down"), problem(504, "TaskOperationTimeout"), (201, {"status": "running"})])
async def test_ambiguous_first_start(async_, failure):
    server = Server(start=[failure, ok()])
    session = rtc(server, async_)
    with pytest.raises(Exception):
        await call(session.start())
    assert await call(session.start()) == "s1"

    server = Server(start=[failure])
    call_session = phone(server, async_)
    with pytest.raises(Exception):
        await call(call_session.start())
    with pytest.raises(RuntimeError, match="dial twice"):
        await call(call_session.start())
    assert server.calls == ["start"]

    server = Server(start=[failure, ok()])
    keyed = phone(server, async_, idempotency_key="call-1")
    with pytest.raises(Exception):
        await call(keyed.start())
    assert await call(keyed.start()) == "s1"
    assert server.keys == ["call-1", "call-1"]


@both
async def test_phone_start_can_be_retried_after_a_clear_rejection(async_):
    session = phone(Server(start=[problem(429, "ConcurrencyLimitExceeded"), ok()]), async_)
    with pytest.raises(ApiError):
        await call(session.start())
    assert await call(session.start()) == "s1"


@both
async def test_known_ended_session_restarts_without_a_lookup(async_):
    server = Server(start=[ok(), ok("s2")], stop=[ok(status="stopped", code=200)])
    session = rtc(server, async_)
    await call(session.start())
    await call(session.stop())
    assert await call(session.start()) == "s2"
    assert server.calls == ["start", "stop s1", "start"]


@both
async def test_unknown_start_status_keeps_a_stoppable_session(async_):
    session = rtc(Server(start=[ok(status="queued")], stop=[ok(status="stopped", code=200)]), async_)
    assert await call(session.start()) == "s1"
    assert session.status == "queued"
    with pytest.raises(RuntimeError, match="queued"):
        await call(session.start())
    await call(session.stop())


@both
async def test_failed_start_status_has_ended(async_):
    server = Server(start=[ok(status="failed"), ok("s2")])
    session = rtc(server, async_)
    assert await call(session.start()) == "s1"
    assert session.status == "error"
    with pytest.raises(RuntimeError):
        await call(session.stop())
    assert await call(session.start()) == "s2"


async def test_cancelled_stop_can_be_retried():
    entered = asyncio.Event()
    stops = 0

    async def handler(request):
        nonlocal stops
        if request.url.path.endswith(":stop"):
            stops += 1
            if stops == 1:
                entered.set()
                await asyncio.Event().wait()
            return httpx.Response(200, json=ok(status="stopped")[1])
        return httpx.Response(201, json=ok()[1])

    session = rtc(handler, True)
    await session.start()
    task = asyncio.create_task(session.stop())
    await asyncio.wait_for(entered.wait(), 3)
    with pytest.raises(RuntimeError):
        await session.start()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert session.id == "s1"
    await session.stop()
    assert session.status == "stopped"


async def test_cancelled_lookup_and_phone_start():
    entered = asyncio.Event()

    async def handler(request):
        if request.url.path.endswith(":stop"):
            return httpx.Response(200, json=ok(status="stopping")[1])
        if request.method == "GET" or phone_call:
            entered.set()
            await asyncio.Event().wait()
        return httpx.Response(201, json=ok()[1])

    phone_call = False
    session = rtc(handler, True)
    await session.start()
    await session.stop()
    task = asyncio.create_task(session.start())
    await asyncio.wait_for(entered.wait(), 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (session.id, session.status) == ("s1", "stopping")
    await session.stop()

    phone_call = True
    entered.clear()
    outbound = phone(handler, True)
    task = asyncio.create_task(outbound.start())
    await asyncio.wait_for(entered.wait(), 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    with pytest.raises(RuntimeError, match="dial twice"):
        await outbound.start()


@both
async def test_a_server_idle_session_is_starting_and_leaves_early_operations_to_the_api(async_):
    server = Server(
        start=[ok(status="idle")] + [problem(409, "TaskNotRunning"), (200, {"agent_session_id": "s1"})] * 4,
        get=[ok(status="IDLE", code=200), ok(code=200)],
        stop=[ok(status="stopping", code=200)],
    )
    session = rtc(server, async_)
    assert session.status == "idle"
    await call(session.start())
    assert (session.id, session.status) == ("s1", "starting")
    with pytest.raises(RuntimeError, match="starting"):
        await call(session.start())
    operations = [
        lambda: session.say("hi"),
        lambda: session.inject([{"role": "user", "content": "hi"}]),
        lambda: session.interrupt(),
        lambda: session.update({"token": "new"}),
    ]
    for operation in operations:
        with pytest.raises(ApiError) as error:
            await call(operation())
        assert error.value.status_code == 409
        await call(operation())
    await call(session.get_info())
    assert session.status == "starting"
    await call(session.get_info())
    assert session.status == "running"
    await call(session.stop())
    assert session.status == "stopping"


@both
async def test_a_starting_session_can_be_stopped_and_retrieved(async_):
    from agora_agent import AgentSession, AsyncAgentSession

    client = make_client(Server(get=[ok(status="idle", code=200)], stop=[ok(status="stopped", code=200)]), async_)
    session = await call((AsyncAgentSession if async_ else AgentSession).get(client, "s1"))
    assert session.status == "starting"
    await call(session.stop())
    assert session.status == "stopped"


@both
async def test_no_operation_runs_before_the_start_response(async_):
    session = rtc(Server(), async_)
    session._status = "starting"
    for operation in (lambda: session.speak("hi"), session.interrupt):
        with pytest.raises(RuntimeError, match="starting"):
            await call(operation())
