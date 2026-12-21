"""GA ``GET /v1/projects/{appid}/sessions/{agent_session_id}/history`` (offline, mocked HTTP)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest
from test_v3_preview import configured, make_client

from agora_agent import AgentSession, AsyncAgentSession, V3ApiError
from agora_agent.v3 import types as T

SID = "a42ac95tp25py49fc37hp94vm67ht52h"
HISTORY_PATH = f"/conversational-ai/v1/projects/project/sessions/{SID}/history"
ROOT = Path(__file__).resolve().parents[2]


def _history(status: str = "running", **extra: Any) -> Dict[str, Any]:
    """A GA history window: greeting, voice turn, :speak line and :inject turn."""
    return {
        "agent_session_id": SID,
        "status": status,
        "start_ts": 1737111452,
        "items": [
            # Greeting: assistant playback with timing but never audio_processing_delay_ms.
            {"role": "assistant", "content": "Hi, how can I help?", "turn_id": 1,
             "speech_started_ms": 1737111452600, "speech_ended_ms": 1737111453900},
            # Voice input: every timing field measured, including a valid 0 ms delay.
            {"role": "user", "content": "Is my order ready?", "turn_id": 2,
             "speech_started_ms": 1737111454100, "speech_ended_ms": 1737111455500,
             "audio_processing_delay_ms": 0},
            {"role": "assistant", "content": "Let me check.", "turn_id": 2},
            # :speak — text spoken by the agent, no timing reported.
            {"role": "assistant", "content": "Your order ships today."},
            # :inject — typed user text has no audio processing delay.
            {"role": "user", "content": "Thanks!", "turn_id": 3},
        ],
        **extra,
    }


async def _call(value: Any, async_: bool) -> Any:
    return await value if async_ else value


# ---------------------------------------------------------------------------
# Low-level client: sessions.history / sessions.with_raw_response.history
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("status", ["running", "stopped", "failed"])
async def test_history_200_decodes_turns_status_and_timing(async_: bool, status: str) -> None:
    requests: List[httpx.Request] = []
    payload = _history(status)

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload, headers={"Agora-Request-Id": "req-history", "Cache-Control": "no-store"})

    client = make_client(handler, async_)
    raw = await _call(client.sessions.with_raw_response.history(agent_session_id=SID), async_)
    history: T.SessionHistory = await _call(client.sessions.history(agent_session_id=SID), async_)

    for request in requests:
        assert request.method == "GET"
        assert request.url.path == HISTORY_PATH
        assert request.content == b""
        assert dict(request.url.params) == {}
        assert request.headers["Authorization"] == 'agora token="raw-token"'
    assert raw.status_code == 200
    assert raw.headers["Cache-Control"] == "no-store"
    assert raw.headers["Agora-Request-Id"] == "req-history"
    assert raw.data == history == payload

    # Status is the full SessionStatus enum (forward compatible with retained history).
    assert history["status"] == status
    # start_ts is Unix seconds, not milliseconds.
    assert history["start_ts"] == 1737111452
    assert history["start_ts"] < 10**10
    items = history["items"]
    assert [m["role"] for m in items] == ["assistant", "user", "assistant", "assistant", "user"]
    greeting, voice, reply, spoken, injected = items
    assert greeting["turn_id"] == 1 and "audio_processing_delay_ms" not in greeting
    assert voice["speech_started_ms"] == 1737111454100 and voice["speech_ended_ms"] == 1737111455500
    assert voice["audio_processing_delay_ms"] == 0
    assert "speech_started_ms" not in reply
    assert spoken == {"role": "assistant", "content": "Your order ships today."}
    assert injected == {"role": "user", "content": "Thanks!", "turn_id": 3}
    assert all("audio_processing_delay_ms" not in m for m in items if m["role"] == "assistant")


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_history_empty_items_and_optional_start_ts(async_: bool) -> None:
    payload = {"agent_session_id": SID, "status": "running", "items": []}
    client = make_client(lambda _: httpx.Response(200, json=payload), async_)
    history = await _call(client.sessions.history(agent_session_id=SID), async_)
    assert history == payload
    assert history["items"] == []
    assert "start_ts" not in history


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_history_accepts_unknown_additive_fields(async_: bool) -> None:
    """Phase 2 enrichment (retained history, extra metadata) must not break GA callers."""
    payload = _history(
        "stopped",
        stop_ts=1737111999,
        retention={"mode": "full", "expires_ts": 1739703999},
        next_cursor=None,
    )
    payload["items"][1]["confidence"] = 0.97
    payload["items"][2]["tool_calls"] = [{"name": "lookup_order"}]
    client = make_client(lambda _: httpx.Response(200, json=payload), async_)
    history = await _call(client.sessions.history(agent_session_id=SID), async_)
    assert history == payload
    assert history["stop_ts"] == 1737111999  # type: ignore[typeddict-item]
    assert history["items"][1]["confidence"] == 0.97  # type: ignore[typeddict-item]


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_history_lowercases_status_like_other_session_reads(async_: bool) -> None:
    client = make_client(lambda _: httpx.Response(200, json={"agent_session_id": SID, "status": "RUNNING", "items": []}), async_)
    history = await _call(client.sessions.history(agent_session_id=SID), async_)
    assert history["status"] == "running"


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_history_explicit_appid_and_path_segment_encoding(async_: bool) -> None:
    seen: List[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.raw_path)
        return httpx.Response(200, json={"agent_session_id": "s/a", "status": "running", "items": []})

    client = make_client(handler, async_)
    await _call(client.sessions.history(agent_session_id="s/a", appid="other"), async_)
    assert seen == [b"/conversational-ai/v1/projects/other/sessions/s%2Fa/history"]


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize(
    "status_code,reason,detail",
    [
        (403, "HistoryDisabled", "This session does not allow history retrieval."),
        (404, "TaskNotFound", "No accessible session remains in this project. An erased session can also return 404."),
        (409, "TaskNotRunning", "This view is available only while the session is running."),
    ],
)
async def test_history_errors_preserve_status_request_id_detail_and_reason(
    async_: bool, status_code: int, reason: str, detail: str
) -> None:
    body = {"reason": reason, "detail": detail}
    client = make_client(
        lambda _: httpx.Response(status_code, json=body, headers={"Agora-Request-Id": f"req-{status_code}"}),
        async_,
    )
    with pytest.raises(V3ApiError) as caught:
        await _call(client.sessions.history(agent_session_id=SID), async_)
    err = caught.value
    assert err.status_code == status_code
    assert err.reason == reason
    assert err.detail == detail
    assert err.request_id == f"req-{status_code}"
    assert err.body == body
    assert reason in str(err) and f"req-{status_code}" in str(err)


# ---------------------------------------------------------------------------
# AgentKit: AgentSession.history() / AsyncAgentSession.history()
# ---------------------------------------------------------------------------


def _session_handler(calls: List[httpx.Request], history: Dict[str, Any]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path.endswith("/history"):
            return httpx.Response(200, json=history, headers={"Cache-Control": "no-store"})
        if path.endswith(":stop"):
            return httpx.Response(200, json={"agent_session_id": SID, "agent_id": None, "status": "stopping",
                                             "create_ts": 1737111450, "start_ts": 1737111452, "stop_ts": None, "failure": None})
        return httpx.Response(201, json={"agent_session_id": SID, "agent_id": None, "agent_name": "", "status": "running",
                                         "create_ts": 1737111450, "start_ts": 1737111452, "stop_ts": None,
                                         "labels": {}, "failure": None})
    return handler


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_agentkit_session_history_delegates_to_sessions_history(async_: bool) -> None:
    calls: List[httpx.Request] = []
    payload = _history(future_field={"nested": True})
    client = make_client(_session_handler(calls, payload), async_)
    agent = configured(client)
    session = (agent.create_async_session if async_ else agent.create_session)(
        channel="room", agent_uid="1", remote_uids=["2"]
    )
    assert await _call(session.start(), async_) == SID
    history = await _call(session.history(), async_)
    assert history == payload
    assert history["future_field"] == {"nested": True}
    assert calls[-1].method == "GET"
    assert calls[-1].url.path == HISTORY_PATH
    assert calls[-1].content == b""
    assert session.status == "running"  # a history read does not change local state


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_agentkit_session_history_not_started_guard(async_: bool) -> None:
    client = make_client(lambda _: pytest.fail("must not send"), async_)
    agent = configured(client)
    session = (agent.create_async_session if async_ else agent.create_session)(
        channel="room", agent_uid="1", remote_uids=["2"]
    )
    with pytest.raises(RuntimeError, match="Cannot read history in idle state; start the session first"):
        await _call(session.history(), async_)


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_agentkit_session_history_after_stop_surfaces_task_not_running(async_: bool) -> None:
    """History is not gated locally on status, so the server decides (and Phase 2 can serve retained history)."""
    calls: List[httpx.Request] = []
    base = _session_handler(calls, _history())

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/history"):
            calls.append(request)
            return httpx.Response(409, json={"reason": "TaskNotRunning", "detail": "This view is available only while the session is running."},
                                  headers={"Agora-Request-Id": "req-stopped"})
        return base(request)

    client = make_client(handler, async_)
    agent = configured(client)
    session = (agent.create_async_session if async_ else agent.create_session)(
        channel="room", agent_uid="1", remote_uids=["2"]
    )
    await _call(session.start(), async_)
    await _call(session.stop(), async_)
    with pytest.raises(V3ApiError) as caught:
        await _call(session.history(), async_)
    assert caught.value.status_code == 409
    assert caught.value.reason == "TaskNotRunning"
    assert caught.value.request_id == "req-stopped"
    assert calls[-1].url.path == HISTORY_PATH


@pytest.mark.asyncio
@pytest.mark.parametrize("async_", [False, True])
async def test_agentkit_retrieved_session_history(async_: bool) -> None:
    requests: List[tuple] = []
    payload = _history("stopped")

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        if request.url.path.endswith("/history"):
            return httpx.Response(200, json=payload)
        return httpx.Response(200, json={"agent_session_id": SID, "status": "stopped", "create_ts": 1, "stop_ts": 2, "failure": None})

    client = make_client(handler, async_)
    session = await AsyncAgentSession.get(client, SID) if async_ else AgentSession.get(client, SID)
    history = await _call(session.history(), async_)
    assert history["status"] == "stopped"
    assert requests[-1] == ("GET", HISTORY_PATH)


# ---------------------------------------------------------------------------
# Contract and generated types
# ---------------------------------------------------------------------------


def _annotations(cls: Any) -> Dict[str, str]:
    # Depending on the Python/typing_extensions version these are str or ForwardRef.
    return {k: getattr(v, "__forward_arg__", v) for k, v in cls.__annotations__.items()}


def test_history_contract_and_generated_types() -> None:
    spec = json.loads((ROOT / "openapi.json").read_text())
    op = spec["paths"]["/conversational-ai/v1/projects/{appid}/sessions/{agent_session_id}/history"]["get"]
    assert op["operationId"] == "get-session-history"
    assert "requestBody" not in op
    assert op["responses"]["200"]["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/SessionHistory"}
    assert set(op["responses"]["200"]["headers"]) == {"Agora-Request-Id", "Cache-Control"}
    assert {"403", "404", "409"} <= set(op["responses"])
    schemas = spec["components"]["schemas"]
    history, message = schemas["SessionHistory"], schemas["HistoryMessage"]
    # Responses must stay open to additive fields.
    assert history.get("additionalProperties", True) is not False
    assert message.get("additionalProperties", True) is not False
    assert history["required"] == ["agent_session_id", "status", "items"]
    assert history["properties"]["status"]["$ref"] == "#/components/schemas/SessionStatus"
    assert {"stopped", "failed", "running"} <= set(schemas["SessionStatus"]["enum"])
    assert message["required"] == ["role", "content"]
    assert "HistoryDisabled" in schemas["ErrorReason"]["enum"]

    # types.py uses postponed annotations, so inspect the generated annotation strings.
    history_ann = _annotations(T.SessionHistory)
    assert history_ann == {
        "agent_session_id": "Required[str]",
        "status": "Required[SessionStatus]",  # full lifecycle enum, not Literal["running"]
        "start_ts": "int",  # optional
        "items": "Required[List[HistoryMessage]]",
    }
    message_ann = _annotations(T.HistoryMessage)
    # Python 3.8 stringifies Literal['user', 'assistant'] as Literal[('user', 'assistant')].
    assert message_ann.pop("role") in {
        "Required[Literal['user', 'assistant']]",
        "Required[Literal[('user', 'assistant')]]",
    }
    assert message_ann == {
        "content": "Required[str]",
        "turn_id": "int",
        "speech_started_ms": "int",
        "speech_ended_ms": "int",
        "audio_processing_delay_ms": "int",
    }
    assert "SessionHistory" in T.__all__ and "HistoryMessage" in T.__all__
