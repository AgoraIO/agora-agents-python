---
sidebar_position: 10
title: Preview Endpoint
description: How AgentSession routes preview providers and pins the agora-feature gate header.
---

# Preview Endpoint

Some providers may be released through a preview gateway before their production API is available. `AgentSession`
and `AsyncAgentSession` detect registered preview providers from the resolved start request and route the entire
session automatically.

OpenAI GPT Live, Gemini STT, Gemini Live, and Gemini TTS have graduated to the production gateway and use the normal regional
endpoint. Existing imports from `agora_agent.agentkit.preview` remain supported as compatibility aliases.

```python
from agora_agent import Agent, OpenAIGPTLive

session = (
    Agent(client)
    .with_instructions("Be concise").with_mllm(OpenAIGPTLive(api_key=openai_api_key))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
agent_id = session.start()
```

Preview providers use the preview base URL and `agora-feature` gate. Sessions using `GeminiSTT`, `GeminiLive`, `GeminiTTS`, or GPT
Live use the client's normal production regional endpoint without that header.

Use the single production `GeminiLive(api_key=..., model=...)` class with `with_mllm`. The model IDs are
`models/gemini-3.8-live` and `models/gemini-3.8-live-extended-thinking`; the low-latency ID is the default. Set
`thinking_level="medium"` for extended thinking. `GeminiLive` sends it only for the extended-thinking ID. The Gemini
credential is sent once as `mllm.api_key`, never as `mllm.params.api_key`.

## Session-scoped routing

Preview routing does not mutate the bound `Agora` or `AsyncAgora` client. A session that needs a preview feature
receives private generated clients configured with:

- `https://partner.ai.agora.io/preview/api/conversational-ai-agent` as the base URL.
- `agora-feature` as the feature gate header.
- All custom headers, authentication settings, timeouts, and the supplied `httpx` client from the original client.

The gate header is applied after caller-provided and per-call headers, so it cannot be accidentally blanked or replaced. It is
kept on every request made through that session. Production sessions created from the same client continue using
the regional production endpoint.

## Adding a preview provider

Preview vendor classes should use the same `BaseSTT`, `BaseLLM`, `BaseMLLM`, `BaseTTS`, or `BaseAvatar` interfaces
as production vendors. Register the vendor and its feature gate in `_PREVIEW_FEATURES_BY_CATEGORY` in
`agentkit/preview/client.py`.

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
providers. `None` values are removed before the preview request is sent.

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
