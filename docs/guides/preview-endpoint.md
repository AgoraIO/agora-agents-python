---
sidebar_position: 10
title: Early Access Providers
description: Use early access providers in ephemeral sessions.
---

<a id="preview-endpoint"></a>

# Early access providers

Some providers are available before their general release. Use them like any other provider: configure the agent, create a session and start it. The SDK detects them from the session configuration and needs no extra settings. Your project must have access to the provider.

```python
import os

from agora_agent import Agent, RimePrism

session = (
    Agent(client=client)
    .with_instructions("Help the caller.")
    .with_greeting("Hi, how can I help?")
    .with_mllm(RimePrism(api_key=os.environ["RIME_API_KEY"]))
    .create_session(channel="support", agent_uid="1002", remote_uids=["1001"])
)
session.start()
```

## Providers

| Provider | Configuration | Detected from | `agora-feature` |
|---|---|---|---|
| Gemini Live 4, Live Translate and Live 1 | `GeminiLive(model=...)` | `mllm.vendor` is `gemini` and the model is `gemini-4-live`, `gemini-4-live-translate` or `models/gemini-live-1` | `gemini` |
| Gemini Live Duplex | `GeminiLiveDuplex` | `mllm.vendor` is `gemini_duplex` | `gemini` |
| Gemini transcription | `GeminiSTT(model=...)` | `asr.vendor` is `gemini` and the model is `gemini-transcribe-live-1` or `gemini-transcribe-1` | `gemini` |
| Fish Audio Realtime-1 Mini | `FishAudioRealtime` | `mllm.vendor` is `openai`, the URL is `wss://api.fish.audio/v1/realtime` and the model is `realtime-1-mini` | `fish-audio` |
| Rime Prism | `RimePrism` | `mllm.vendor` is `rime` | `avatar-actions` |
| Soniox Omnio | `SonioxOmnio` | `mllm.vendor` is `soniox` | `avatar-actions` |
| Gradium Full-Duplex TTS (multiple speakers) | `GradiumTTS(speakers=[...])` | `tts.vendor` is `gradium` and `tts.params.speakers` isn't empty | `avatar-actions` |

Other models from these companies, such as Rime TTS, single-voice Gradium and production Gemini models, aren't early access and work everywhere.

See the [vendor reference](../reference/vendors.md) for each provider's options. Set instructions, greetings and messages on the agent.

## Ephemeral sessions only

Early access providers work with sessions created by `agent.create_session(...)` or `agent.create_async_session(...)`. Saving an agent that uses one, or updating a saved agent to use one, raises `V3ValidationError` before any request is sent. These providers are intended for RTC sessions.

## How requests are sent

The SDK adds the `agora-feature` header to the request that starts the ephemeral session. The host, path and authentication are the same as for any other session. An agent that uses several early access providers sends each value once, separated by commas.

- Low-level calls to `client.sessions.start_ephemeral(...)` get the header too.
- If you set `agora-feature` yourself, the SDK keeps your values and adds any it needs.
- Stopping, updating, speaking and reading history need no header, so `client.stop_agent(...)` works with an agent ID.
- `agora-feature` is sent to Agora. It is unrelated to a provider's `headers` option, which Agora sends to that provider.

## Adding a provider

Add a rule to `PREVIEW_RULES` in `src/agora_agent/v3/preview.py`. A rule matches the final request, so it covers builders and raw request bodies. Add a builder if the provider needs one, and cover both in `tests/custom/test_preview.py`.

## Moving a provider to production

Delete its rule. The SDK then stops sending the header and allows the provider in saved agents. Update the table above and the changelog.
