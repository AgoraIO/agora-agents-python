"""Regressions for SDK mutation survivors and saved-agent PATCH wire bugs.

Covers PY-05 (non-string RTC token), PY-19 (nested server_vad_config),
PY-22 (GCM2 encryption serialization), managed credentials on
PATCH /agents/{id} (Clause GA rejects "fields": null), variable `extract`
clearing and the MiniMax default speech speed.
"""

from __future__ import annotations

import base64
import json
from typing import Any, Dict, List

import httpx
import pytest
from test_v3_preview import make_client

from agora_agent import Agent, AresSTT, MiniMaxTTS, OpenAI, V3ValidationError, secret_ref
from agora_agent.agentkit.v3 import build_body, replacement_patch
from agora_agent.agentkit.vendors.mllm import GeminiLive
from agora_agent.v3.contract import validate_write

SALT = base64.b64encode(b"s" * 32).decode()
TRANSPORT = {"type": "rtc", "channel": "room", "uid": "1", "subscribe_uids": ["2"]}
SESSION = {
    "agent_session_id": "s1",
    "agent_id": "a1",
    "status": "starting",
    "create_ts": 1,
    "start_ts": None,
    "stop_ts": None,
    "failure": None,
}


async def _start(client: Any, async_: bool, **kwargs: Any) -> Any:
    if async_:
        return await client.sessions.start(**kwargs)
    return client.sessions.start(**kwargs)


# ---------------------------------------------------------------------------
# PY-05: non-string RTC token is rejected locally
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("token", [12345, {}, ["t"], 1.5])
@pytest.mark.asyncio
async def test_session_start_rejects_non_string_rtc_token(async_: bool, token: Any) -> None:
    calls: List[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(201, json=SESSION)

    client = make_client(handler, async_)
    with pytest.raises(V3ValidationError):
        await _start(client, async_, agent_id="a1", transport={**TRANSPORT, "token": token})
    assert calls == []


@pytest.mark.parametrize("token", [12345, {}, ["t"], 1.5, None])
def test_validate_session_rejects_non_string_rtc_token(token: Any) -> None:
    from agora_agent.v3.session_contract import validate_session

    validate_session({"agent_id": "a1", "transport": {**TRANSPORT, "token": "rtc-token"}})
    with pytest.raises(V3ValidationError, match="RTC token must be a string"):
        validate_session({"agent_id": "a1", "transport": {**TRANSPORT, "token": token}})


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_agentkit_session_rejects_non_string_rtc_token_without_request(async_: bool) -> None:
    calls: List[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(201, json=SESSION)

    agent = _managed_agent(make_client(handler, async_))
    with pytest.raises(V3ValidationError, match="RTC token must be a string"):
        bad_token: Any = 12345
        if async_:
            await agent.create_async_session(channel="room", agent_uid="1", remote_uids=["2"], token=bad_token).start()
        else:
            agent.create_session(channel="room", agent_uid="1", remote_uids=["2"], token=bad_token).start()
    assert calls == []


# ---------------------------------------------------------------------------
# PY-22: GCM2 RTC encryption is accepted and serialized with its salt
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("mode", ["aes_128_gcm2", "aes_256_gcm2"])
@pytest.mark.asyncio
async def test_session_start_serializes_gcm2_encryption(async_: bool, mode: str) -> None:
    bodies: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(201, json=SESSION)

    client = make_client(handler, async_)
    encryption = {"mode": mode, "key": "encryption-key", "salt": SALT}
    await _start(client, async_, agent_id="a1", transport={**TRANSPORT, "encryption": encryption})
    assert len(bodies) == 1
    assert bodies[0]["transport"]["encryption"] == encryption


@pytest.mark.parametrize("mode", ["aes_128_gcm2", "aes_256_gcm2"])
def test_session_start_gcm2_without_salt_is_rejected_locally(mode: str) -> None:
    client = make_client(lambda _: pytest.fail("must not send"))
    with pytest.raises(V3ValidationError, match="salt"):
        client.sessions.start(agent_id="a1", transport={**TRANSPORT, "encryption": {"mode": mode, "key": "k"}})


# ---------------------------------------------------------------------------
# PY-19: nested {mode, server_vad_config} turn detection keeps sensitivities
# ---------------------------------------------------------------------------


def test_gemini_server_vad_nested_config_sensitivity() -> None:
    client = make_client(lambda _: pytest.fail("pure mapping"))
    agent = Agent(client=client).with_mllm(
        GeminiLive(api_key=secret_ref("prod", "gemini"), model="gemini-3.1-flash-live-preview")
    ).with_turn_detection(
        {  # type: ignore[arg-type]  # nested {mode, <mode>_config} form accepted at runtime
            "mode": "server_vad",
            "server_vad_config": {"start_of_speech_sensitivity": "high", "end_of_speech_sensitivity": "low"},
        }
    )
    body = build_body(agent, "Realtime")
    assert body["pipeline"]["turn_detection"] == {
        "type": "server_vad",
        "start_of_speech_sensitivity": "high",
        "end_of_speech_sensitivity": "low",
    }
    assert "turn_detection" not in body["pipeline"]["mllm"]
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", body)


# ---------------------------------------------------------------------------
# Managed credentials on SavedAgent.update: {"mode": "managed"}, never fields
# ---------------------------------------------------------------------------

BYOK_SNAPSHOT = {
    "agent_id": "a1",
    "agent_name": "Support",
    "create_ts": 1,
    "update_ts": 2,
    "instructions": "Old",
    "pipeline": {
        "mode": "cascaded",
        "asr": {"vendor": "deepgram", "credential": {"mode": "byok", "api_key_source": "secret"}},
        "llm": {"vendor": "openai", "style": "openai", "model": "gpt-4o", "credential": {"mode": "byok"}},
        "tts": {"vendor": "elevenlabs", "credential": {"mode": "byok"}},
    },
}


def _managed_agent(client: Any) -> Agent:
    return (
        Agent(client=client)
        .with_instructions("New")
        .with_stt(AresSTT())
        .with_llm(OpenAI(model="gpt-4o-mini"))
        .with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1"))
    )


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_saved_agent_update_sends_managed_credentials_without_fields(async_: bool) -> None:
    calls: List[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=BYOK_SNAPSHOT, headers={"ETag": '"v1"'})

    client = make_client(handler, async_)
    agent = _managed_agent(client)
    if async_:
        async_saved = await agent.save_async(name="Support", agent_id="a1")
        calls.clear()
        await async_saved.update(agent.with_instructions("Newer"))
    else:
        saved = agent.save(name="Support", agent_id="a1")
        calls.clear()
        saved.update(agent.with_instructions("Newer"))

    patch = json.loads(calls[-1].content)
    assert calls[-1].method == "PATCH"
    for stage in ("asr", "llm", "tts"):
        assert patch["pipeline"][stage]["credential"] == {"mode": "managed"}, stage
    assert "null" not in json.dumps({k: patch["pipeline"][k]["credential"] for k in ("asr", "llm", "tts")})
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a1", patch)


@pytest.mark.parametrize("stage", ["asr", "llm", "tts", "mllm", "avatar"])
def test_replacement_patch_managed_credential_omits_fields(stage: str) -> None:
    previous = {"vendor": "old", "credential": {"mode": "byok", "has_api_key": True}}
    for desired_credential in ({"mode": "managed"}, {"mode": "managed", "fields": {"api_key": "x"}}):
        patch = replacement_patch(previous, {"vendor": "new", "credential": dict(desired_credential)}, stage)
        assert patch["credential"] == {"mode": "managed"}


def test_replacement_patch_byok_still_clears_stale_vendor_keys() -> None:
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "elevenlabs", "credential": {"mode": "byok"}}}}
    desired = {
        "pipeline": {
            "mode": "cascaded",
            "tts": {"vendor": "amazon", "credential": {"mode": "byok", "fields": {"aws_access_key_id": "$secrets.p.id", "aws_secret_access_key": "$secrets.p.key"}}},
        }
    }
    patch = replacement_patch(previous, desired)
    assert patch["pipeline"]["tts"]["credential"] == {
        "mode": "byok",
        "fields": {"key": None, "aws_access_key_id": "$secrets.p.id", "aws_secret_access_key": "$secrets.p.key"},
    }
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a", patch)


def test_replacement_patch_managed_to_byok_clears_default_key() -> None:
    previous = {"vendor": "openai", "credential": {"mode": "managed"}}
    patch = replacement_patch(previous, {"vendor": "openai", "credential": {"mode": "byok", "fields": {"api_key": "$secrets.p.k"}}}, "llm")
    assert patch["credential"] == {"mode": "byok", "fields": {"api_key": "$secrets.p.k"}}


# ---------------------------------------------------------------------------
# Variable `extract` is reset to its boolean default, never null
# ---------------------------------------------------------------------------


def test_replacement_patch_resets_omitted_variable_extract_to_false() -> None:
    previous = {
        "variables": {
            "caller_name": {"type": "string", "extract": True, "description": "Name", "options": ["a"]},
            "gone": {"type": "string"},
        }
    }
    desired = {"variables": {"caller_name": {"type": "string"}}}
    patch = replacement_patch(previous, desired)
    assert patch["variables"] == {
        "caller_name": {"type": "string", "extract": False, "description": None, "options": None},
        "gone": None,
    }


def test_replacement_patch_variable_named_like_a_stage_still_resets_extract() -> None:
    previous = {"variables": {"tts": {"type": "string", "extract": False}}}
    patch = replacement_patch(previous, {"variables": {"tts": {"type": "string"}}})
    assert patch["variables"]["tts"]["extract"] is False


def test_replacement_patch_keeps_explicit_extract() -> None:
    previous = {"variables": {"caller_name": {"type": "string", "extract": False}}}
    desired = {"variables": {"caller_name": {"type": "string", "extract": True, "description": "Name"}}}
    assert replacement_patch(previous, desired)["variables"]["caller_name"]["extract"] is True


# ---------------------------------------------------------------------------
# MiniMax TTS defaults voice_setting.speed to 1 (parity with Go and TS)
# ---------------------------------------------------------------------------


def test_minimax_tts_defaults_speed_to_one() -> None:
    client = make_client(lambda _: pytest.fail("pure mapping"))
    base = Agent(client=client).with_stt(AresSTT()).with_llm(OpenAI(model="gpt-4o-mini"))
    params = build_body(base.with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="v")))["pipeline"]["tts"]["params"]
    assert params["voice_setting"] == {"voice_id": "v", "speed": 1}
    explicit = build_body(base.with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="v", speed=1.2)))
    assert explicit["pipeline"]["tts"]["params"]["voice_setting"] == {"voice_id": "v", "speed": 1.2}
