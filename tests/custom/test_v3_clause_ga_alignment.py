"""Comprehensive offline contract tests for Clause GA (#25 v5 + #27 v2) alignment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest
from test_v3_preview import configured, make_client

from agora_agent import (
    Agent,
    AresSTT,
    AsyncSavedAgent,
    CustomLLM,
    GenericTTS,
    MiniMaxTTS,
    OpenAI,
    OpenAIRealtime,
    SarvamTTS,
    SavedAgent,
    UnsupportedFieldError,
    V3ApiError,
    V3ValidationError,
    secret_ref,
)
from agora_agent.agentkit.v3 import build_body, replacement_patch
from agora_agent.agentkit.vendors.mllm import AzureOpenAIRealtime, GeminiLive, OpenAIGPTLive, VertexAI, XaiGrok
from agora_agent.v3 import RawResponse
from agora_agent.v3 import types as T
from agora_agent.v3.contract import validate_write


def _saved_handle(client: Any, async_: bool) -> Any:
    cls = AsyncSavedAgent if async_ else SavedAgent
    return cls(client, RawResponse({"agent_id": "saved-agent-1", "agent_name": "Support"}, httpx.Headers(), 200, httpx.Response(200)))


# ---------------------------------------------------------------------------
# 1. Session actions (:speak, :inject, :interrupt) & receipts / conflicts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_session_actions_lowlevel_and_agentkit_receipts(async_: bool) -> None:
    calls: List[httpx.Request] = []
    receipt = {"agent_session_id": "s1234567890123456789012345678901", "channel": "room", "start_ts": 1700000000}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path
        if path.endswith("/sessions/ephemeral"):
            return httpx.Response(
                201,
                json={
                    "agent_session_id": receipt["agent_session_id"],
                    "agent_id": None,
                    "agent_name": "",
                    "status": "running",
                    "create_ts": 1700000000,
                    "start_ts": 1700000001,
                    "stop_ts": None,
                    "labels": {"env": "ga"},
                    "failure": None,
                },
            )
        if path.endswith((":speak", ":inject", ":interrupt")):
            return httpx.Response(200, json=receipt)
        if path.endswith(":stop"):
            return httpx.Response(
                200,
                json={
                    "agent_session_id": receipt["agent_session_id"],
                    "agent_id": None,
                    "status": "stopping",
                    "create_ts": 1700000000,
                    "start_ts": None,
                    "stop_ts": None,
                    "failure": None,
                },
            )
        return httpx.Response(
            200,
            json={
                "agent_session_id": receipt["agent_session_id"],
                "agent_id": None,
                "status": "stopped",
                "create_ts": 1700000000,
                "start_ts": 1700000001,
                "stop_ts": 1700000010,
                "failure": None,
            },
        )

    client = make_client(handler, async_)
    agent = configured(client)
    session = (agent.create_async_session if async_ else agent.create_session)(
        channel="room", agent_uid="1", remote_uids=["2"], labels={"env": "ga"}
    )

    if async_:
        sid = await session.start()
        assert sid == receipt["agent_session_id"]
        assert await session.speak("Welcome!", if_busy="queue", interruption="off") == receipt
        assert await session.say("Second line", priority="IGNORE", interruptable=True) == receipt
        assert (
            await session.inject(
                [{"role": "user", "content": "Check my order"}],
                if_busy={"listening": "merge", "thinking": "interrupt", "speaking": "drop"},
                interruption="off",
            )
            == receipt
        )
        assert await session.interrupt() == receipt
        await session.stop()
        assert session.status == "stopping"
        info = await session.get_info()
    else:
        sid = session.start()
        assert sid == receipt["agent_session_id"]
        assert session.speak("Welcome!", if_busy="queue", interruption="off") == receipt
        assert session.say("Second line", priority="IGNORE", interruptable=True) == receipt
        assert (
            session.inject(
                [{"role": "user", "content": "Check my order"}],
                if_busy={"listening": "merge", "thinking": "interrupt", "speaking": "drop"},
                interruption="off",
            )
            == receipt
        )
        assert session.interrupt() == receipt
        session.stop()
        assert session.status == "stopping"
        info = session.get_info()

    assert info["status"] == "stopped"
    assert session.status == "stopped"
    assert json.loads(calls[1].content) == {"text": "Welcome!", "if_busy": "queue", "interruption": "off"}
    assert json.loads(calls[2].content) == {"text": "Second line", "if_busy": "drop", "interruption": "inherit"}
    assert json.loads(calls[3].content) == {
        "messages": [{"role": "user", "content": "Check my order"}],
        "if_busy": {"listening": "merge", "thinking": "interrupt", "speaking": "drop"},
        "interruption": "off",
    }
    assert calls[4].url.path.endswith(":interrupt") and calls[4].content == b""


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_session_actions_validation_and_utf8_byte_cap(async_: bool) -> None:
    client = make_client(lambda _: pytest.fail("must not send"), async_)
    sid = "s1"

    # 129 4-byte emoji = 516 UTF-8 bytes (> 512 bytes even though len(text) == 129).
    over_utf8 = "\U0001f600" * 129
    exact_utf8 = "\U0001f600" * 128  # 512 UTF-8 bytes exact

    validate_write("POST", f"/conversational-ai/v1/projects/p/sessions/{sid}:speak", {"text": exact_utf8})
    with pytest.raises(V3ValidationError, match="512 UTF-8 bytes"):
        result = client.sessions.speak(agent_session_id=sid, text=over_utf8)
        if async_:
            await result

    for bad_speak in (
        {"text": ""},
        {"text": "   "},
        {"text": "ok", "if_busy": "merge"},
        {"text": "ok", "interruption": "on"},
    ):
        with pytest.raises(V3ValidationError):
            result = client.sessions.speak(agent_session_id=sid, **bad_speak)  # type: ignore[arg-type]
            if async_:
                await result

    bad_inject_cases: tuple[Dict[str, Any], ...] = (
        {"messages": []},
        {"messages": [{"role": "assistant", "content": "nope"}]},
        {"messages": [{"role": "user", "content": "   "}]},
        {"messages": [{"role": "user", "content": "one"}, {"role": "user", "content": "two"}]},
        {"messages": [{"role": "user", "content": "ok"}], "if_busy": "merge"},
        {"messages": [{"role": "user", "content": "ok"}], "if_busy": {"speaking": "merge"}},
    )
    for bad_inject in bad_inject_cases:
        with pytest.raises(V3ValidationError):
            result = client.sessions.inject(agent_session_id=sid, **bad_inject)
            if async_:
                await result

    with pytest.raises(V3ValidationError, match="request body"):
        result = client.sessions.interrupt(
            agent_session_id=sid, request_options={"additional_body_parameters": {"extra": True}}
        )
        if async_:
            await result


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("action", ["speak", "inject", "interrupt", "start", "secrets"])
@pytest.mark.asyncio
async def test_conflict_errors_preserve_status_request_id_detail_and_reason(async_: bool, action: str) -> None:
    reason = "IdempotencyKeyConflict" if action in {"start", "secrets"} else "TaskNotRunning"
    payload = {"reason": reason, "detail": f"Conflict on {action}"}
    client = make_client(
        lambda _: httpx.Response(409, json=payload, headers={"Agora-Request-Id": f"req-{action}"}),
        async_,
    )
    with pytest.raises(V3ApiError) as caught:
        if action == "speak":
            res = client.sessions.speak(agent_session_id="s1", text="hi")
        elif action == "inject":
            res = client.sessions.inject(agent_session_id="s1", messages=[{"role": "user", "content": "hi"}])
        elif action == "interrupt":
            res = client.sessions.interrupt(agent_session_id="s1")
        elif action == "start":
            res = client.sessions.start(
                agent_id="a",
                transport={"type": "rtc", "channel": "room", "subscribe_uids": ["2"]},
                idempotency_key="dup-key",
            )
        else:
            res = client.secrets.create(name="prod", secrets={"k": "v"}, idempotency_key="dup-secret-key")
        if async_:
            await res

    err = caught.value
    assert err.status_code == 409
    assert err.reason == reason
    assert err.detail == f"Conflict on {action}"
    assert err.request_id == f"req-{action}"


# ---------------------------------------------------------------------------
# 2. Session lifecycle: 201, comma-separated status, NO order param, 72h & UID
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_sessions_list_comma_status_and_no_order_param(async_: bool) -> None:
    seen_params: List[Dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(dict(request.url.params))
        return httpx.Response(
            200,
            json={
                "data": {
                    "count": 1,
                    "list": [
                        {
                            "agent_session_id": "a" * 32,
                            "status": "running",
                            "create_ts": 100,
                            "start_ts": None,
                        }
                    ],
                },
                "has_more": False,
                "next_cursor": None,
            },
        )

    client = make_client(handler, async_)
    with pytest.raises(TypeError):
        client.sessions.list(order="create_ts.desc")  # type: ignore[call-arg]

    for status_arg in ("running,stopping", ["running", "stopping"]):
        res = client.sessions.list(status=status_arg, channel="room", limit=200)  # type: ignore[arg-type]
        page = await res if async_ else res
        assert page["data"]["list"][0]["status"] == "running"
        assert page["data"]["list"][0]["start_ts"] is None

    assert seen_params == [
        {"channel": "room", "status": "running,stopping", "limit": "200"},
        {"channel": "room", "status": "running,stopping", "limit": "200"},
    ]


def test_session_72h_lifecycle_and_rtc_channel_uid_bounds() -> None:
    valid_rtc = {
        "agent_id": "a",
        "transport": {"type": "rtc", "channel": "c" * 64, "uid": 2147483647, "subscribe_uids": [1]},
        "lifecycle": {"idle_timeout_ms": 259200000, "max_duration_ms": 259200000},
    }
    validate_write("POST", "/conversational-ai/v1/projects/p/sessions", valid_rtc)

    client = make_client(lambda _: pytest.fail("must not send"))
    for bad_transport in (
        {"type": "rtc", "channel": "c" * 65, "subscribe_uids": ["2"]},
        {"type": "rtc", "channel": "\U0001f600" * 17, "subscribe_uids": ["2"]},  # 68 UTF-8 bytes
        {"type": "rtc", "channel": "room", "uid": 2147483648, "subscribe_uids": [1]},
        {"type": "rtc", "channel": "room", "subscribe_uids": [2147483648]},
    ):
        with pytest.raises(V3ValidationError):
            client.sessions.start(agent_id="a", transport=bad_transport)  # type: ignore[arg-type]

    with pytest.raises(V3ValidationError):
        client.sessions.start(
            agent_id="a",
            transport={"type": "rtc", "channel": "room", "subscribe_uids": ["2"]},
            lifecycle={"max_duration_ms": 259200001},
        )


def test_session_unified_response_typed_fields_and_failure() -> None:
    assert {"agent_session_id", "agent_id", "agent_name", "status", "create_ts", "start_ts", "stop_ts", "labels", "failure"} <= set(
        T.Session.__annotations__
    )
    assert {"code", "provider", "message", "ts"} <= set(T.Failure.__annotations__)
    assert {"agent_session_id", "channel", "start_ts"} <= set(T.SessionActionReceipt.__annotations__)


# ---------------------------------------------------------------------------
# 3. Active Pipeline & Realtime Turn Detection (#25 v5 + #27 v2 / PR #448/#449/#454)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_realtime_pipeline_turn_detection_silence_headers_max_history_http_options(async_: bool) -> None:
    captured: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(
            201,
            json={"agent_id": "rt-1", "agent_name": "Realtime", "create_ts": 1, "update_ts": 1},
            headers={"ETag": '"1"'},
        )

    client = make_client(handler, async_)
    key = secret_ref("prod", "openai")

    # 1. turn_detection on MLLM vendor is hoisted onto RealtimePipeline (not nested under mllm).
    agent_server_vad = (
        Agent(client=client)
        .with_mllm(
            OpenAIRealtime(
                api_key=key,
                model="gpt-realtime",
                headers={"X-Session-Tag": "alpha"},
                max_history=64,
                turn_detection={
                    "type": "server_vad",
                    "threshold": 0.5,
                    "start_of_speech_sensitivity": "high",
                    "end_of_speech_sensitivity": "low",
                },
            )
        )
        .with_silence({"timeout_ms": 10000, "action": "speak", "content": "Still there?"})
    )
    if async_:
        await agent_server_vad.save_async(name="RealtimeServerVad")
    else:
        agent_server_vad.save(name="RealtimeServerVad")

    pipe1 = captured[-1]["pipeline"]
    assert pipe1["mode"] == "realtime"
    assert "turn_detection" not in pipe1["mllm"]
    assert pipe1["mllm"]["headers"] == {"X-Session-Tag": "alpha"}
    assert pipe1["mllm"]["max_history"] == 64
    assert pipe1["turn_detection"] == {
        "type": "server_vad",
        "threshold": 0.5,
        "start_of_speech_sensitivity": "high",
        "end_of_speech_sensitivity": "low",
    }
    assert pipe1["silence_config"] == {
        "enabled": True,
        "timeout_ms": 10000,
        "action": "speak",
        "content": "Still there?",
    }

    # 2. turn_detection via with_turn_detection() + AgoraVad speaking_interrupt_duration_ms + Gemini http_options.
    agent_agora_vad = (
        Agent(client=client)
        .with_mllm(
            GeminiLive(
                api_key=secret_ref("prod", "gemini"),
                model="gemini-3.1-flash-live-preview",
                max_history=32,
                http_options={"api_version": "v1beta"},
            )
        )
        .with_turn_detection(
            {
                "type": "agora_vad",
                "threshold": 0.5,
                "interrupt_duration_ms": 160,
                "speaking_interrupt_duration_ms": 220,
                "prefix_padding_ms": 300,
                "silence_duration_ms": 600,
            }
        )
    )
    if async_:
        await agent_agora_vad.save_async(name="RealtimeAgoraVad")
    else:
        agent_agora_vad.save(name="RealtimeAgoraVad")

    pipe2 = captured[-1]["pipeline"]
    assert pipe2["mode"] == "realtime"
    assert pipe2["mllm"]["params"]["http_options"] == {"api_version": "v1beta"}
    assert pipe2["mllm"]["max_history"] == 32
    assert pipe2["turn_detection"]["type"] == "agora_vad"
    assert pipe2["turn_detection"]["speaking_interrupt_duration_ms"] == 220

    # 3. Other MLLM vendors support headers/max_history cleanly.
    for vendor in (
        AzureOpenAIRealtime(api_key=key, url="wss://azure.example/realtime", headers={"X-Tenant": "t1"}, max_history=20),
        XaiGrok(api_key=key, headers={"X-Tenant": "t2"}, max_history=16),
        OpenAIGPTLive(api_key=key, headers={"X-Tenant": "t3"}, max_history=12),
        VertexAI(api_key=key, model="live", project_id="proj", location="us-central1", max_history=10),
    ):
        body = build_body(Agent(client=client).with_mllm(vendor), "VendorCheck")
        validate_write("POST", "/conversational-ai/v1/projects/p/agents", body)
        assert body["pipeline"]["mllm"]["max_history"] == vendor.max_history


def test_realtime_validation_rejects_nested_mllm_turn_detection_and_bad_vad_values() -> None:
    client = make_client(lambda _: pytest.fail("must not send"))
    key = secret_ref("prod", "openai")

    # Cascaded turn_detection cannot be mixed onto a realtime agent.
    with pytest.raises(UnsupportedFieldError):
        build_body(
            Agent(client=client)
            .with_mllm(OpenAIRealtime(api_key=key))
            .with_turn_detection({"start_of_speech": {"type": "semantic"}})
        )

    # Nested mllm.turn_detection is rejected by schema (additionalProperties: false).
    with pytest.raises(V3ValidationError):
        validate_write(
            "POST",
            "/conversational-ai/v1/projects/p/agents",
            {
                "agent_name": "BadNested",
                "pipeline": {
                    "mode": "realtime",
                    "mllm": {
                        "vendor": "openai",
                        "credential": {"mode": "byok", "fields": {"api_key": key}},
                        "turn_detection": {"type": "server_vad"},
                    },
                },
            },
        )

    # Invalid server_vad sensitivity and invalid agora_vad threshold (must be strictly (0, 1)).
    for bad_td in (
        {"type": "server_vad", "start_of_speech_sensitivity": "medium"},
        {"type": "server_vad", "end_of_speech_sensitivity": "END_SENSITIVITY_LOW"},
        {"type": "agora_vad", "threshold": 0},
        {"type": "agora_vad", "threshold": 1},
    ):
        with pytest.raises(V3ValidationError):
            validate_write(
                "POST",
                "/conversational-ai/v1/projects/p/agents",
                {
                    "agent_name": "BadVad",
                    "pipeline": {
                        "mode": "realtime",
                        "mllm": {"vendor": "openai", "credential": {"mode": "byok", "fields": {"api_key": key}}},
                        "turn_detection": bad_td,
                    },
                },
            )


def test_optional_non_nullable_pipeline_never_sends_null_or_empty() -> None:
    client = make_client(lambda _: pytest.fail("must not send"))

    # Empty builder omits pipeline cleanly.
    body = build_body(Agent(client=client, instructions="Managed default"), "DefaultAgent")
    assert "pipeline" not in body
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", body)

    # Explicit null or {} pipeline is rejected on POST /agents, PATCH /agents/{id}, POST /sessions/ephemeral.
    bad_pipelines: tuple[Any, ...] = (None, {})
    for bad_pipeline in bad_pipelines:
        with pytest.raises(V3ValidationError):
            validate_write(
                "POST",
                "/conversational-ai/v1/projects/p/agents",
                {"agent_name": "Bad", "pipeline": bad_pipeline},
            )
        with pytest.raises(V3ValidationError):
            validate_write(
                "PATCH",
                "/conversational-ai/v1/projects/p/agents/a1",
                {"pipeline": bad_pipeline},
            )
        with pytest.raises(V3ValidationError):
            validate_write(
                "POST",
                "/conversational-ai/v1/projects/p/sessions/ephemeral",
                {
                    "agent": {"pipeline": bad_pipeline},
                    "transport": {"type": "rtc", "channel": "room", "subscribe_uids": ["2"]},
                },
            )

    # replacement_patch omits pipeline (never sends pipeline: null) when desired has no pipeline.
    previous = {
        "agent_name": "Old",
        "instructions": "old",
        "pipeline": {"mode": "cascaded", "llm": {"vendor": "openai", "credential": {"mode": "managed"}}},
    }
    patch = replacement_patch(previous, {"agent_name": "New", "instructions": "new"})
    assert "pipeline" not in patch
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a1", patch)

    # Switching realtime turn_detection.type replaces variant cleanly without nulling old variant keys.
    rt_prev = {
        "pipeline": {
            "mode": "realtime",
            "mllm": {"vendor": "openai", "credential": {"mode": "byok"}},
            "turn_detection": {"type": "server_vad", "threshold": 0.5, "start_of_speech_sensitivity": "high"},
        }
    }
    rt_desired = {
        "pipeline": {
            "mode": "realtime",
            "mllm": {"vendor": "openai", "credential": {"mode": "byok", "fields": {"api_key": secret_ref("prod", "k")}}},
            "turn_detection": {"type": "agora_vad", "threshold": 0.6, "speaking_interrupt_duration_ms": 200},
        }
    }
    rt_patch = replacement_patch(rt_prev, rt_desired)
    assert rt_patch["pipeline"]["turn_detection"] == {
        "type": "agora_vad",
        "threshold": 0.6,
        "speaking_interrupt_duration_ms": 200,
    }
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a1", rt_patch)


def test_session_mllm_params_live_update_vs_launch_only() -> None:
    valid_patch = {
        "agent": {
            "overrides": {
                "pipeline": {
                    "mllm": {
                        "messages": [{"role": "user", "content": "Switch tone"}],
                        "params": {
                            "voice": "coral",
                            "temperature": 0.7,
                            "speed": 1.1,
                            "max_output_tokens": "inf",
                        },
                    }
                }
            }
        }
    }
    validate_write("PATCH", "/conversational-ai/v1/projects/p/sessions/s1", valid_patch)

    for launch_only in (
        {"model": "gpt-realtime"},
        {"project_id": "p"},
        {"location": "us-central1"},
        {"translate_to": "es"},
        {"echo_target_language": True},
        {"http_options": {"api_version": "v1beta"}},
    ):
        with pytest.raises(V3ValidationError):
            validate_write(
                "PATCH",
                "/conversational-ai/v1/projects/p/sessions/s1",
                {"agent": {"overrides": {"pipeline": {"mllm": {"params": launch_only}}}}},
            )


def test_ga_cascaded_providers_custom_llm_generic_http_tts_ares_sarvam_minimax() -> None:
    client = make_client(lambda _: pytest.fail("must not send"))
    key = secret_ref("prod", "key")

    agent_custom = (
        Agent(client=client)
        .with_stt(AresSTT(keywords=["Agora", "ConvoAI"]))
        .with_llm(CustomLLM(api_key=key, model="my-model", base_url="https://llm.example/v1/chat/completions"))
        .with_tts(
            GenericTTS(
                url="https://tts.example/v1/speech",
                api_key=key,
                headers={"X-Voice-Tenant": "acme"},
                model="custom-tts-1",
                voice="warm",
            )
        )
    )
    body = build_body(agent_custom, "CustomProviders")
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", body)
    assert body["pipeline"]["asr"]["vendor"] == "ares"
    assert body["pipeline"]["asr"]["params"]["keywords"] == ["Agora", "ConvoAI"]
    assert body["pipeline"]["llm"]["vendor"] == "custom"
    assert body["pipeline"]["llm"]["url"] == "https://llm.example/v1/chat/completions"
    assert body["pipeline"]["tts"]["vendor"] == "generic_http"
    assert body["pipeline"]["tts"]["url"] == "https://tts.example/v1/speech"
    assert body["pipeline"]["tts"]["headers"] == {"X-Voice-Tenant": "acme"}

    # Sarvam bulbul:v3 default & MiniMax voice_setting.speed
    sarvam_body = build_body(
        Agent(client=client)
        .with_llm(OpenAI(model="gpt-4.1-mini"))
        .with_tts(SarvamTTS(key=key, speaker="shubh", target_language_code="en-IN")),
        "SarvamAgent",
    )
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", sarvam_body)
    assert sarvam_body["pipeline"]["tts"]["params"]["model"] == "bulbul:v3"

    minimax_body = build_body(
        Agent(client=client)
        .with_llm(OpenAI(model="gpt-4.1-mini"))
        .with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1", speed=1.2)),
        "MiniMaxAgent",
    )
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", minimax_body)
    assert minimax_body["pipeline"]["tts"]["params"]["voice_setting"]["speed"] == 1.2

    # Retired humeai TTS is rejected.
    with pytest.raises(V3ValidationError):
        validate_write(
            "POST",
            "/conversational-ai/v1/projects/p/agents",
            {
                "agent_name": "RetiredHume",
                "pipeline": {
                    "mode": "cascaded",
                    "tts": {"vendor": "humeai", "credential": {"mode": "managed"}},
                },
            },
        )


# ---------------------------------------------------------------------------
# 4. Secrets, Numbers & Campaigns GA Alignment
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_secrets_create_optional_idempotency_key_and_validation(async_: bool) -> None:
    seen_headers: List[Dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        return httpx.Response(201, json={"name": "prod", "keys": ["openai"], "create_ts": 1, "update_ts": 1})

    client = make_client(handler, async_)
    res = client.secrets.create(name="prod", secrets={"openai": "sk-1"}, idempotency_key="secret-idem-1")
    data = await res if async_ else res
    assert data["name"] == "prod"
    assert seen_headers[0]["idempotency-key"] == "secret-idem-1"

    # Empty secret values and >64-char secret keys are rejected before HTTP.
    with pytest.raises(V3ValidationError):
        r = client.secrets.create(name="prod", secrets={"openai": ""})
        if async_:
            await r
    with pytest.raises(V3ValidationError):
        r = client.secrets.create(name="prod", secrets={"k" * 65: "val"})
        if async_:
            await r


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_numbers_inbound_agent_id_max_call_duration_ms_and_transfer(async_: bool) -> None:
    patches: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "PATCH":
            patches.append(json.loads(request.content))
        return httpx.Response(200, json={"number_id": "n1", "number": "+12025550123"}, headers={"ETag": '"1"'})

    client = make_client(handler, async_, basic=True)
    saved = _saved_handle(client, async_)

    transfer_policy = {
        "max_silence_duration_ms": 30000,
        "transfer_enabled": True,
        "transfer": [
            {
                "to": "sip:agent@pbx.example.com",
                "condition": "Caller requests a live specialist",
                "mode": "refer",
                "max_ring_duration_ms": 30000,
                "headers": {"X-Queue": "tier2"},
            }
        ],
    }
    res = saved.assign_number("n1", max_call_duration_ms=1800000, call_policy=transfer_policy)
    if async_:
        await res

    assert patches[-1] == {
        "inbound": {
            "agent_id": "saved-agent-1",
            "call_policy": {**transfer_policy, "max_call_duration_ms": 1800000},
        }
    }

    # Conflicting ms + seconds arguments rejected before HTTP.
    with pytest.raises(V3ValidationError, match="not both"):
        r = saved.assign_number("n1", max_call_duration_ms=60000, max_call_duration_seconds=60)
        if async_:
            await r


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_campaigns_non_e164_contacts_schedule_windows_timezone_and_transfer(async_: bool) -> None:
    captured: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(201, json={"campaign_id": "c1", "status": "scheduled"})

    client = make_client(handler, async_, basic=True)
    res = client.campaigns.create(
        name="Scheduled Outreach",
        agent_id="saved-agent-1",
        transport={
            "type": "telephony",
            "from": "7b1e4c2d-5a6f-4e8b-9c0d-1f2a3b4c5d6e",
            "call_policy": {
                "max_ring_duration_ms": 30000,
                "max_call_duration_ms": 3600000,
                "max_silence_duration_ms": 15000,
                "transfer_enabled": True,
                "transfer": [{"to": "+14155550199", "condition": "Caller asks for billing", "mode": "invite"}],
            },
        },
        contacts=[
            {"phone": "+12025550123", "values": {"customer": "Ada"}},
            {"phone": "10086"},
            {"phone": "ext-1234"},
            {"phone": "sip_user.01"},
        ],
        schedule={
            "mode": "scheduled",
            "timezone": "America/New_York",
            "start": "2026-12-20T09:00",
            "end": "2026-12-25T17:00",
            "days": [
                {"weekday": "mon", "ranges": [{"start": "09:00", "end": "17:00"}]},
                {"weekday": "fri", "ranges": [{"start": "09:00", "end": "24:00"}]},
            ],
        },
        lifecycle={"idle_timeout_ms": 30000, "max_duration_ms": 259200000},
    )
    if async_:
        await res

    body = captured[0]
    assert [c["phone"] for c in body["contacts"]] == ["+12025550123", "10086", "ext-1234", "sip_user.01"]
    assert body["schedule"]["timezone"] == "America/New_York"
    assert body["schedule"]["days"][1]["ranges"][0]["end"] == "24:00"
    assert body["transport"]["call_policy"]["max_call_duration_ms"] == 3600000
    assert body["transport"]["call_policy"]["transfer_enabled"] is True


def test_openapi_yaml_matches_platform_and_36_operations() -> None:
    root = Path(__file__).resolve().parents[2]
    spec = json.loads((root / "openapi.json").read_text())
    packaged = json.loads((root / "src/agora_agent/v3/openapi.json").read_text())
    assert spec == packaged
    op_count = sum(
        1
        for methods in spec["paths"].values()
        for verb in methods
        if verb in {"get", "post", "put", "patch", "delete"}
    )
    assert op_count == 36
    # Verify GET /sessions has no order parameter.
    sessions_get_params = {
        p["name"]
        for p in spec["paths"]["/conversational-ai/v1/projects/{appid}/sessions"]["get"].get("parameters", [])
        if "name" in p
    }
    assert "order" not in sessions_get_params
    assert "status" in sessions_get_params
