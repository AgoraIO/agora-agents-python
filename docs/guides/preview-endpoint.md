---
sidebar_position: 10
title: Preview Endpoint
description: How AgentSession routes preview providers and pins the agora-feature gate header.
---

# Preview Endpoint

Some providers may be released through a preview gateway before their production API is available. `AgentSession`
and `AsyncAgentSession` detect registered preview providers from the resolved start request and route the entire
session automatically.

OpenAI GPT Live, Gemini 3.5 Transcribe Live, Gemini TTS, and Gemini Live have graduated to the production gateway and use the normal regional
endpoint, except the [Gemini Live preview models](#gemini-live-preview-models). Existing imports from `agora_agent.agentkit.preview` remain supported as compatibility aliases.

Select a supported model to use Gemini ASR on the preview endpoint. [Gemini ASR preview models](#gemini-asr-preview-models)

The preview endpoint also serves [Fish Audio Realtime](#fish-audio-realtime-preview), [Rime Prism](#rime-prism),
[Gradium two-voice TTS](#gradium-two-voice-tts), [Soniox Omnio](#soniox-omnio), and [Gemini Live Duplex 1](#gemini-live-duplex-1).

```python
from agora_agent import Agent, OpenAIGPTLive

session = (
    Agent(client)
    .with_mllm(OpenAIGPTLive(api_key=openai_api_key, prompt="Be concise"))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

Preview providers use the preview base URL and `agora-feature` gate. Sessions using `GeminiSTT` with its default model, non-preview `GeminiLive`, `GeminiTTS`, or GPT
Live use the client's normal production regional endpoint without that header.

Use the single production `GeminiLive(api_key=..., model=...)` class with `with_mllm`. The model IDs are
`models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking`; the low-latency ID is the default. Set
`thinking_level="medium"` for extended thinking. `GeminiLive` sends it only for the extended-thinking ID and the
`gemini-4-live` preview model. The Gemini
credential is sent once as `mllm.api_key`, never as `mllm.params.api_key`.

## Fish Audio Realtime Preview

Fish Realtime-1 Mini handles speech input and output over the OpenAI Realtime protocol. Use `FishAudioRealtime`
with a Fish API key and a Fish voice ID. `model` defaults to `realtime-1-mini` (`FishAudioRealtimeModels.MINI`), `url`
defaults to `wss://api.fish.audio/v1/realtime` (`FISH_AUDIO_REALTIME_URL`). `api_key` and a non-empty `voice` are required.

`FishAudioRealtime` sends `mllm.vendor: "openai"` underneath, so the REST body is exactly what `OpenAIRealtime` with
the Fish URL produces. That form still works and is equivalent. The SDK selects the Preview route with
`agora-feature: fish-audio` when the resolved `mllm.vendor` is `openai`, `mllm.url` is
`wss://api.fish.audio/v1/realtime`, and `mllm.params.model` is `realtime-1-mini`.

<!-- snippet: fragment -->
```python
import os

from agora_agent import Agent, FishAudioRealtime

session = (
    Agent(client)
    .with_mllm(FishAudioRealtime(
        api_key=os.environ["FISH_AUDIO_API_KEY"],
        voice=os.environ["FISH_AUDIO_VOICE_ID"],
    ))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

Equivalent, using `OpenAIRealtime` directly:

<!-- snippet: fragment -->
```python
from agora_agent import OpenAIRealtime

OpenAIRealtime(
    api_key=os.environ["FISH_AUDIO_API_KEY"],
    url="wss://api.fish.audio/v1/realtime",
    model="realtime-1-mini",
    voice=os.environ["FISH_AUDIO_VOICE_ID"],
    input_audio_transcription={},
)
```

`FishAudioRealtime` turns caller transcripts on by default. Fish transcribes with its own model, and each caller transcript arrives once per completed turn.
To receive transcripts over RTM, also call `.with_advanced_features(AdvancedFeatures(enable_rtm=True))` on the agent
using `AdvancedFeatures` from `agora_agent.agentkit`.
Use `session.stop()` when the call ends. If you only have the agent ID, pass `[PreviewFeatures.FISH_AUDIO]`
to `create_preview_session_clients()`. [Stopping a preview agent by ID](#stopping-a-preview-agent-by-id)

## Rime Prism

Rime Prism is a speech-to-speech model served through Agora's preview endpoint. Use `RimePrism` with a Rime API key.
`voice` defaults to `aurora`, `url` defaults to `wss://prism.api.rime.ai/v1/realtime` (`RIME_PRISM_URL`), and
`turn_detection` defaults to `{"mode": "server_vad"}`. An empty or whitespace-only `url` uses the default. `voice` defaults to `aurora` when neither `voice` nor `params["voice"]` is set.
Only `api_key` is required.

`RimePrism` sends `mllm.vendor: "rime"`. The SDK selects the preview route with `agora-feature: avatar-actions`
(`PreviewFeatures.RIME_PRISM`) whenever the resolved `mllm.vendor` is `rime`. `RimePrism` and hand-written configs route
the same way, for start, stop, say, interrupt, and history. A `RimeTTS` session (`tts.vendor: "rime"`) is a
production provider and does not use the preview route.

Each Rime API key supports one concurrent Prism session. Stop a session before you start another with the same key, or use a separate key for each concurrent session.

<!-- snippet: fragment -->
```python
import os

from agora_agent import Agent, RimePrism
from agora_agent.agentkit import AdvancedFeatures

session = (
    Agent(client)
    .with_advanced_features(AdvancedFeatures(enable_rtm=True))
    .with_parameters({"mllm_direct_audio": True})
    .with_mllm(RimePrism(
        api_key=os.environ["RIME_API_KEY"],
        instructions="You are Emma, a friendly assistant.",
        greeting_message="Hi, I'm Emma. How can I help?",
    ))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

The session posts to `https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent/v2/projects/<appid>/join` with
`agora-feature: avatar-actions` and this body:

```json
"parameters": { "data_channel": "rtm", "mllm_direct_audio": true },
"advanced_features": { "enable_rtm": true, "enable_mllm": true },
"mllm": {
  "vendor": "rime",
  "url": "wss://prism.api.rime.ai/v1/realtime",
  "api_key": "<rime-api-key>",
  "greeting_message": "Hi, I'm Emma. How can I help?",
  "messages": [ { "role": "system", "content": "You are Emma, a friendly assistant." } ],
  "params": { "voice": "aurora" },
  "turn_detection": { "mode": "server_vad" }
}
```

`instructions` is optional. When set, it becomes the first `system` entry in `mllm.messages`, ahead of any `messages`
you pass; with no `instructions` and no messages, `mllm.messages` is omitted. `params` entries are merged into
`mllm.params`; the typed options win on conflict. `failure_message`, `tools`, and `mcp_servers` are sent as
`mllm.failure_message`, `mllm.tools`, and `mllm.mcp_servers`. As for every MLLM, the body has no `mllm.enable`.

Prism waits for the caller to finish speaking. Backchannels such as "mm-hm" don't cut its reply; an explicit
interruption such as "wait, stop" does.

`mllm_direct_audio` is a session parameter, not a `RimePrism` option. When `true`, caller audio goes straight to Prism,
which cuts the time from end of speech to first audio to about 0.35 to 0.5 s (about 0.75 to 1.4 s without it). It only
applies with `turn_detection` mode `server_vad`, mono audio, SAL off, and no SIP, and it is fixed when the agent starts;
an update can't change it. The SDK doesn't set it for you. Use `session.stop()` when the call ends. If you only have
the agent ID, pass `[PreviewFeatures.RIME_PRISM]` to `create_preview_session_clients()`.
[Stopping a preview agent by ID](#stopping-a-preview-agent-by-id)

## Gradium two-voice TTS

`GradiumTTS` can speak with two voices in one reply. Pass `speakers`, a list of `GradiumSpeaker(name=..., voice_id=...)`
(plain `{"name": ..., "voice_id": ...}` dicts also work), and tell the LLM to write the speaker name in braces before
each speaker's words: `{Harper} Hi! {Nolan} Hello.` A tag sets the voice until the next tag, and each reply starts with
the first speaker. The list is sent in order as `tts.params.speakers`.

`speakers` must be a non-empty list. Each `name` and `voice_id` must be non-blank, names must be unique
(case-sensitive), and names must not contain `{` or `}`. Setting both `voice_id` and `speakers` raises a
`ValidationError`. Typed `speakers` win over `additional_params["speakers"]`.

The SDK selects the preview route with `agora-feature: avatar-actions` (`PreviewFeatures.GRADIUM_SPEAKERS`) whenever
the resolved `tts.vendor` is `gradium` and `tts.params.speakers` is a non-empty list. `GradiumTTS` and hand-written
configs route the same way. Single-voice Gradium (no `speakers`) stays on the production endpoint with no feature
header.

<!-- snippet: fragment -->
```python
import os

from agora_agent import Agent, DeepgramSTT, GradiumSpeaker, GradiumTTS, OpenAI

session = (
    Agent(client)
    .with_stt(DeepgramSTT(api_key=os.environ["DEEPGRAM_API_KEY"]))
    .with_llm(OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url="https://api.openai.com/v1/chat/completions",
        model="gpt-4o-mini",
        system_messages=[{
            "role": "system",
            "content": (
                "You are two podcast hosts, Harper and Nolan. Before each host's words, write the host's "
                "name in braces, for example: {Harper} Welcome back! {Nolan} Great to be here."
            ),
        }],
    ))
    .with_tts(GradiumTTS(
        api_key=os.environ["GRADIUM_API_KEY"],
        speakers=[
            GradiumSpeaker(name="Harper", voice_id="<harper-voice-id>"),
            GradiumSpeaker(name="Nolan", voice_id="<nolan-voice-id>"),
        ],
    ))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

The session posts to `https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent/v2/projects/<appid>/join` with
`agora-feature: avatar-actions` and this `tts`:

```json
"tts": {
  "vendor": "gradium",
  "params": {
    "api_key": "<gradium-api-key>",
    "speakers": [
      { "name": "Harper", "voice_id": "<harper-voice-id>" },
      { "name": "Nolan", "voice_id": "<nolan-voice-id>" }
    ]
  }
}
```

Use `session.stop()` when the call ends. If you only have the agent ID, pass `[PreviewFeatures.GRADIUM_SPEAKERS]` to
`create_preview_session_clients()`. [Stopping a preview agent by ID](#stopping-a-preview-agent-by-id)

## Soniox Omnio

Soniox Omnio is a speech-to-speech model: it takes caller audio and speaks its replies itself. Soniox Omnio is served
through Agora's preview endpoint. Use `SonioxOmnio` with a Soniox API key. `model` defaults to `omnio-v1`
(`SonioxOmnioModels.V1`), `voice` defaults to `Emma`, and `url` defaults to
`wss://interactions-rt.soniox.com/v1/interactions-websocket` (`SONIOX_OMNIO_URL`). Empty or whitespace-only `voice`,
`model`, and `url` use the defaults. Only `api_key` is required, and it must not be empty or whitespace-only.

`SonioxOmnio` sends `mllm.vendor: "soniox"`. The SDK selects the preview route with `agora-feature: avatar-actions`
(`PreviewFeatures.SONIOX_OMNIO`) whenever the resolved `mllm.vendor` is `soniox`, whatever the model. `SonioxOmnio` and
hand-written configs route the same way, for start, stop, say, interrupt, and history.

<!-- snippet: fragment -->
```python
import os

from agora_agent import Agent, SonioxOmnio
from agora_agent.agentkit import AdvancedFeatures

session = (
    Agent(client)
    .with_advanced_features(AdvancedFeatures(enable_rtm=True))
    .with_mllm(SonioxOmnio(
        api_key=os.environ["SONIOX_API_KEY"],
        instructions="You are Emma, a friendly assistant.",
        greeting_message="Hi, I'm Emma. How can I help?",
    ))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

The session posts to `https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent/v2/projects/<appid>/join` with
`agora-feature: avatar-actions` and this body:

```json
"advanced_features": { "enable_rtm": true, "enable_mllm": true },
"mllm": {
  "vendor": "soniox",
  "url": "wss://interactions-rt.soniox.com/v1/interactions-websocket",
  "api_key": "<soniox-api-key>",
  "greeting_message": "Hi, I'm Emma. How can I help?",
  "messages": [ { "role": "system", "content": "You are Emma, a friendly assistant." } ],
  "params": { "model": "omnio-v1", "voice": "Emma" }
}
```

`instructions` is optional. When set, it becomes the first `system` entry in `mllm.messages`, ahead of any `messages`
you pass; with no `instructions` and no messages, `mllm.messages` is omitted. The optional `single_language` (keep the
whole call in the initial language), `initial_language` (a language code such as `"en"`), `language_hints` (a list of
language codes), and `speed` are sent in `mllm.params` only when set. `speed` accepts `0.7` to `1.3`; Soniox rejects
other values, and the SDK does not check the range. `failure_message`, `tools`, and `mcp_servers` are sent as
`mllm.failure_message`, `mllm.tools`, and `mllm.mcp_servers`.

`params` entries are sent in `mllm.params` unchanged; the typed options win on conflict. Use `params` for other Soniox
Omnio session fields, for example `timezone`, `recognition_context`, `max_duration_ms`, or `voice_isolation_enabled`.
Soniox ignores fields it doesn't recognise, so check the spelling against the
[Soniox Omnio configuration reference](https://docs.soniox.com/omnio/configuration).

Omnio decides the end of each turn and transcribes callers itself, so `SonioxOmnio` has no `turn_detection` or
`input_audio_transcription` option and rejects both, including inside `params`. As for every MLLM, the body has no
`mllm.enable` and no `asr`, `llm`, or `tts`. Use `session.stop()` when the call ends. If you only have the agent ID,
pass `[PreviewFeatures.SONIOX_OMNIO]` to `create_preview_session_clients()`.
[Stopping a preview agent by ID](#stopping-a-preview-agent-by-id)

## Gemini Live preview models

`gemini-4-live`, `gemini-4-live-translate` and `models/gemini-live-1` run on the preview endpoint behind `agora-feature: gemini`. Pass the
names exactly as written, without a `models/` prefix. Apart from the model name, they use the GA Gemini Live path: same
builder, same defaults, same request body.
Only the route differs, and the model name alone picks it. Sessions read it from `mllm.params.model` in the resolved
body, so `GeminiLive` and hand-written configs route the same way.

| Model | Notes |
| ----- | ----- |
| `gemini-4-live` (`GeminiLiveModels.LIVE_4`) | Voice model. Accepts `thinking_level`. |
| `gemini-4-live-translate` (`GeminiLiveModels.LIVE_4_TRANSLATE`) | Live Translate: speech in, translated speech out. Set `translate_to`. |
| `models/gemini-live-1` (`GeminiLiveModels.LIVE_1`) | Gemini Live 1 preview voice model. Accepts `thinking_level`. Keep the `models/` prefix. |

```python
GeminiLive(
    api_key=google_api_key,
    model=GeminiLiveModels.LIVE_4,
    thinking_level="medium",
)

GeminiLive(
    api_key=google_api_key,
    model=GeminiLiveModels.LIVE_4_TRANSLATE,
    translate_to="es",
    echo_target_language=False,
)
```

### Gemini Live Duplex 1

`GeminiLiveDuplex` runs Gemini Live Duplex 1, a full-duplex voice model that only works with the Interactions API, so it
has its own vendor class and cannot run on `GeminiLive`. It sends `mllm.vendor: "gemini_duplex"`, and any session with
that vendor goes to the preview endpoint behind `agora-feature: gemini` for the whole lifecycle, sync and async.
`GeminiLive(model="models/gemini-live-duplex-1")` raises an error that points here.

```python
GeminiLiveDuplex(
    api_key=google_api_key,
    voice="Puck",
    thinking_level="medium",
    google_search=True,
)
```

A default `GeminiLiveDuplex(api_key=...)` sends:

```json
{
  "vendor": "gemini_duplex",
  "url": "wss://generativelanguage.googleapis.com/v1beta/interactions/live",
  "api_key": "<api_key>",
  "params": { "model": "models/gemini-live-duplex-1" },
  "turn_detection": { "mode": "server_vad" }
}
```

`voice`, `language`, `instructions`, `thinking_level` and `google_search` go in `mllm.params` and are omitted when unset.
Limits: English (en-US) only, server VAD only (`turn_detection` is always `server_vad`, and any other mode is rejected),
no conversation history or text input, prebuilt voices only.

`thinking_level` (`"low"`, `"medium"`, or `"high"`) is sent as `mllm.params.thinking_level`, the same placement as for
`models/gemini-3.8-live-extended-thinking`. Leave it unset to omit the field and use the model default. Other models
drop it.

`translate_to` and `echo_target_language` are sent as `params.translate_to` and `params.echo_target_language` whenever
you set them, on any model. `translate_to` codes are a vendor allow-list, not a format, and the SDK does not validate them. `es`, `fr`, `ja`,
`pt`, `zh`, `ko`, `hi`, `ar`, `de`, `pt-BR`, `pt-PT`, `zh-CN`, `zh-Hans`, and `cmn` work. `es-ES`, `en-US`, `ja-JP`,
`de-DE`, `ko-KR`, `es-MX`, and `spa` do not. A rejected code closes the socket mid-stream with an opaque `1007`, which
looks like a transport fault rather than a bad argument.

A translating session also closes with `1007` if it receives `system_instruction`, `tools`, or `media_resolution`.
The Agora extension omits all three while translating, so instructions and tools configured on a translating session
have no effect.

### Model table

`GEMINI_LIVE_MODEL_TABLE` in `agentkit/vendors/mllm.py` is the single list of Gemini Live models. Every row uses the
Gemini 3.8 builder: `url` defaults to `https://generativelanguage.googleapis.com`, `voice` defaults to `Puck`, and the
credential goes in `mllm.api_key`. A row's `preview` value is the `agora-feature` the model needs, or `None` for
production, and `extended_thinking` lets `thinking_level` through. A model missing from the table uses the generic
builder and the production route. `GEMINI_PREVIEW_MLLM_MODELS` and `PreviewFeatures.GEMINI` are derived from it.

```python
GEMINI_LIVE_MODEL_TABLE = {
    GeminiLiveModels.LIVE_38: GeminiLiveModelSpec(),
    GeminiLiveModels.LIVE_38_EXTENDED_THINKING: GeminiLiveModelSpec(extended_thinking=True),
    GeminiLiveModels.LIVE_4: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE, extended_thinking=True),
    GeminiLiveModels.LIVE_4_TRANSLATE: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE),
    GeminiLiveModels.LIVE_1: GeminiLiveModelSpec(preview=GEMINI_PREVIEW_FEATURE, extended_thinking=True),
}
```

### Start body

A preview model session sends the GA Gemini 3.8 body. Only `mllm.params.model` differs. A minimal session sends:

```json
{
  "name": "<name>",
  "properties": {
    "channel": "<channel>",
    "token": "<rtc token>",
    "agent_rtc_uid": "<uid>",
    "remote_rtc_uids": ["<uid>"],
    "mllm": {
      "vendor": "gemini",
      "api_key": "<google api key>",
      "url": "https://generativelanguage.googleapis.com",
      "params": { "model": "gemini-4-live", "voice": "Puck" }
    },
    "advanced_features": { "enable_mllm": true },
    "parameters": { "audio_scenario": "default" }
  }
}
```

MLLM is turned on with `advanced_features.enable_mllm`, never `mllm.enable`. This holds for GA and preview models and
for every other MLLM vendor. Live A/B tests on production (`models/gemini-3.8-live`) and on the preview host showed
that with `mllm.enable: true` in the body, alone or together with `enable_mllm`, RTM `message.metrics` (ttfb) never
arrive, while audio and transcripts are unaffected. The SDK therefore drops `mllm.enable` even when a custom vendor
config returns it, and merges `enable_mllm` into any `advanced_features` you set. With
`with_advanced_features({"enable_rtm": True})` the body carries
`"advanced_features": { "enable_rtm": true, "enable_mllm": true }`. Cascading sessions never get `enable_mllm`.

This is currently a known Conversational AI API bug: the presence of `mllm.enable` suppresses RTM metrics. It has been
reported to the API team. Until it is fixed, `advanced_features.enable_mllm` is the only setting that keeps metrics
working, and the SDK may switch back to `mllm.enable` once the API is fixed. Only Gemini Live was verified; other MLLM
vendors were not tested, and the SDK uses `enable_mllm` for them too.

MLLM bodies never contain `asr`, `llm`, or `tts`, not even as `null`. Anything else in the body is something you
configured, such as `mllm.greeting_message` from the `greeting` agent option or `advanced_features.enable_rtm` and
`parameters.data_channel: "rtm"` from `with_advanced_features({"enable_rtm": True})`.

With `debug=True`, the session prints the start request exactly as sent: method and URL with the project ID
redacted, the headers (including `agora-feature`) with credentials redacted, and the JSON body with secrets redacted.

## Gemini ASR preview models

Use `GeminiSTT` as the ASR stage in a cascading session. The SDK reads `asr.vendor` and `asr.params.model` from
the resolved start request. When the vendor is `gemini` and the model is exactly `gemini-transcribe-live-1` or
`gemini-transcribe-1`, the SDK routes the full session to the preview endpoint with `agora-feature: gemini`.
The same rule applies to `GeminiSTT` and hand-written ASR configurations. Other Gemini ASR model IDs, including
the default `gemini-3.5-transcribe-live`, use the regional production endpoint.

```python
from agora_agent import GeminiSTT, GeminiSTTModels

agent.with_stt(GeminiSTT(api_key=google_api_key, model=GeminiSTTModels.TRANSCRIBE_LIVE_1))
```

## Session-scoped routing

Preview routing does not mutate the bound `Agora` or `AsyncAgora` client. A session that needs a preview feature
receives private generated clients configured with:

- `PREVIEW_API_BASE_URL` (`https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent`) as the base URL. See [Base URL](#base-url).
- `agora-feature` as the feature gate header.
- All custom headers, authentication settings, timeouts, and the supplied `httpx` client from the original client.

The gate header is applied after caller-provided and per-call headers, so it cannot be accidentally blanked or replaced. It is
kept on every request made through that session. Production sessions created from the same client continue using
the regional production endpoint.

### Stopping a preview agent by ID

Use `session.stop()` or `await session.stop()` to stop a preview agent through its session. `client.stop_agent()`
uses the regional production endpoint. If you only have the preview agent ID, use `create_preview_session_clients()`
with the feature used to start the agent. Use `PreviewFeatures.GEMINI` for Gemini ASR and Gemini Live preview.

With App Credentials authentication, pass a Convo AI token in the generated client's request options. This example
stops a Gemini ASR preview agent.

<!-- snippet: fragment -->
```python
from agora_agent import generate_convo_ai_token
from agora_agent.agentkit.preview import PreviewFeatures, create_preview_session_clients

agents, _ = create_preview_session_clients(client, [PreviewFeatures.GEMINI])
token = generate_convo_ai_token(
    app_id=client.app_id,
    app_certificate=client.app_certificate,
    channel_name="stop",
    uid=0,
)
agents.stop(
    client.app_id,
    agent_id,
    request_options={"additional_headers": {"Authorization": f"agora token={token}"}},
)
```

With `AsyncAgora`, use `await agents.stop(...)`. With Basic or Token authentication, the generated client inherits
the configured credentials and `request_options` can be omitted.

## Base URL

```
https://us-west-1-preview.ai.agora.io/api/conversational-ai-agent
```

This is the preview environment. Request paths append to it exactly as they do in production, for example
`POST {base}/v2/projects/{appId}/join`. Unlike the legacy host, the base has no `/preview` segment: the service path is
`/api/conversational-ai-agent`, the same as production. `{host}/preview/api/conversational-ai-agent`,
`{host}/conversational-ai-agent`, and the bare host all return `404 NotFound`.

`https://partner.ai.agora.io/preview/api/conversational-ai-agent` is the deprecated legacy preview environment and will
be retired. It does not serve `agora-feature: gemini`; `join` there returns `503`.

## Adding a preview provider

Preview vendor classes should use the same `BaseSTT`, `BaseLLM`, `BaseMLLM`, `BaseTTS`, or `BaseAvatar` interfaces
as production vendors. When a whole vendor uses preview, register the vendor and its feature gate in
`_PREVIEW_FEATURES_BY_CATEGORY` in `agentkit/preview/client.py`. For Gemini ASR, maintain the preview model list in
`_GEMINI_ASR_PREVIEW_MODELS` in `agentkit/vendors/stt.py`.

The registry is keyed first by request category and then by the serialized vendor name:

```python
_PREVIEW_FEATURES_BY_CATEGORY = {
    "asr": {"new_vendor": "new-vendor-feature"},
    "mllm": {},
}
```

Detection uses the fully resolved request body rather than the Python class, so hand-written configs and preset
resolution follow the same routing behavior. If Fern's production request union does not contain the preview
vendor yet, the registered config bypasses that generated union while retaining normal validation for production
providers. Start requests never serialize `None` as `null`, on either route: absent `asr`, `llm`, `tts`, `preset`, and `pipeline_id` are omitted, as in Go and TypeScript.

Add routing tests for both synchronous and asynchronous sessions when registering a provider. Tests should verify
the preview base URL, exact feature header, all lifecycle requests, caller-header precedence, and that the original
client remains configured for production.

## Gemini 3.8 Flash TTS production migration

`GeminiTTS` emits `tts.vendor = "gemini"` with `api_key`, `model`, `voice`,
and optional `style` inside `tts.params`. It defaults to `gemini-3.8-flash-tts`
and `Puck`. Model names are sent unchanged; there is no automatic fallback or
model rewriting.
Model strings remain open for future model IDs. Blank keys are rejected.

Existing v2.11.0 calls now use the client's configured regional production
endpoint throughout both synchronous and asynchronous session lifecycles.
Handwritten Gemini TTS configs follow the same route, and no preview feature
header is added. `GeminiTTS` and `GeminiTTSModels` now live in `agentkit.vendors.tts`
and are registered in the global vendor catalog. Imports from the package root,
`agora_agent.agentkit.preview`, and `agora_agent.agentkit.preview.gemini_tts`
remain aliases to the same production objects. `skip_patterns` maps to the
generated top-level TTS field. `additional_params` is merged into `tts.params`,
with named options taking precedence. The provider does not expose a configurable sample rate.

```python
from agora_agent import GeminiTTS, GeminiTTSModels

agent.with_tts(GeminiTTS(
    api_key=google_api_key,
    model=GeminiTTSModels.FLASH_38,
    voice="Puck",
    style="warm and reassuring",
))
```

Greeting audio for `gemini-3.8-flash-tts` was verified in the Next.js, Python,
and Go demos on 2026-09-22. A successful start response alone does not
establish that synthesis works; verify audio delivery when testing.
