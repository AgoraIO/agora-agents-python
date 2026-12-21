"""Early access providers: detection, the feature header, builders and the save guard."""
import asyncio
import inspect
import json

import httpx
import pytest
from pydantic import ValidationError

from agora_agent import (
    Agent,
    AgentSession,
    Agora,
    Area,
    AsyncAgora,
    DeepgramSTT,
    FishAudioRealtime,
    GeminiLive,
    GeminiLiveDuplex,
    GeminiSTT,
    GradiumTTS,
    OpenAI,
    OpenAIRealtime,
    RimePrism,
    RimeTTS,
    SonioxOmnio,
)
from agora_agent.agentkit.v3 import build_body
from agora_agent.agentkit.vendors import GEMINI_LIVE_MODEL_TABLE, GEMINI_PREVIEW_MLLM_MODELS
from agora_agent.agentkit.vendors.catalog import GLOBAL_VENDOR_NAMESPACE
from agora_agent.agentkit.vendors.namespaces import GlobalMLLMVendors
from agora_agent.cn import QwenOmni
from agora_agent.v3 import V3Options, V3ValidationError
from agora_agent.v3.preview import PREVIEW_FEATURE_HEADER, PreviewFeatures, required_preview_features

both = pytest.mark.parametrize("async_", [False, True])
FISH_URL = "wss://api.fish.audio/v1/realtime"
SPEAKERS = [{"name": "Harper", "voice_id": "v1"}, {"name": "Nolan", "voice_id": "v2"}]


async def call(result):
    return await result if inspect.isawaitable(result) else result


class Recorder:
    def __init__(self, *replies):
        self.requests = []
        self.replies = list(replies)

    def __call__(self, request):
        self.requests.append(request)
        reply = self.replies.pop(0) if self.replies else None
        if isinstance(reply, Exception):
            raise reply
        if reply is not None:
            return reply
        return httpx.Response(201 if request.method == "POST" else 200, headers={"ETag": "1"}, json={
            "agent_session_id": "s1", "status": "running", "create_ts": 1})

    @property
    def features(self):
        return [request.headers.get(PREVIEW_FEATURE_HEADER) for request in self.requests]


def client_for(handler, async_=False, headers=None, v3_headers=None):
    """A client on the default production host."""
    transport = httpx.MockTransport(handler)
    http = httpx.AsyncClient(transport=transport) if async_ else httpx.Client(transport=transport)
    return (AsyncAgora if async_ else Agora)(area=Area.US, app_id="project", auth_token="token", httpx_client=http,
                                             headers=headers, v3=V3Options(headers=v3_headers or {}))


def realtime(client, mllm):
    return Agent(client=client).with_mllm(mllm)


def cascaded(client, *, stt=None, tts=None):
    return (Agent(client=client).with_stt(stt or DeepgramSTT(api_key="k", model="nova-3"))
            .with_llm(OpenAI(model="gpt-4o-mini"))
            .with_tts(tts or RimeTTS(key="k", speaker="astra", model_id="mistv2")))


def session_for(agent, async_, channel="c"):
    create = agent.create_async_session if async_ else agent.create_session
    return create(channel=channel, agent_uid="1", remote_uids=["2"])


PREVIEW_AGENTS = {
    "rime": (lambda c: realtime(c, RimePrism(api_key="k")), "avatar-actions", "Rime Prism"),
    "soniox": (lambda c: realtime(c, SonioxOmnio(api_key="k")), "avatar-actions", "Soniox Omnio"),
    "duplex": (lambda c: realtime(c, GeminiLiveDuplex(api_key="k")), "gemini", "Gemini Live Duplex"),
    "live-4": (lambda c: realtime(c, GeminiLive(api_key="k", model=" gemini-4-live ")), "gemini", "gemini-4-live"),
    "translate": (lambda c: realtime(c, GeminiLive(api_key="k", model="gemini-4-live-translate")), "gemini", "gemini-4-live-translate"),
    "live-1": (lambda c: realtime(c, GeminiLive(api_key="k", model="models/gemini-live-1")), "gemini", "models/gemini-live-1"),
    "fish": (lambda c: realtime(c, FishAudioRealtime(api_key="k", voice="v")), "fish-audio", "Fish Audio Realtime"),
    "fish-openai": (lambda c: realtime(c, OpenAIRealtime(api_key="k", url=FISH_URL, model="realtime-1-mini")), "fish-audio", "Fish Audio Realtime"),
    "asr-live": (lambda c: cascaded(c, stt=GeminiSTT(api_key="k", model="gemini-transcribe-live-1")), "gemini", "gemini-transcribe-live-1"),
    "asr": (lambda c: cascaded(c, stt=GeminiSTT(api_key="k", model="gemini-transcribe-1")), "gemini", "gemini-transcribe-1"),
    "gradium": (lambda c: cascaded(c, tts=GradiumTTS(api_key="k", speakers=SPEAKERS)), "avatar-actions", "Gradium Full-Duplex TTS"),
    "two": (lambda c: cascaded(c, stt=GeminiSTT(api_key="k", model="gemini-transcribe-1"), tts=GradiumTTS(api_key="k", speakers=SPEAKERS)),
            "gemini,avatar-actions", "gemini-transcribe-1 and Gradium Full-Duplex TTS are"),
}
PRODUCTION_AGENTS = {
    "openai": lambda c: realtime(c, OpenAIRealtime(api_key="k", model="gpt-realtime")),
    "gemini": lambda c: realtime(c, GeminiLive(api_key="k")),
    "qwen": lambda c: realtime(c, QwenOmni(api_key="k", url="wss://example.com/v1")),
    "gemini-asr": lambda c: cascaded(c, stt=GeminiSTT(api_key="k")),
    "rime-tts": cascaded,
    "gradium": lambda c: cascaded(c, tts=GradiumTTS(api_key="k", voice_id="v1")),
}


@pytest.mark.asyncio
@both
@pytest.mark.parametrize("name", PREVIEW_AGENTS)
async def test_start_sends_the_feature_and_later_operations_do_not(name, async_):
    build, feature, _ = PREVIEW_AGENTS[name]
    seen = Recorder()
    session = session_for(build(client_for(seen, async_)), async_)
    await call(session.start())
    await call(session.get_info())
    await call(session.say("Hi"))
    await call(session.interrupt())
    await call(session.stop())
    assert seen.features == [feature, None, None, None, None]
    assert seen.requests[0].url.path == "/v1/projects/project/sessions/ephemeral"
    assert {request.url.host for request in seen.requests} == {"agents.api.agora.io"}
    assert PREVIEW_FEATURE_HEADER not in seen.requests[0].content.decode()


@pytest.mark.asyncio
@both
@pytest.mark.parametrize("name", PRODUCTION_AGENTS)
async def test_production_providers_send_no_feature(name, async_):
    seen = Recorder()
    await call(session_for(PRODUCTION_AGENTS[name](client_for(seen, async_)), async_).start())
    assert seen.features == [None]


@pytest.mark.parametrize("pipeline,expected", [
    ({"mllm": {"vendor": "gemini_duplex", "model": "anything"}}, ["gemini"]),
    ({"mllm": {"vendor": "rime"}}, ["avatar-actions"]),
    ({"mllm": {"vendor": "soniox", "params": {"model": "future"}}}, ["avatar-actions"]),
    ({"mllm": {"vendor": "gemini", "params": {"model": "gemini-4-live"}}}, ["gemini"]),
    ({"mllm": {"vendor": "gemini", "model": "gemini-4-live-next"}}, []),
    ({"mllm": {"vendor": "vertexai", "model": "gemini-4-live"}}, []),
    ({"mllm": {"vendor": "openai", "url": FISH_URL, "params": {"model": "realtime-1-mini"}}}, ["fish-audio"]),
    ({"mllm": {"vendor": "openai", "url": FISH_URL + "/", "model": "realtime-1-mini"}}, []),
    ({"mllm": {"vendor": "openai", "url": FISH_URL, "model": "realtime-2"}}, []),
    ({"mllm": {"vendor": "openai", "model": "realtime-1-mini"}}, []),
    ({"mllm": {"vendor": "acme"}}, []),
    ({"mllm": {"vendor": "Rime"}}, []),
    ({"asr": {"vendor": "gemini", "model": "gemini-transcribe-1"}}, ["gemini"]),
    ({"asr": {"vendor": "google", "model": "gemini-transcribe-1"}}, []),
    ({"tts": {"vendor": "rime"}}, []),
    ({"tts": {"vendor": "gradium", "params": {"speakers": []}}}, []),
    ({"tts": {"vendor": "gradium", "params": {"speakers": "v1"}}}, []),
    ({"tts": {"vendor": "gradium", "params": {"speakers": SPEAKERS}}, "asr": {"vendor": "gemini", "model": "gemini-transcribe-1"}},
     ["gemini", "avatar-actions"]),
    ({"mllm": {"vendor": "rime"}, "tts": {"vendor": "gradium", "params": {"speakers": SPEAKERS}}}, ["avatar-actions"]),
    ({"mllm": None}, []),
    (None, []),
])
def test_detection_uses_exact_matches(pipeline, expected):
    assert required_preview_features(pipeline) == expected


def raw_start(client, vendor="rime", request_options=None):
    params = {"flag": False, "n": 0, "list": [], "nested": {"a": []}}
    return client.sessions.start_ephemeral(
        agent={"pipeline": {"mode": "realtime", "mllm": {
            "vendor": vendor, "credential": {"mode": "byok", "fields": {"api_key": "k"}}, "params": params}}},
        transport={"type": "rtc", "channel": "c", "uid": "1", "subscribe_uids": ["2"]},
        request_options=request_options,
    )


@pytest.mark.asyncio
@both
async def test_raw_bodies_are_detected_and_sent_unchanged(async_):
    seen = Recorder()
    client = client_for(seen, async_)
    await call(raw_start(client))
    await call(raw_start(client, "acme"))
    assert seen.features == ["avatar-actions", None]
    for request in seen.requests:
        assert json.loads(request.content)["agent"]["pipeline"]["mllm"]["params"] == {
            "flag": False, "n": 0, "list": [], "nested": {"a": []}}


@pytest.mark.asyncio
@both
@pytest.mark.parametrize("supplied,expected", [
    ("custom", "avatar-actions,custom"), ("", "avatar-actions"), (" avatar-actions , custom,custom", "avatar-actions,custom"),
])
@pytest.mark.parametrize("source", ["client", "v3", "request"])
async def test_caller_features_are_kept_and_detected_ones_cannot_be_removed(async_, supplied, expected, source):
    seen = Recorder()
    supplied_headers = {"Agora-Feature": supplied, "X-Other": "1"}
    client = client_for(seen, async_, supplied_headers if source == "client" else None, supplied_headers if source == "v3" else None)
    options = {"additional_headers": supplied_headers} if source == "request" else None
    await call(raw_start(client, request_options=options))
    request = seen.requests[0]
    assert request.headers.get_list(PREVIEW_FEATURE_HEADER) == [expected]
    assert request.headers["X-Other"] == "1"
    # The caller's own objects are never changed.
    assert supplied_headers == {"Agora-Feature": supplied, "X-Other": "1"}


@pytest.mark.asyncio
@both
async def test_a_retry_after_a_failed_start_sends_the_feature_again(async_):
    seen = Recorder(httpx.ReadTimeout("slow"), httpx.Response(503, json={"reason": "X"}))
    session = session_for(realtime(client_for(seen, async_), RimePrism(api_key="k")), async_)
    for _ in range(2):
        with pytest.raises(Exception):
            await call(session.start())
    await call(session.start())
    assert seen.features == ["avatar-actions"] * 3


@pytest.mark.asyncio
async def test_concurrent_sessions_on_one_client_stay_separate():
    seen = Recorder()
    client = client_for(seen, True)
    agents = [PREVIEW_AGENTS["rime"][0](client), PRODUCTION_AGENTS["openai"](client), PREVIEW_AGENTS["fish"][0](client)]
    await asyncio.gather(*(session_for(agent, True, f"c{i}").start() for i, agent in enumerate(agents)))
    by_channel = {json.loads(r.content)["transport"]["channel"]: r.headers.get(PREVIEW_FEATURE_HEADER) for r in seen.requests}
    assert by_channel == {"c0": "avatar-actions", "c1": None, "c2": "fish-audio"}
    assert PREVIEW_FEATURE_HEADER not in (client._client_wrapper.get_custom_headers() or {})


@pytest.mark.asyncio
@both
@pytest.mark.parametrize("name", PREVIEW_AGENTS)
async def test_saving_and_updating_are_rejected_before_any_request(name, async_):
    build, _, label = PREVIEW_AGENTS[name]
    seen = Recorder()
    agent = build(client_for(seen, async_))
    idiom = "create_async_session" if async_ else "create_session"
    for options in ({"name": "n"}, {"agent_id": "a"}):
        with pytest.raises(V3ValidationError) as error:
            await call((agent.save_async if async_ else agent.save)(**options))
        assert str(error.value).startswith(label)
        assert "currently available for ephemeral sessions only. Use agent." + idiom in str(error.value)
    assert seen.requests == []


@pytest.mark.asyncio
@both
async def test_updating_a_saved_agent_is_rejected_before_any_request(async_):
    from agora_agent.agentkit.v3 import AsyncSavedAgent, SavedAgent

    stored = httpx.Response(200, headers={"ETag": "1"}, json={"agent_id": "a", "agent_name": "n", "pipeline": {}, "create_ts": 1, "update_ts": 1})
    seen = Recorder(stored)
    client = client_for(seen, async_)
    saved = await call((AsyncSavedAgent if async_ else SavedAgent).get(client, "a"))
    with pytest.raises(V3ValidationError, match="Rime Prism is currently available for ephemeral sessions only"):
        await call(saved.update(PREVIEW_AGENTS["rime"][0](client)))
    assert [request.method for request in seen.requests] == ["GET"]


@pytest.mark.asyncio
@both
async def test_low_level_and_unknown_vendor_saves_stay_open(async_):
    seen = Recorder()
    client = client_for(seen, async_)
    for vendor in ("rime", "acme"):
        await call(client.agents.create(agent_name="n", pipeline={"mode": "realtime", "mllm": {
            "vendor": vendor, "credential": {"mode": "byok", "fields": {"api_key": "$secrets.a.b"}}}}))
    await call(client.sessions.start(agent_id="a", transport={"type": "rtc", "channel": "c", "uid": "1", "subscribe_uids": ["2"]}))
    assert seen.features == [None, None, None]


def test_directly_constructed_sessions_point_to_create_session():
    seen = Recorder()
    client = client_for(seen, False)
    for name in ("rime", "gradium"):
        session = AgentSession(client=client, agent=PREVIEW_AGENTS[name][0](client), app_id=client.app_id, name="n",
                               channel="c", agent_uid="1", remote_uids=["2"], token="t")
        with pytest.raises(ValueError, match="create_session"):
            session.start()
    assert seen.requests == []


def mllm_of(vendor, turn=None):
    agent = realtime(client_for(lambda _: None), vendor)
    return build_body(agent.with_turn_detection(turn) if turn else agent)["pipeline"]


def test_builder_defaults():
    credential = {"mode": "byok", "fields": {"api_key": "k"}}
    assert mllm_of(RimePrism(api_key="k")) == {
        "mode": "realtime", "turn_detection": {"type": "server_vad"},
        "mllm": {"vendor": "rime", "credential": credential, "url": "wss://prism.api.rime.ai/v1/realtime", "params": {"voice": "aurora"}}}
    assert mllm_of(SonioxOmnio(api_key="k", voice=" ", model="", url="")) == {
        "mode": "realtime",
        "mllm": {"vendor": "soniox", "credential": credential, "model": "omnio-v1", "params": {"voice": "Emma"},
                 "url": "wss://interactions-rt.soniox.com/v1/interactions-websocket"}}
    assert mllm_of(GeminiLiveDuplex(api_key=" k ", model=" ", google_search=False)) == {
        "mode": "realtime", "turn_detection": {"type": "server_vad"},
        "mllm": {"vendor": "gemini_duplex", "credential": credential, "model": "models/gemini-live-duplex-1",
                 "params": {"google_search": False}, "url": "wss://generativelanguage.googleapis.com/v1beta/interactions/live"}}
    assert mllm_of(FishAudioRealtime(api_key="k", voice="v")) == {
        "mode": "realtime",
        "mllm": {"vendor": "openai", "credential": credential, "model": "realtime-1-mini", "url": FISH_URL,
                 "params": {"voice": "v", "input_audio_transcription": {}}}}


def test_builder_options_and_untouched_params():
    params = {"flag": False, "n": 0, "list": [], "nested": {"a": []}}
    assert mllm_of(RimePrism(api_key="k", params={**params, "voice": "luna"}))["mllm"]["params"] == {**params, "voice": "luna"}
    soniox = SonioxOmnio(api_key="k", params=params, single_language=False, initial_language="en", language_hints=[], speed=0.7)
    assert mllm_of(soniox)["mllm"]["params"] == {
        **params, "voice": "Emma", "single_language": False, "initial_language": "en", "language_hints": [], "speed": 0.7}
    translate = GeminiLive(api_key="k", model="gemini-4-live-translate", translate_to="es", echo_target_language=False, thinking_level="low")
    assert mllm_of(translate)["mllm"]["params"] == {"voice": "Puck", "translate_to": "es", "echo_target_language": False}
    assert mllm_of(GeminiLive(api_key="k", model="gemini-4-live", thinking_level="low"))["mllm"]["params"]["thinking_level"] == "low"


@pytest.mark.parametrize("turn", [{"mode": "server_vad", "server_vad_config": {"silence_duration_ms": 0}}, {"type": "server_vad", "silence_duration_ms": 0}])
def test_turn_detection_can_be_set_on_the_vendor_or_the_agent(turn):
    expected = {"type": "server_vad", "silence_duration_ms": 0}
    for vendor in (RimePrism, GeminiLiveDuplex):
        assert mllm_of(vendor(api_key="k", turn_detection=turn))["turn_detection"] == expected
        assert mllm_of(vendor(api_key="k"), turn)["turn_detection"] == expected


def test_duplex_accepts_server_vad_only():
    with pytest.raises(ValidationError, match="server_vad"):
        GeminiLiveDuplex(api_key="k", turn_detection={"mode": "agora_vad"})
    with pytest.raises(V3ValidationError, match="server_vad only"):
        mllm_of(GeminiLiveDuplex(api_key="k"), {"type": "semantic_vad"})
    with pytest.raises(ValidationError, match="GeminiLiveDuplex"):
        GeminiLive(api_key="k", model="models/gemini-live-duplex-1")


@pytest.mark.parametrize("build", [
    lambda: RimePrism(api_key=" "), lambda: SonioxOmnio(api_key=" "), lambda: GeminiLiveDuplex(api_key=" "),
    lambda: FishAudioRealtime(api_key="k", voice=" "), lambda: FishAudioRealtime(api_key="k", voice="v", input_audio_transcription={}),
    lambda: SonioxOmnio(api_key="k", params={"turn_detection": {}}), lambda: SonioxOmnio(api_key="k", params={"input_audio_transcription": {}}),
])
def test_invalid_builder_options(build):
    with pytest.raises(ValidationError):
        build()


def test_catalogs_and_model_table():
    for name, vendor in {"rime": RimePrism, "soniox": SonioxOmnio, "fishaudio": FishAudioRealtime, "gemini_duplex": GeminiLiveDuplex}.items():
        assert GLOBAL_VENDOR_NAMESPACE.mllm[name] is vendor
        assert getattr(GlobalMLLMVendors, name) is vendor
    assert GEMINI_PREVIEW_MLLM_MODELS == {"gemini-4-live", "gemini-4-live-translate", "models/gemini-live-1"}
    assert {name for name, row in GEMINI_LIVE_MODEL_TABLE.items() if row.extended_thinking} == {
        "models/gemini-3.8-live-extended-thinking", "gemini-4-live", "models/gemini-live-1"}
    assert PreviewFeatures.RIME_PRISM == PreviewFeatures.SONIOX_OMNIO == PreviewFeatures.GRADIUM_SPEAKERS == "avatar-actions"
