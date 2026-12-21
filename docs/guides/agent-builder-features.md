---
sidebar_position: 5
title: Agent Builder Features
description: Configure tools, filler words, and more.
---

# Agent Builder Features

The Agent builder supports many configuration options beyond the core LLM, TTS, and STT vendors. This guide shows how to use each feature.


Unless noted otherwise, examples below assume you already created a client:

```python
from agora_agent import Agora, Area

client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')
```

Pass `client=client` to every `Agent(...)` builder. `create_session()` and `create_async_session()` raise `ValueError` without a bound client.

## Overview

| Feature | Method | Description |
|---|---|---|
| `pipeline.silence_config` | `with_silence` | Prompt the participant after silence |
| `failure_message` | LLM vendor option | Message spoken when LLM fails |
| `max_history` | LLM vendor option | Maximum recent messages in context, excluding agent instructions |
| `filler_words` | `with_filler_words(config)` | Filler words while waiting for LLM |

## Tool configuration

Pass inline function tools and MCP servers to the LLM or realtime vendor. AgentKit sends them with the model. Function tool names can contain only letters and digits, such as `getWeather`, and each tool needs a description. See the [upgrade guide](./v3-api-preview.md) for all the rules. The platform enables client signaling automatically. The v3 API has no Selective Attention Locking (SAL) setting, so starting or saving an agent that uses `with_sal()` fails.

## Silence handling

Choose how long the agent waits before prompting the user.

```python
from agora_agent import (
    Agent,
    SilenceConfig,
    SilenceActionValues,
)

agent = (
    Agent(client=client)
    .with_silence(SilenceConfig(
        timeout_ms=10000,
        action=SilenceActionValues.SPEAK,
        content="I'm still here. Take your time.",
    ))
    .with_llm(OpenAI(api_key='...', base_url='https://api.openai.com/v1/chat/completions', model='gpt-4o-mini'))
    .with_tts(ElevenLabsTTS(key='...', model_id='...', voice_id='...', base_url='wss://api.elevenlabs.io/v1', sample_rate=24000))
    .with_stt(DeepgramSTT(api_key='...', model='nova-2'))
)
```

## Failure Message and Max History

```python
agent = (
    Agent(client=client)
    .with_llm(OpenAI(
        api_key='...',
        base_url='https://api.openai.com/v1/chat/completions',
        model='gpt-4o-mini',
        failure_message='Something went wrong.',
        max_history=15,
    ))
    .with_tts(ElevenLabsTTS(key='...', model_id='...', voice_id='...', base_url='wss://api.elevenlabs.io/v1', sample_rate=24000))
    .with_stt(DeepgramSTT(api_key='...', model='nova-2'))
)
```

## Filler words

While the agent waits for the LLM, it can play a short phrase. This example waits 1.5 seconds and shuffles the phrases.

```python
support = agent.with_filler_words({
    "trigger": {"response_wait_ms": 1500},
    "content": {"mode": "static", "phrases": ["Let me check.", "One moment."]},
})
```

AgentKit enables filler words when configured. Set `"enabled": False` alongside the trigger and content to disable playback while keeping those settings. If you supply a trigger, its mode defaults to `fixed_time` and `response_wait_ms` must be an integer from 100 to 10,000. Omit the whole configuration to leave filler words off on a new agent.

Use `static` with 1–100 phrases and a selection rule of `shuffle` (default) or `round_robin`. For `generated` content, supply nonblank instructions directly on the content object. The agent uses its own BYOK OpenAI, Groq, or xAI LLM with OpenAI style, a model, and no custom headers.

## Properties (Getters)

Read back configuration via properties:

```python
from agora_agent import Agent

agent = Agent(client=client)

agent.sal            # SalConfig | None
agent.filler_words
agent.config         # Full read-only snapshot
```

## Chaining All Features

```python
from agora_agent import Agora, Area
import time
from agora_agent import (
    Agent,
    SilenceConfig,
    SilenceActionValues,
)
from agora_agent import OpenAI, ElevenLabsTTS, DeepgramSTT

client = Agora(
    area=Area.US,
    app_id='your-app-id',
    app_certificate='your-app-certificate',
)

agent = (
    Agent(client=client)
    .with_greeting('Hello! How can I help?').with_instructions('You are a helpful voice assistant.').with_llm(OpenAI(
        api_key='your-key',
        base_url='https://api.openai.com/v1/chat/completions',
        model='gpt-4o-mini',
        failure_message='Sorry, I had trouble processing that.',
        max_history=20,
    ))
    .with_tts(ElevenLabsTTS(key='your-key', model_id='eleven_flash_v2_5', voice_id='your-voice-id', base_url='wss://api.elevenlabs.io/v1', sample_rate=24000))
    .with_stt(DeepgramSTT(api_key='your-key', model='nova-2', language='en-US'))
    .with_silence(SilenceConfig(
        timeout_ms=8000,
        action=SilenceActionValues.SPEAK,
        content="I'm listening.",
    ))
    .with_filler_words({
        "trigger": {"response_wait_ms": 1500},
        "content": {"mode": "static", "phrases": ["Let me check.", "One moment."]},
    })
)

session = agent.create_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid='1',
    remote_uids=['100'],
    name=f"conversation-{int(time.time())}",
    idle_timeout=120,
)

agent_id = session.start()
```

## Next steps

- [Agent Reference](../reference/agent.md) — full API signatures
- [Cascading Flow](./cascading-flow.md) — ASR → LLM → TTS setup
- [MLLM Flow](./mllm-flow.md) — multimodal flow with `mllm.enable`
- [Regional Routing](./regional-routing.md) — client area and geofence
