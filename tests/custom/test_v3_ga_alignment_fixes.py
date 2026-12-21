"""Regression tests for Wave C3 high-priority SDK fixes and GA managed-mode alignment."""

from __future__ import annotations

import json

import httpx
import pytest

from agora_agent import (
    Agent,
    AgentPresets,
    Agora,
    Area,
    AsyncAgora,
    CartesiaTTS,
    DeepgramSTT,
    FishAudioTTS,
    MiniMaxTTS,
    OpenAI,
    OpenAIPresetModels,
    SavedAgent,
    V3ApiError,
    V3Options,
)
from agora_agent.agentkit.presets import infer_llm_preset
from agora_agent.agentkit.v3 import AsyncSavedAgent
from agora_agent.core import http_client as http_module


def _make_client(handler, async_: bool = False):
    if async_:
        return AsyncAgora(
            area=Area.US,
            app_id="0123456789abcdef0123456789abcdef",
            app_certificate="fedcba9876543210fedcba9876543210",
            httpx_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
            v3=V3Options(base_url="https://agents.api.agora.io"),
        )
    return Agora(
        area=Area.US,
        app_id="0123456789abcdef0123456789abcdef",
        app_certificate="fedcba9876543210fedcba9876543210",
        httpx_client=httpx.Client(transport=httpx.MockTransport(handler)),
        v3=V3Options(base_url="https://agents.api.agora.io"),
    )


async def _run(value, async_: bool):
    return await value if async_ else value


# --- SDK-4: retry budget starts at 0, not 2 ------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_get_max_retries_honours_exact_budget(monkeypatch, async_):
    sleeps = []
    if async_:
        async def fake_sleep(delay):
            sleeps.append(delay)
        monkeypatch.setattr(http_module.asyncio, "sleep", fake_sleep)
    else:
        monkeypatch.setattr(http_module.time, "sleep", sleeps.append)

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            429,
            json={"reason": "TooManyRequests", "detail": "slow down"},
            headers={"retry-after-ms": "20", "Agora-Request-Id": "req-429"},
        )

    client = _make_client(handler, async_)
    with pytest.raises(V3ApiError) as caught:
        await _run(client.agents.list(request_options={"max_retries": 2}), async_)

    assert caught.value.status_code == 429
    assert len(calls) == 3  # 1 initial send + 2 retries
    assert sleeps == [0.02, 0.02]


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_get_retry_after_ms_succeeds_on_second_attempt_with_max_retries_1(monkeypatch, async_):
    sleeps = []
    if async_:
        async def fake_sleep(delay):
            sleeps.append(delay)
        monkeypatch.setattr(http_module.asyncio, "sleep", fake_sleep)
    else:
        monkeypatch.setattr(http_module.time, "sleep", sleeps.append)

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after-ms": "1500", "Retry-After": "9"})
        return httpx.Response(200, json={"data": {"count": 0, "list": []}, "has_more": False, "next_cursor": None})

    client = _make_client(handler, async_)
    result = await _run(client.agents.list(request_options={"max_retries": 1}), async_)
    assert result["data"]["list"] == []
    assert len(calls) == 2
    assert sleeps == [1.5]


# --- SDK-5: 409 Conflict is never retried --------------------------------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("max_retries", [2, 4])
@pytest.mark.asyncio
async def test_409_conflict_is_never_retried(monkeypatch, async_, max_retries):
    sleeps = []
    if async_:
        async def fake_sleep(delay):
            sleeps.append(delay)
        monkeypatch.setattr(http_module.asyncio, "sleep", fake_sleep)
    else:
        monkeypatch.setattr(http_module.time, "sleep", sleeps.append)

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(409, json={"reason": "TaskConflict", "detail": "busy"})

    client = _make_client(handler, async_)
    with pytest.raises(V3ApiError) as caught:
        await _run(client.agents.list(request_options={"max_retries": max_retries}), async_)

    assert caught.value.status_code == 409
    assert len(calls) == 1
    assert sleeps == []


# --- SDK-12: SavedAgent.update omits read-only pipeline.tts.model --------------


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_saved_agent_update_ignores_readonly_tts_model(async_):
    requests_log = []
    stored_agent = {
        "agent_id": "3f6c2a9e-8d1b-4e7a-9c55-0b2f7d1e4a10",
        "agent_name": "Support agent",
        "instructions": "Old instructions",
        "create_ts": 1786543331,
        "update_ts": 1787733713,
        "pipeline": {
            "mode": "cascaded",
            "asr": {"credential": {"mode": "managed"}, "vendor": "deepgram", "model": "nova-3", "language": "en-US"},
            "llm": {"credential": {"mode": "managed"}, "vendor": "openai", "style": "openai", "model": "gpt-4.1-mini"},
            "tts": {
                "credential": {"mode": "managed"},
                "vendor": "minimax",
                "model": "speech-2.6-turbo",
                "params": {"model": "speech-2.6-turbo", "voice_setting": {"voice_id": "English_captivating_female1", "speed": 1}},
            },
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        requests_log.append((request.method, json.loads(request.content) if request.content else None))
        if request.method == "GET":
            return httpx.Response(200, json=stored_agent, headers={"ETag": '"v1"'})
        if request.method == "PATCH":
            updated = {**stored_agent, "instructions": "New instructions"}
            return httpx.Response(200, json=updated, headers={"ETag": '"v2"'})
        raise AssertionError(f"Unexpected method {request.method}")

    client = _make_client(handler, async_)
    saved_cls = AsyncSavedAgent if async_ else SavedAgent
    saved = await _run(saved_cls.get(client, stored_agent["agent_id"]), async_)

    updated_config = (
        Agent(client=client)
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(OpenAI(model="gpt-4.1-mini"))
        .with_instructions("New instructions")
        .with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1"))
    )
    updated = await _run(saved.update(updated_config), async_)
    assert updated.etag == '"v2"'

    patch_calls = [body for method, body in requests_log if method == "PATCH"]
    assert len(patch_calls) == 1
    assert "model" not in patch_calls[0]["pipeline"]["tts"]
    assert patch_calls[0]["pipeline"]["tts"]["params"]["model"] == "speech-2.6-turbo"


# --- Managed OpenAI gpt-5.6-luna & Managed Cartesia / FishAudio TTS -----------


def test_managed_openai_gpt_5_6_luna_preset_and_v3_save():
    assert "gpt-5.6-luna" in OpenAIPresetModels
    assert AgentPresets.llm.openai_gpt_5_6_luna == "openai_gpt_5_6_luna"
    llm = OpenAI(model="gpt-5.6-luna")
    assert infer_llm_preset(llm.to_config()) == "openai_gpt_5_6_luna"

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        return httpx.Response(
            201,
            json={"agent_id": "3f6c2a9e-8d1b-4e7a-9c55-0b2f7d1e4a10", "agent_name": body["agent_name"], **body},
            headers={"ETag": '"v1"'},
        )

    client = _make_client(handler, async_=False)
    saved = (
        Agent(client=client)
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(llm)
        .with_instructions("Help users concisely.")
        .with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1"))
        .save(name="Luna agent")
    )
    assert saved.name == "Luna agent"
    assert seen[0]["pipeline"]["llm"]["credential"] == {"mode": "managed"}
    assert seen[0]["pipeline"]["llm"]["model"] == "gpt-5.6-luna"
    assert "url" not in seen[0]["pipeline"]["llm"]


@pytest.mark.parametrize(
    ("tts_vendor", "expected_vendor"),
    [
        (CartesiaTTS(credential_mode="managed", voice_id="voice-123", model_id="sonic-2"), "cartesia"),
        (FishAudioTTS(credential_mode="managed", reference_id="ref-123", backend="speech-1.5"), "fishaudio"),
    ],
)
def test_managed_cartesia_and_fishaudio_v3_save(tts_vendor, expected_vendor):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        return httpx.Response(
            201,
            json={"agent_id": "3f6c2a9e-8d1b-4e7a-9c55-0b2f7d1e4a10", "agent_name": body["agent_name"], **body},
            headers={"ETag": '"v1"'},
        )

    client = _make_client(handler, async_=False)
    (
        Agent(client=client)
        .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
        .with_llm(OpenAI(model="gpt-5.6-luna"))
        .with_instructions("Help users concisely.")
        .with_tts(tts_vendor)
        .save(name=f"Managed {expected_vendor}")
    )
    tts_body = seen[0]["pipeline"]["tts"]
    assert tts_body["vendor"] == expected_vendor
    assert tts_body["credential"] == {"mode": "managed"}
    assert "url" not in tts_body


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize(("name", "expected"), [(None, "Support line"), ("New name", "New name")])
@pytest.mark.asyncio
async def test_saving_by_id_keeps_the_stored_name_unless_one_is_given(async_, name, expected):
    patches = []

    def handle(request):
        if request.method == "PATCH":
            patches.append(json.loads(request.content))
        return httpx.Response(200, json={"agent_id": "a1", "agent_name": "Support line"}, headers={"ETag": '"1"'})

    http = (httpx.AsyncClient if async_ else httpx.Client)(transport=httpx.MockTransport(handle))
    client = (AsyncAgora if async_ else Agora)(area=Area.US, app_id="0" * 32, app_certificate="1" * 32, httpx_client=http)
    agent = Agent(client=client).with_instructions("Help callers.")
    if async_:
        await agent.save_async(agent_id="a1", name=name)
    else:
        agent.save(agent_id="a1", name=name)

    assert [patch["agent_name"] for patch in patches] == [expected]
