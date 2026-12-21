# Agora Conversational AI Python SDK

[![fern shield](https://img.shields.io/badge/%F0%9F%8C%BF-Built%20with%20Fern-brightgreen)](https://buildwithfern.com?utm_source=github&utm_medium=github&utm_campaign=readme&utm_source=https%3A%2F%2Fgithub.com%2FAgoraIO%2Fagora-agents-python)
[![pypi](https://img.shields.io/pypi/v/agora-agents)](https://pypi.org/project/agora-agents/)

The Agora Conversational AI SDK provides convenient access to the Agora Conversational AI APIs, 
enabling you to build voice-powered AI agents with support for both cascading flows (ASR -> LLM -> TTS) 
and multimodal flows (MLLM) for real-time audio processing.

## Run or save the same agent configuration

Use `agent.create_session(...).start()` for an ephemeral session. Call `saved = agent.save()` and then `saved.create_session(...).start()` to run by ID. Async applications use `agent.create_async_session()` and `agent.save_async()`. A saved handle owns `update(config)`, deletion, number assignment/unassignment, and client-side `list_numbers()` scans. Use `client.secrets` and `client.numbers` for provisioning, with explicit `secret_ref()` credentials for saved BYOK agents (inline keys remain valid for ephemeral sessions) and immutable `with_variable()` definitions for saved configurations.

Upgrading from v2? See the [upgrade guide](docs/guides/v3-api-preview.md#upgrade-from-v2) and the [changelog](changelog.md).

See the [agent workflow](docs/guides/agent-workflow.md) and the [v3 reference](docs/reference/v3.md) for updates, pagination, session controls and project queries. Use `client.campaigns` for outbound call campaigns. Phone calls, numbers and campaigns require `customer_id` and `customer_secret`. Other requests can also use an App ID and App Certificate, or `auth_token`. The API contract is available as [openapi.yaml](openapi.yaml).

## Install

Version 3 is in beta, so ask for it by version:

```sh
pip install agora-agents==3.0.0b1
```

### Not ready to upgrade?

You can keep using v2, the current stable version. Set an upper limit so you stay on v2 when v3 leaves beta:

```sh
pip install "agora-agents<3"
```

See the [v2 documentation](https://github.com/AgoraIO/agora-agents-python/tree/release/v2.x).

> **Global only:** v3 doesn't support `Area.CN` or the CN vendors yet. If you use them, stay on v2.

For source checkouts on Windows, use a short path and enable Git long paths before checkout:

```sh
git clone -c core.longpaths=true https://github.com/AgoraIO/agora-agents-python.git C:/src/agora-python
```

The generated legacy modules retain their public import names, including long filenames. A default Windows checkout in a deeply nested folder can still exceed OS/tool limits; installing the wheel avoids Git checkout limits.

## Requirements

- Python 3.8+

## Quick Start

Start with the `Agent` builder: create a client with app credentials, pass it to `Agent(client=client, ...)`, choose your ASR, LLM, and TTS providers, then start a session. Omit vendor API keys for supported Agora-managed global models, or provide keys when you want BYOK.
Vendor STT language maps to `pipeline.asr.language`; explicit `turn_detection.language` overrides it. Ares defaults to `en-US`.

```python
import os
import time

from agora_agent import (
    Agent,
    Agora,
    Area,
    DeepgramSTT,
    OpenAI,
    MiniMaxTTS,
)

AGENT_PROMPT = (
    "You are a concise, technically credible voice assistant. "
    "Keep replies short unless the user asks for detail."
)

GREETING = "Hi there! I am your Agora voice assistant. How can I help?"


def start_conversation() -> str:
    app_id = os.environ["AGORA_APP_ID"]
    app_certificate = os.environ["AGORA_APP_CERTIFICATE"]

    client = Agora(
        area=Area.US,
        app_id=app_id,
        app_certificate=app_certificate,
    )

    agent = Agent(client=client, turn_detection={"language": "en-US"}).with_stt(
        DeepgramSTT(
            model="nova-3",
            language="en",
        )
    ).with_greeting(GREETING).with_instructions(AGENT_PROMPT).with_llm(
        OpenAI(
            model="gpt-4o-mini",
            failure_message="Please wait a moment.",
            max_history=50,
            params={
                "max_tokens": 1024,
                "temperature": 0.7,
                "top_p": 0.9,
            },
        )
    ).with_tts(
        MiniMaxTTS(
            model="speech-2.6-turbo",
            voice_id="English_captivating_female1",
        )
    )

    session = agent.create_session(
        channel=f"demo-channel-{int(time.time())}",
        agent_uid="123456",
        remote_uids=[os.environ["AGORA_USER_UID"]],  # The one UID your end user joins the channel with.
        name=f"conversation-{int(time.time())}",
        idle_timeout=30,
        debug=False,
    )

    return session.start()
```

Set `AGORA_USER_UID` to the UID your end user joins the RTC channel with. It must match exactly: the agent listens to that one user, and v3 rejects `"*"`.

### Why no token or vendor key in the example?

`Agora` generates the required ConvoAI REST auth and RTC join tokens automatically when you provide `app_id` and `app_certificate`. For supported Agora-managed global models, leave vendor API keys unset; provide keys when you want BYOK.

### Regional agent builders

Bind the client once with `Agent(client=client, ...)` and pass vendor classes directly such as `OpenAI(...)` or `MiniMaxTTS(...)`. The bound client selects the default ASR vendor and provides IDE hints via `CNAgent` / `GlobalAgent`, but does not restrict which vendor classes you can use. See `[docs/guides/regional-routing.md](./docs/guides/regional-routing.md)` for regional examples.

## AI Studio pipeline IDs

v3 sessions don't support `pipeline_id`. Configure the providers on `Agent`, or stay on v2.21 to use a published pipeline.

### BYOK version

Use the same `Agent` builder shape, but provide credentials explicitly when you want vendor-managed billing and routing instead of Agora-managed models.

```python
agent = Agent(client=client, turn_detection={"language": "en-US"}).with_stt(
    DeepgramSTT(
        api_key=os.environ["DEEPGRAM_API_KEY"],
        model="nova-3",
        language="en",
    )
).with_greeting(GREETING).with_instructions(AGENT_PROMPT).with_llm(
    OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url="https://api.openai.com/v1/chat/completions",
        model="gpt-4o-mini",
        max_tokens=1024,
        temperature=0.7,
        top_p=0.9,
    )
).with_tts(
    ElevenLabsTTS(
        key=os.environ["ELEVENLABS_API_KEY"],
        model_id="eleven_flash_v2_5",
        voice_id=os.environ["ELEVENLABS_VOICE_ID"],
        base_url="wss://api.elevenlabs.io/v1",
    )
)
```

Migrating from `agora-agent-server-sdk` on PyPI? Use `pip install agora-agents==3.0.0b1`; imports stay `agora_agent` — see [changelog migration notes](./changelog.md#migration-notes) or [installation guide](./docs/getting-started/installation.md#migrating-from-a-previous-package-name).

## BYOK

If you want to bring your own vendor credentials instead of using Agora-managed models, use the BYOK guide:

- [BYOK Guide](./docs/guides/byok.md)

## MLLM (Realtime / Multimodal)

Use `with_mllm()` for OpenAI Realtime, Gemini Live, Vertex AI, or xAI Grok. No STT, LLM, or TTS vendor is needed when MLLM mode is enabled.

```python
from agora_agent import Agent, Agora, Area, OpenAIRealtime
import os
import time

client = Agora(
    area=Area.US,
    app_id=os.environ["AGORA_APP_ID"],
    app_certificate=os.environ["AGORA_APP_CERTIFICATE"],
)

agent = Agent(client=client).with_greeting("Hello! Ready to chat.").with_mllm(
    OpenAIRealtime(
        api_key=os.environ["OPENAI_API_KEY"],
        model="gpt-4o-realtime-preview",
    )
)

session = agent.create_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid="1",
    remote_uids=[os.environ["AGORA_USER_UID"]],  # The one UID your end user joins the channel with.
    name=f"conversation-{int(time.time())}",
)
session.start()
```

For Gemini 3.8 Live Extended Thinking, use the same single `GeminiLive` class as the regular Live model:

```python
from agora_agent import GeminiLive

gemini_agent = Agent(client=client).with_greeting("Hello! Ready to chat.").with_mllm(GeminiLive(
    api_key=os.environ["GOOGLE_API_KEY"],
    model="models/gemini-3.8-live-extended-thinking",
    thinking_level="medium",
))
```

Use `models/gemini-3.8-live` without `thinking_level` for the lower-latency model. Some newer models are in early access. See [early access providers](./docs/guides/preview-endpoint.md).

See the [MLLM Flow guide](./docs/guides/mllm-flow.md) for full examples with Gemini Live and Vertex AI.

## Documentation

API reference documentation is available [here](https://docs.agora.io/en/conversational-ai/overview).

## Reference

A full reference for this library is available [here](https://github.com/AgoraIO/agora-agents-python/blob/HEAD/reference.md).

## Exception Handling

When the API returns a non-success status code (4xx or 5xx response), a subclass of the following error
will be thrown.

```python
from agora_agent.core.api_error import ApiError

try:
    client.sessions.start(...)
except ApiError as e:
    print(e.status_code)
    print(e.body)
```

## Pagination

```python
for agent in client.agents.iter_all(limit=50):
    print(agent["agent_id"])

# Read the HTTP metadata for an existing session.
response = client.sessions.with_raw_response.get(agent_session_id=session_id)
```

### Retries

The SDK is instrumented with automatic retries with exponential backoff. A request will be retried as long
as the request is deemed retryable and the number of retry attempts has not grown larger than the configured
retry limit (default: 2).

A request is deemed retryable when any of the following HTTP status codes is returned:

- [408](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/408) (Timeout)
- [429](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/429) (Too Many Requests)
- [5XX](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/500) (Internal Server Errors)

Use the `max_retries` request option to configure this behavior.

```python
client.sessions.start(..., request_options={
    "max_retries": 1
})
```

### Timeouts

The SDK defaults to a 60 second timeout. You can configure this with a timeout option at the client or request level.

```python

from agora_agent import Agora

client = Agora(
    ...,
    timeout=20.0,
)


# Override timeout for a specific method
client.sessions.start(..., request_options={
    "timeout_in_seconds": 1
})
```

### Custom Client

You can override the `httpx` client to customize it for your use-case. Some common use-cases include support for proxies
and transports.

```python
import httpx
from agora_agent import Agora

client = Agora(
    ...,
    httpx_client=httpx.Client(
        proxy="http://my.test.proxy.example.com",
        transport=httpx.HTTPTransport(local_address="0.0.0.0"),
    ),
)
```

## Contributing

While we value open-source contributions to this SDK, this library is generated programmatically.
Additions made directly to this library would have to be moved over to our generation code,
otherwise they would be overwritten upon the next generated release. Feel free to open a PR as
a proof of concept, but know that we will not be able to merge it as-is. We suggest opening
an issue first to discuss with us!

On the other hand, contributions to the README are always very welcome!
