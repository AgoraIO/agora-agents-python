"""Corrected release contract regressions, entirely offline."""
import copy
import json
from pathlib import Path

import httpx
import pytest
from test_v3_preview import any_tts, make_client, managed_llm

from agora_agent import Agent, OpenAI, secret_ref
from agora_agent.agentkit.v3 import build_body, replacement_patch
from agora_agent.agentkit.vendors.llm import AmazonBedrock
from agora_agent.agentkit.vendors.stt import AmazonSTT, GoogleSTT
from agora_agent.agentkit.vendors.tts import AmazonTTS, GoogleTTS, SarvamTTS
from agora_agent.v3.contract import validate_write


@pytest.mark.parametrize("category,vendor,expected", [
    ("asr", AmazonSTT(access_key="access", secret_key="secret", region="us-east-1", language="en-US"), {"access_key_id": "access", "secret_access_key": "secret"}),
    ("asr", GoogleSTT(project_id="p", location="global", adc_credentials_string="json", language="en"), {"adc_credentials_string": "json"}),
    ("llm", AmazonBedrock(access_key="access", secret_key="secret", region="us-east-1", model="model"), {"access_key": "access", "secret_key": "secret"}),
    ("tts", AmazonTTS(access_key="access", secret_key="secret", region="us-east-1", voice_id="Joanna", engine="neural"), {"aws_access_key_id": "access", "aws_secret_access_key": "secret"}),
    ("tts", GoogleTTS(key="json", voice_name="voice"), {"credentials": "json"}),
    ("tts", SarvamTTS(key="sarvam", target_language_code="en-IN", speaker="anushka"), {"api_subscription_key": "sarvam"}),
])
def test_public_vendor_credentials_are_lossless_and_ephemeral_only(category, vendor, expected):
    client = make_client(lambda _: pytest.fail("must not send"))
    agent = getattr(Agent(client=client).with_llm(managed_llm()).with_tts(any_tts()), "with_" + ("stt" if category == "asr" else category))(vendor)
    before = copy.deepcopy(agent.config)
    body = build_body(agent, "test")
    assert body["pipeline"][category]["credential"] == {"mode": "byok", "fields": expected}
    ephemeral = {"agent": {k: v for k, v in body.items() if k != "agent_name"}, "transport": {"type": "rtc", "channel": "r", "subscribe_uids": ["2"]}}
    validate_write("POST", "/conversational-ai/v1/projects/p/sessions/ephemeral", ephemeral)
    with pytest.raises(ValueError, match="secret_ref"):
        agent.save(name="test")
    assert agent.config == before


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_new_runtime_update_and_auto_uid(async_):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_session_id": "session", "create_ts": 1, "status": "RUNNING"})
    client = make_client(handler, async_)
    agent = Agent(client=client).with_llm(OpenAI(api_key="inline", model="gpt", base_url="https://api.openai.com/v1/chat/completions")).with_tts(any_tts())
    session = (agent.create_async_session if async_ else agent.create_session)(channel="r", remote_uids=["customer"])
    result = session.start()
    if async_:
        await result
    body = json.loads(requests[0].content)
    assert "uid" not in body["transport"]
    assert body["agent"]["pipeline"]["llm"]["credential"] == {"mode": "byok", "fields": {"api_key": "inline"}}
    properties = {"token": "renewed", "messages": [{"role": "user", "content": "Hi"}], "llm": {"params": {"temperature": 0.4}}}
    before = copy.deepcopy(properties)
    result = session.update(properties)
    if async_:
        await result
    assert requests[-1].method == "PATCH"
    assert json.loads(requests[-1].content) == {"transport": {"token": "renewed"}, "agent": {"overrides": {"messages": properties["messages"], "pipeline": {"llm": properties["llm"]}}}}
    assert properties == before
    for invalid in ({"mllm": {"params": {"model": "other"}}}, {"llm": {"params": {}}, "mllm": {"params": {}}}, {"llm": {"params": {"url": "https://other"}}}, {"mllm": {"params": {"endpoint": "https://other"}}}, {"token": None}, {"instructions": "no"}):
        count = len(requests)
        with pytest.raises(ValueError):
            result = session.update(invalid)
            if async_:
                await result
        assert len(requests) == count


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_latest_campaign_number_policy_and_retention(async_):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={})
    client = make_client(handler, async_, basic=True)
    result = client.campaigns.create(name="campaign", agent_id="a", transport={"type": "telephony", "from": "n", "call_policy": {"end_call": {"on_voicemail": True}, "max_silence_duration_ms": 30000}}, schedule={"mode": "immediate"}, contacts=[{"phone": "+12025550123"}] * 2001, data_policy={"retention": "none"}, idempotency_key="campaign-1")
    if async_:
        await result
    assert len(json.loads(requests[-1].content)["contacts"]) == 2001
    assert json.loads(requests[-1].content)["data_policy"] == {"retention": "none"}
    result = client.numbers.create(number="+12025550123", sip_trunk={"hostname": "sip.example", "allowed_ips": ["*", "192.0.2.1/24"]}, inbound={"agent_id": "a", "call_policy": {"end_call": {"on_voicemail": True}, "max_call_duration_ms": 900000, "transfer_enabled": True, "transfer": [{"to": "+14155550199", "condition": "Caller asks for human"}]}})
    if async_:
        await result
    assert json.loads(requests[-1].content)["inbound"]["call_policy"]["end_call"]["on_voicemail"]
    for invalid in ({"max_attempts": 2}, {"retry_backoff_ms": 1000}):
        with pytest.raises(ValueError):
            result = client.campaigns.update(campaign_id="c", if_match='"e"', pacing=invalid)
            if async_:
                await result
    for invalid in ("2001:db8::1", "192.0.2.1/024", "192.0.2.1/255.255.255.0", "example.org"):
        with pytest.raises(ValueError):
            result = client.numbers.create(number="+12025550123", sip_trunk={"hostname": "sip.example", "allowed_ips": [invalid]})
            if async_:
                await result


@pytest.mark.parametrize("key", ["x" * 257, "a b", "new\nline", "非ASCII"])
def test_idempotency_key_exact_contract(key):
    client = make_client(lambda _: pytest.fail("must not send"))
    with pytest.raises(ValueError):
        client.sessions.start(agent_id="a", transport={"type": "rtc", "channel": "r", "subscribe_uids": ["2"]}, idempotency_key=key)
    with pytest.raises(ValueError):
        Agent(client=client).create_session(channel="r", remote_uids=["2"], idempotency_key=key)


def test_redeploy_clears_hidden_previous_vendor_fields_and_managed_fields():
    previous = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "amazon", "credential": {"mode": "byok"}}}}
    desired = {"pipeline": {"mode": "cascaded", "tts": {"vendor": "google", "credential": {"mode": "byok", "fields": {"credentials": "$secrets.prod.google"}}}}}
    patch = replacement_patch(previous, desired)
    assert patch["pipeline"]["tts"]["credential"]["fields"] == {"aws_access_key_id": None, "aws_secret_access_key": None, "credentials": "$secrets.prod.google"}
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a", patch)
    managed = replacement_patch(previous, {"pipeline": {"mode": "cascaded", "tts": {"vendor": "google", "credential": {"mode": "managed"}}}})
    assert managed["pipeline"]["tts"]["credential"] == {"mode": "managed"}
    validate_write("PATCH", "/conversational-ai/v1/projects/p/agents/a", managed)


def test_shared_snapshot_and_public_saved_reference_only():
    root = Path(__file__).resolve().parents[2]
    assert (root / "openapi.json").read_bytes() == (root / "src/agora_agent/v3/openapi.json").read_bytes()
    client = make_client(lambda _: pytest.fail("must not send"))
    with pytest.raises(ValueError):
        client.agents.create(agent_name="unsafe", pipeline={"mode": "cascaded", **STAGES, "llm": {"credential": {"mode": "byok", "fields": {"api_key": "inline"}}}})
    with pytest.raises(ValueError):
        secret_ref("old-hyphen", "key")
    body = build_body(Agent(client=client).with_llm(OpenAI(api_key=secret_ref("prod", "key"), model="gpt-4o-mini", base_url="https://api.openai.com/v1/chat/completions")).with_tts(any_tts()), "safe")
    validate_write("POST", "/conversational-ai/v1/projects/p/agents", body)


def test_campaign_contact_count_boundaries_and_body_size():
    body = {"name": "x", "agent_id": "a", "transport": {"type": "telephony", "from": "n"}, "schedule": {"mode": "immediate"}, "contacts": [{"phone": "+12025550123"}] * 50000}
    path = "/conversational-ai/v1/projects/p/campaigns"
    validate_write("POST", path, body)
    body["contacts"].append({"phone": "+12025550123"})
    with pytest.raises(ValueError):
        validate_write("POST", path, body)
    body["contacts"] = [{"phone": "+12025550123", "values": {"text": "x" * (10 * 1024 * 1024)}}]
    with pytest.raises(ValueError, match="10 MiB"):
        validate_write("POST", path, body)


STAGES = {"llm": {"model": "gpt-5-mini", "credential": {"mode": "managed"}}, "tts": {"vendor": "minimax", "credential": {"mode": "managed"}}}
START_OF_SPEECH_WRITES = [
    ("POST", "agents", lambda start: {"agent_name": "x", "pipeline": {"mode": "cascaded", **STAGES, "turn_detection": {"start_of_speech": start}}}),
    ("POST", "sessions/ephemeral", lambda start: {"agent": {"pipeline": {"mode": "cascaded", **STAGES, "turn_detection": {"start_of_speech": start}}}, "transport": {"type": "rtc", "channel": "r", "subscribe_uids": ["2"]}}),
    ("PATCH", "agents/a", lambda start: {"pipeline": {"turn_detection": {"start_of_speech": start}}}),
]


@pytest.mark.parametrize("method,tail,wrap", START_OF_SPEECH_WRITES)
@pytest.mark.parametrize("kind", ["semantic", "vad"])
@pytest.mark.parametrize("field,valid,invalid", [
    ("interrupt_duration_ms", (120, 160, 1200, None), (119, 1201, 160.5, "160", True)),
    ("prefix_padding_ms", (0, 800, 5000, None), (-1, 5001, 800.5, "800", True)),
])
def test_start_of_speech_interrupt_and_prefix_padding_ranges(method, tail, wrap, kind, field, valid, invalid):
    path = "/conversational-ai/v1/projects/p/" + tail
    for value in valid:
        validate_write(method, path, wrap({"type": kind, field: value}))
    for value in invalid:
        with pytest.raises(ValueError):
            validate_write(method, path, wrap({"type": kind, field: value}))


def test_semantic_start_of_speech_schema_matches_vad_shape():
    from agora_agent.v3 import types as T
    schemas = json.loads((Path(__file__).resolve().parents[2] / "openapi.json").read_text())["components"]["schemas"]
    for prefix in ("", "AgentRequest_"):
        semantic = schemas[prefix + "SemanticTurnStart"]["properties"]
        vad = schemas[prefix + "VadTurnStart"]["properties"]
        assert list(semantic) == list(vad) == ["type", "interrupt_duration_ms", "speaking_interrupt_duration_ms", "prefix_padding_ms"]
        for field in ("interrupt_duration_ms", "prefix_padding_ms"):
            assert semantic[field] == vad[field]
        annotations = getattr(T, prefix + "SemanticTurnStart").__annotations__
        assert {"interrupt_duration_ms", "prefix_padding_ms"} <= set(annotations)


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_semantic_start_of_speech_sent_and_out_of_range_rejected_before_network(async_):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "a", "agent_name": "x"})
    client = make_client(handler, async_)
    start = {"type": "semantic", "interrupt_duration_ms": 200, "prefix_padding_ms": 1000}
    result = client.agents.create(agent_name="x", pipeline={"mode": "cascaded", **STAGES, "turn_detection": {"start_of_speech": start}})
    if async_:
        await result
    assert json.loads(requests[-1].content)["pipeline"]["turn_detection"]["start_of_speech"] == start
    for invalid in ({"interrupt_duration_ms": 100}, {"prefix_padding_ms": 6000}):
        count = len(requests)
        with pytest.raises(ValueError, match="outside its supported range|does not match"):
            result = client.agents.create(agent_name="x", pipeline={"mode": "cascaded", **STAGES, "turn_detection": {"start_of_speech": {"type": "semantic", **invalid}}})
            if async_:
                await result
        assert len(requests) == count


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_no_body_operations_do_not_accept_hidden_write_body(async_):
    client = make_client(lambda _: pytest.fail("must not send"), async_)
    with pytest.raises(ValueError, match="request body"):
        result = client.sessions.stop(agent_session_id="s", request_options={"additional_body_parameters": {"unsupported": True}})
        if async_:
            await result


def test_same_vendor_alternate_credential_form_clears_hidden_key():
    patch = replacement_patch({"vendor": "amazon", "credential": {"mode": "byok"}}, {"vendor": "amazon", "credential": {"mode": "byok", "fields": {"access_key": "$secrets.prod.access", "secret_key": "$secrets.prod.secret"}}}, "llm")
    assert patch["credential"]["fields"] == {"api_key": None, "access_key": "$secrets.prod.access", "secret_key": "$secrets.prod.secret"}


@pytest.mark.parametrize("module", [
    {"vendor": "amazon", "credential": {"mode": "byok", "fields": {"api_key": "wrong-field"}}},
    {"vendor": "deepgram", "credential": {"mode": "managed"}, "url": "https://custom.example"},
])
def test_vendor_conditional_credentials_are_validated(module):
    with pytest.raises(ValueError):
        validate_write("POST", "/conversational-ai/v1/projects/p/sessions/ephemeral", {"agent": {"pipeline": {"mode": "cascaded", "asr": module}}, "transport": {"type": "rtc", "channel": "r", "subscribe_uids": ["2"]}})


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_messages_shortcut_is_transport_independent(async_):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"agent_id": "legacy-session"})
    client = make_client(handler, async_)
    agent = Agent(client=client).with_llm(OpenAI(api_key="inline", model="gpt", base_url="https://api.openai.com/v1/chat/completions")).with_tts(any_tts())
    session = (agent.create_async_session if async_ else agent.create_session)(channel="r", agent_uid="1", remote_uids=["2"], token="rtc")
    session._status = "running"
    session._agent_id = "legacy-session"
    messages = [{"role": "system", "content": "Updated"}]
    properties = {"messages": messages, "llm": {"params": {"temperature": 0.2}}}
    before = copy.deepcopy(properties)
    result = session.update(properties)
    if async_:
        await result
    assert json.loads(requests[-1].content)["agent"]["overrides"] == {"messages": messages, "pipeline": {"llm": {"params": {"temperature": 0.2}}}}
    assert properties == before
    with pytest.raises(ValueError):
        result = session.update({"messages": messages, "llm": {"system_messages": messages}})
        if async_:
            await result


def test_llm_params_with_legacy_messages_spelling_is_supported():
    from agora_agent.agentkit.session_backend import update_body
    messages = [{"role": "system", "content": "Updated"}]
    assert update_body({"llm": {"system_messages": messages, "params": {"temperature": 0.2}}}) == {"agent": {"overrides": {"messages": messages, "pipeline": {"llm": {"params": {"temperature": 0.2}}}}}}
    with pytest.raises(ValueError):
        update_body({"messages": messages, "llm": {"system_messages": messages}})


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_realtime_saved_and_inline(async_):
    from agora_agent import OpenAIRealtime
    paths = []
    def handle(request):
        paths.append(request.url.path)
        payload = json.loads(request.content)
        assert request.url.host == "stage.example"
        if request.url.path.endswith("/agents"):
            assert payload["pipeline"]["mllm"]["credential"]["fields"]["api_key"] == "$secrets.prod.key"
            return httpx.Response(201, headers={"etag": '"e"'}, json={"agent_id":"a","agent_name":"test","create_ts":1,"update_ts":1})
        if request.method == "PATCH":
            assert payload["agent"]["overrides"]["pipeline"] == {"mllm":{"params":{"temperature":0.4}}}
        else:
            assert request.url.path.endswith("/sessions/ephemeral")
            pipeline = payload["agent"]["pipeline"]
            assert pipeline["mode"] == "realtime"
            assert pipeline["mllm"]["model"] == "gpt-realtime"
            assert pipeline["mllm"]["credential"] == {"mode":"byok","fields":{"api_key":"inline"}}
            assert "enable" not in pipeline["mllm"]
        return httpx.Response(200, json={"agent_session_id":"session","status":"RUNNING","create_ts":1})

    client = make_client(handle, async_)
    agent = Agent(client=client).with_mllm(OpenAIRealtime(api_key="inline", model="gpt-realtime"))
    saved = agent.with_mllm(OpenAIRealtime(api_key=secret_ref("prod", "key")))
    if async_:
        await saved.save_async(name="test")
    else:
        saved.save(name="test")
    session = (agent.create_async_session if async_ else agent.create_session)(
        channel="r", agent_uid="1", remote_uids=["2"], token="rtc")
    if async_:
        await session.start()
        await session.update({"mllm":{"params":{"temperature":0.4}}})
    else:
        session.start()
        session.update({"mllm":{"params":{"temperature":0.4}}})
    assert len(paths) == 3


def test_platform_provider_credentials():
    from agora_agent import ElevenLabsSTT, FishAudioSTT, SonioxTTS, SpekoLLM, SpekoSTT, SpekoTTS
    from agora_agent.agentkit.v3 import module
    from agora_agent.cn import MiniMaxDuplexTTS, QwenSTT, StepFunSTT

    ref = secret_ref("prod", "key")
    for stage, provider in [
        ("asr", ElevenLabsSTT(api_key=ref)), ("asr", FishAudioSTT(api_key=ref)),
        ("asr", SpekoSTT(api_key=ref)), ("asr", StepFunSTT(api_key=ref)), ("asr", QwenSTT(api_key=ref)),
        ("llm", SpekoLLM(api_key=ref)), ("tts", SonioxTTS(api_key=ref, speed=1.1)),
        ("tts", SpekoTTS(api_key=ref, sample_rate=24000)),
        ("tts", MiniMaxDuplexTTS(key=ref, model="speech-2.8-turbo", voice_id="test")),
    ]:
        errors = []
        result = module(provider.to_config(), stage, errors)
        assert not errors
        field = "key" if isinstance(provider, MiniMaxDuplexTTS) else "api_key"
        assert result["credential"] == {"mode": "byok", "fields": {field: ref}}
        assert ref not in json.dumps(result.get("params", {}))
        if isinstance(provider, SpekoLLM):
            assert result["params"]["reasoning_effort"] == "none"


def test_platform_numeric_uid_and_encryption():
    from agora_agent.v3.session_contract import validate_session

    transport = {"type": "rtc", "uid": 0, "channel": "room", "subscribe_uids": [2147483647]}
    validate_session({"agent_id": "a", "transport": transport})
    for uid in (0, -1, True, 1.5, 2147483648, 4294967296):
        with pytest.raises(ValueError):
            validate_session({"agent_id": "a", "transport": {**transport, "subscribe_uids": [uid]}})
    with pytest.raises(ValueError, match="salt"):
        validate_session({"agent_id": "a", "transport": {**transport, "encryption": {"mode": "aes_128_gcm2", "key": "key"}}})


def test_gemini_asr_preview_routing():
    from agora_agent.agentkit.preview.client import required_preview_features
    for model in ("gemini-transcribe-live-1", "gemini-transcribe-1", "gemini-3.5-transcribe-live"):
        features = required_preview_features({"asr": {"vendor": "gemini", "params": {"model": model}}})
        assert features == ([] if model == "gemini-3.5-transcribe-live" else ["gemini"])


def test_realtime_vendor_profiles_and_gateway(monkeypatch):
    from agora_agent import Agora, Area
    from agora_agent.agentkit.vendors.mllm import (
        AzureOpenAIRealtime,
        GeminiLive,
        OpenAIGPTLive,
        OpenAIRealtime,
        VertexAI,
        XaiGrok,
    )

    key = secret_ref("prod", "key")
    def handle(request):
        assert str(request.url) == "https://agents.api.agora.io/v1/projects/app/agents"
        stage = json.loads(request.content)["pipeline"]["mllm"]
        assert list(stage["credential"]["fields"].values()) == [key]
        assert key not in json.dumps(stage.get("params"))
        if stage["vendor"] in {"vertexai", "gemini"}:
            assert "url" not in stage
        if stage["vendor"] == "openai":
            assert stage["tools"][0]["name"] == "lookup"
            assert stage["tools"][0]["execution"] == {"mode":"sync"}
            assert stage["mcp_servers"][0]["transport"] == "streamable_http"
        return httpx.Response(201, headers={"etag": '"e"'}, json={"agent_id":"a","agent_name":"test","create_ts":1,"update_ts":1})

    monkeypatch.setenv("AGORA_AGENTS_V3_BASE_URL", "https://agents.api.agora.io")
    client = Agora(area=Area.US, app_id="app", auth_token="token", httpx_client=httpx.Client(transport=httpx.MockTransport(handle)))
    tool = {"type":"function","function":{"name":"lookup","description":"Lookup","parameters":{"type":"object","properties":{}}},"server":{"method":"GET","url":"https://example.com"}}
    for vendor in [
        OpenAIRealtime(api_key=key, tools=[tool], mcp_servers=[{"name":"catalog","endpoint":"https://example.com/mcp"}]),
        AzureOpenAIRealtime(api_key=key, url="wss://example.com/realtime"),
        GeminiLive(api_key=key, model="gemini-3.1-flash-live-preview"),
        VertexAI(api_key=key, model="live", project_id="p", location="us-central1"),
        VertexAI(adc_credentials_string=key, model="live", project_id="p", location="us-central1"),
        OpenAIGPTLive(api_key=key),
        XaiGrok(api_key=key),
    ]:
        Agent(client=client).with_mllm(vendor).save(name="test")

    desired = {"pipeline":{"mode":"realtime","mllm":{"vendor":"openai"}}}
    assert replacement_patch({"pipeline":{"mode":"cascaded","llm":{},"tts":{}}}, desired) == desired


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_missing_cascaded_stages_are_named_before_any_request(async_):
    agent = Agent(client=make_client(lambda _: pytest.fail("must not send"), async_))
    stages = {"LLM": agent.with_tts(any_tts()), "TTS": agent.with_llm(managed_llm()),
              "LLM and TTS": agent.with_turn_detection({"language": "ja-JP"})}
    for missing, incomplete in stages.items():
        with pytest.raises(ValueError, match=f"missing {missing}\\."):
            result = (incomplete.save_async if async_ else incomplete.save)(name="x")
            if async_:
                await result
        with pytest.raises(ValueError, match=f"missing {missing}\\."):
            (incomplete.create_async_session if async_ else incomplete.create_session)(channel="r", agent_uid="1", remote_uids=["2"])


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_saved_agent_updates_do_not_require_every_stage(async_):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(200, headers={"ETag": "1"}, json={"agent_id": "a", "agent_name": "x", "pipeline": {"mode": "cascaded"}, "create_ts": 1, "update_ts": 1})
    agent = Agent(client=make_client(handler, async_)).with_llm(managed_llm())
    result = (agent.save_async if async_ else agent.save)(agent_id="a")
    if async_:
        await result
    assert requests[-1].method == "PATCH"
    assert "tts" not in json.loads(requests[-1].content)["pipeline"]


@pytest.mark.parametrize("async_", [False, True])
@pytest.mark.asyncio
async def test_tencent_and_minimax_duplex_tts_are_sent_with_their_own_credentials(async_):
    from agora_agent.cn import MiniMaxDuplexTTS, TencentTTS

    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(201, json={"agent_session_id": "s", "agent_id": "a", "agent_name": "x", "status": "running", "create_ts": 1, "update_ts": 1})
    base = Agent(client=make_client(handler, async_)).with_llm(managed_llm())
    cases = [
        (lambda key: TencentTTS(app_id="app", secret_id=key("id"), secret_key=key("key"), voice_type=1), {"secret_id", "secret_key"}),
        (lambda key: MiniMaxDuplexTTS(key=key("key"), model="m", voice_id="v"), {"key"}),
    ]
    for build, fields in cases:
        inline = base.with_tts(build(lambda name: name))
        stored = base.with_tts(build(lambda name: secret_ref("prod", name)))
        session = (inline.create_async_session if async_ else inline.create_session)(channel="r", agent_uid="1", remote_uids=["2"])
        for send in (session.start, lambda: (stored.save_async if async_ else stored.save)(name="x")):
            result = send()
            if async_:
                await result
        started, saved = (json.loads(request.content) for request in requests[-2:])
        for tts in (started["agent"]["pipeline"]["tts"], saved["pipeline"]["tts"]):
            assert set(tts["credential"]["fields"]) == fields
            assert not fields & set(tts["params"])
        assert "agora-feature" not in requests[-2].headers


def test_scheduled_days_require_a_timezone():
    from agora_agent.v3.contract import validate

    schema = {"type": "object", "dependentRequired": {"days": ["timezone"]}}
    validate({}, schema)
    validate({"days": [1], "timezone": "UTC"}, schema)
    with pytest.raises(ValueError, match="timezone is required when days is set"):
        validate({"days": [1]}, schema)
    body = {"name": "x", "agent_id": "a", "transport": {"type": "telephony", "from": "n"}, "contacts": [{"phone": "+12025550123"}]}
    path = "/conversational-ai/v1/projects/p/campaigns"
    days = [{"weekday": "mon", "ranges": [{"start": "09:00", "end": "17:00"}]}]
    validate_write("POST", path, {**body, "schedule": {"mode": "immediate", "days": days, "timezone": "UTC"}})
    with pytest.raises(ValueError):
        validate_write("POST", path, {**body, "schedule": {"mode": "immediate", "days": days}})


@pytest.mark.parametrize("path", ["sessions", "sessions/ephemeral"])
def test_geofence_is_still_accepted(path):
    body = {"transport": {"type": "rtc", "channel": "r", "subscribe_uids": ["2"], "geofence": {"area": "global", "exclude_area": "india"}}}
    body.update({"agent_id": "a"} if path == "sessions" else {"agent": {"pipeline": {"mode": "cascaded", **STAGES}}})
    validate_write("POST", "/conversational-ai/v1/projects/p/" + path, body)
