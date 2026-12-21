"""Mapping of AgentKit builders onto saved-agent and session requests."""
import json

import httpx
import pytest
from test_v3_preview import any_tts, configured, make_client, managed_llm

from agora_agent import Agent, OpenAIRealtime, secret_ref
from agora_agent.agentkit.v3 import build_body, replacement_patch


def test_tts_vendor_change_clears_params_model_only():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1", "voice": "alloy"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "microsoft", "params": {"voice_name": "en-US-AvaNeural"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts["params"] == {"voice_name": "en-US-AvaNeural", "model": None, "voice": None}
    assert "model" not in tts


def test_tts_read_only_model_is_not_patched_when_params_model_is_kept():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "model": "tts-1", "params": {"model": "tts-1"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "openai", "params": {"model": "tts-1-hd"}}}}
    tts = replacement_patch(previous, desired)["pipeline"]["tts"]
    assert tts == {"vendor": "openai", "params": {"model": "tts-1-hd"}, "headers": None}


@pytest.mark.parametrize("level", ["high", "low"])
@pytest.mark.parametrize("nested", [False, True])
def test_gemini_sensitivity_values_are_normalized(level, nested):
    from agora_agent import Agent, GeminiLive

    values = {
        "start_of_speech_sensitivity": f"START_SENSITIVITY_{level.upper()}",
        "end_of_speech_sensitivity": f"END_SENSITIVITY_{level.upper()}",
    }
    turn = {"mode": "server_vad", "server_vad_config": values} if nested else {"type": "server_vad", **values}
    client = make_client(lambda _: pytest.fail("must not send"))
    agent = Agent(client=client).with_mllm(GeminiLive(api_key="key")).with_turn_detection(turn)
    assert build_body(agent)["pipeline"]["turn_detection"] == {
        "type": "server_vad", "start_of_speech_sensitivity": level, "end_of_speech_sensitivity": level,
    }


def test_tencent_tts_credentials_leave_params():
    from agora_agent.cn import TencentTTS

    from agora_agent.agentkit.v3 import module

    errors = []
    tts = module(TencentTTS(app_id="app", secret_id="id", secret_key="key", voice_type=1).to_config(), "tts", errors)
    assert errors == []
    assert tts["credential"] == {"mode": "byok", "fields": {"secret_id": "id", "secret_key": "key"}}
    assert tts["params"] == {"app_id": "app", "voice_type": 1}


@pytest.mark.parametrize("stage,mode", [("llm", "cascaded"), ("tts", "cascaded"), ("mllm", "realtime")])
def test_update_clears_write_only_headers_unless_set(stage, mode):
    previous = {"pipeline": {"mode": mode, stage: {"vendor": "a"}}}

    def patch(config, old=previous):
        return replacement_patch(old, {"pipeline": {"mode": mode, stage: config}})["pipeline"][stage]

    assert patch({"vendor": "a"})["headers"] is None
    assert patch({"vendor": "a", "headers": {}})["headers"] is None
    assert patch({"vendor": "a", "headers": {"X-A": "1"}})["headers"] == {"X-A": "1"}
    # Nothing was saved for this stage, or the pipeline mode changes.
    assert "headers" not in patch({"vendor": "a"}, {"pipeline": {"mode": mode}})
    assert "headers" not in patch({"vendor": "a"}, {"pipeline": {"mode": "other", stage: {"vendor": "a"}}})


def test_headers_null_is_sent_on_update_and_never_on_create():
    import json

    import httpx

    bodies = []

    def handler(request):
        if request.content:
            bodies.append((request.method, json.loads(request.content)))
        return httpx.Response(200, headers={"ETag": "1"}, json={
            "agent_id": "id", "agent_name": "n", "pipeline": bodies[0][1]["pipeline"], "create_ts": 1, "update_ts": 1})

    agent = configured(make_client(handler))
    agent.save(name="n")
    agent.save(name="n", agent_id="id")
    (_, created), (method, updated) = bodies
    stages = [stage for stage in ("llm", "tts") if stage in created["pipeline"]]
    assert method == "PATCH" and stages
    for stage in stages:
        assert "headers" not in created["pipeline"][stage]
        assert updated["pipeline"][stage]["headers"] is None


async def _update_saved(stored, configure, async_):
    """Update a stored agent and return the PATCH body sent."""
    sent = []

    def handler(request):
        if request.method == "PATCH":
            sent.append(json.loads(request.content))
        data = {"agent_id": "a", "agent_name": "x", "create_ts": 1, "update_ts": 1, **stored}
        return httpx.Response(200, headers={"ETag": "1"}, json=data)

    agent = configure(Agent(client=make_client(handler, async_)))
    result = (agent.save_async if async_ else agent.save)(agent_id="a")
    if async_:
        await result
    return sent[0]


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize(("new", "expected"), [
    ({"type": "server_vad", "threshold": 0.5}, {"type": "server_vad", "threshold": 0.5, "silence_duration_ms": None}),
    ({"type": "server_vad", "threshold": 0.5, "silence_duration_ms": 300}, {"type": "server_vad", "threshold": 0.5, "silence_duration_ms": 300}),
    ({"type": "semantic_vad", "eagerness": "low"}, {"type": "semantic_vad", "eagerness": "low"}),
])
@pytest.mark.asyncio
async def test_realtime_turn_detection_update_clears_only_fields_of_the_same_type(new, expected, async_):
    stored = {"pipeline": {
        "mode": "realtime",
        "mllm": {"vendor": "openai", "credential": {"mode": "byok"}, "params": {"model": "gpt-realtime"}},
        "turn_detection": {"type": "server_vad", "threshold": 0.4, "silence_duration_ms": 300},
    }}
    body = await _update_saved(
        stored,
        lambda agent: agent.with_mllm(OpenAIRealtime(api_key=secret_ref("p", "k"), model="gpt-realtime", turn_detection=new)),
        async_,
    )
    assert body["pipeline"]["turn_detection"] == expected


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("omitted", ["llm", "tts"])
@pytest.mark.asyncio
async def test_update_keeps_a_required_stage_it_leaves_out(omitted, async_):
    stored = {"pipeline": {
        "mode": "cascaded",
        "llm": {"vendor": "openai", "model": "gpt-4o", "credential": {"mode": "managed"}},
        "tts": {"vendor": "minimax", "credential": {"mode": "managed"}},
        "avatar": {"vendor": "heygen", "enabled": True, "credential": {"mode": "byok"}},
    }}
    body = await _update_saved(
        stored, lambda agent: agent.with_tts(any_tts()) if omitted == "llm" else agent.with_llm(managed_llm()), async_,
    )
    assert omitted not in body["pipeline"]
    assert body["pipeline"]["avatar"] is None


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.parametrize("saved", [False, True])
@pytest.mark.parametrize(("agent_uid", "remote_uid", "expected"), [
    (1001, 1002, ("1001", "1002")),
    ("1001", "1002", ("1001", "1002")),
    (0, 7, ("0", "7")),
    (None, 1002, (None, "1002")),
    ("agent-bot", "user-1", ("agent-bot", "user-1")),
])
@pytest.mark.asyncio
async def test_user_ids_are_sent_as_strings(agent_uid, remote_uid, expected, saved, async_):
    bodies = []

    def handler(request):
        if request.url.path.endswith("/agents"):
            return httpx.Response(201, json={"agent_id": "a", "agent_name": "x", "create_ts": 1, "update_ts": 1})
        bodies.append(json.loads(request.content))
        return httpx.Response(201, json={"agent_session_id": "s", "status": "running", "create_ts": 1})

    owner = configured(make_client(handler, async_))
    if saved:
        owner = await owner.save_async(name="x") if async_ else owner.save(name="x")
    create = owner.create_async_session if async_ and not saved else owner.create_session
    result = create(channel="r", agent_uid=agent_uid, remote_uids=[remote_uid]).start()
    if async_:
        await result
    transport = bodies[0]["transport"]
    assert (transport.get("uid"), transport["subscribe_uids"][0]) == expected
