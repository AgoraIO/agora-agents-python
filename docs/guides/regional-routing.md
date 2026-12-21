---
sidebar_position: 4
title: Regional Routing
description: What the client area controls in v3.
---

# Regional Routing

Clients in `Area.US`, `Area.EU` and `Area.AP` send all v3 requests, including AgentKit sessions, to `https://agents.api.agora.io`. To use another gateway, set `V3Options(base_url=...)` or `AGORA_AGENTS_V3_BASE_URL`.

> [!NOTE]
> V3 supports global regions only. If you use `Area.CN` or the CN vendors, stay on v2.21. A v3 request from an `Area.CN` client raises `V3ConfigurationError` unless you set a v3 base URL.

`area` selects the default ASR vendor and the vendor hints your editor shows. It also selects the regional host for the [legacy v2 resources](#legacy-v2-resources).

## Area enum

```python
from agora_agent import Area
```

| Value | Region |
|---|---|
| `Area.US` | United States (west + east) |
| `Area.EU` | Europe (west + central) |
| `Area.AP` | Asia-Pacific (southeast + northeast) |
| `Area.CN` | CN region. Not available in v3 yet |

The area defaults to `Area.US`. To choose another one, pass it when creating the client:

```python
from agora_agent import Agora, Area

client = Agora(
    area=Area.EU,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)
```

## Recommended vendors by area

Bind `client` into `Agent(client=client, ...)` and construct vendors directly with SDK classes. The bound client selects `CNAgent` or `GlobalAgent` for IDE hints based on `area`, but does not restrict which vendor classes you can configure.
If you omit `with_stt()`, AgentKit uses `FengmingSTT` by default for `Area.CN` clients and `AresSTT` for global clients.

| Client area | STT classes | LLM classes | MLLM classes | TTS classes | Avatar classes |
|---|---|---|---|---|---|
| `Area.US`, `Area.EU`, `Area.AP` | `DeepgramSTT`, `SpeechmaticsSTT`, `MicrosoftSTT`, `OpenAISTT`, `GeminiSTT`, `GoogleSTT`, `AmazonSTT`, `AssemblyAISTT`, `AresSTT`, `SarvamSTT`, `XaiSTT` | `OpenAI`, `AzureOpenAI`, `Anthropic`, `Gemini`, `Groq`, `VertexAILLM`, `AmazonBedrock`, `Dify`, `CustomLLM` | `OpenAIRealtime`, `AzureOpenAIRealtime`, `GeminiLive`, `VertexAI`, `XaiGrok` | `ElevenLabsTTS`, `MicrosoftTTS`, `OpenAITTS`, `CartesiaTTS`, `GeminiTTS`, `GoogleTTS`, `AmazonTTS`, `DeepgramTTS`, `GradiumTTS`, `MistralTTS`, `TypecastTTS`, `RimeTTS`, `FishAudioTTS`, `MiniMaxTTS`, `MurfTTS`, `SarvamTTS`, `GenericTTS`, `XaiTTS` | `LiveAvatarAvatar`, `HeyGenAvatar`, `AkoolAvatar`, `AnamAvatar`, `GenericAvatar`, `Tavus`, `Protoface`, `LemonSlice` |
| `Area.CN` | `FengmingSTT`, `TencentSTT`, `MicrosoftCNSTT`, `XfyunSTT`, `XfyunBigModelSTT`, `XfyunDialectSTT` | `AliyunLLM`, `BytedanceLLM`, `DeepSeekLLM`, `TencentLLM` | `QwenOmni` | `MiniMaxCNTTS`, `TencentTTS`, `BytedanceTTS`, `MicrosoftCNTTS`, `CosyVoiceTTS`, `BytedanceDuplexTTS`, `StepFunTTS`, `GenericTTS` | `SenseTimeAvatar`, `SpatiusAvatar` |

Global client example:

```python
import os
import time

from agora_agent import Agent, Agora, Area, DeepgramSTT, MiniMaxTTS, OpenAI

client = Agora(
    area=Area.US,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)

agent = (
    Agent(
        client=client,
        turn_detection={"language": "en-US"},
    )
    .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
    .with_llm(OpenAI(model="gpt-4o-mini"))
    .with_tts(MiniMaxTTS(
        model="speech-2.6-turbo",
        voice_id="English_captivating_female1",
    ))
)

session = agent.create_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid="1001",
    remote_uids=[os.environ["AGORA_USER_UID"]],  # The one UID your end user joins the channel with.
    name=f"conversation-{int(time.time())}",
)
```

CN client example. It needs a v3 base URL to start a session:

```python
import os

from agora_agent import Agent, Agora, Area, AliyunLLM, FengmingSTT, MiniMaxCNTTS
import time

client = Agora(
    area=Area.CN,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)

agent = (
    Agent(
        client=client,
        turn_detection={"language": "zh-CN"},
    )
    .with_stt(FengmingSTT())
    .with_llm(AliyunLLM(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        model="qwen-plus",
        api_key=os.environ["ALIYUN_API_KEY"],
    ))
    .with_tts(MiniMaxCNTTS(
        key=os.environ["MINIMAX_API_KEY"],
        model="speech-01-turbo",
        voice_id="female-shaonv",
        sample_rate=16000,
    ))
)

session = agent.create_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid="1001",
    remote_uids=[os.environ["AGORA_USER_UID"]],  # The one UID your end user joins the channel with.
    name=f"conversation-{int(time.time())}",
)
```

## Area-aware agent construction

```python
from agora_agent import Agent

agent = Agent(client=client, turn_detection={"language": "zh-CN"})
```

`Agent(client=...)` returns `CNAgent` for `Area.CN` and `GlobalAgent` for global areas. A bound `client` is required. The SDK does not reject mismatched vendor classes at build time or session start.
The same bound client also controls the default ASR vendor when `with_stt()` is omitted.

## Legacy v2 resources

Only the generated v2 resources use the domain pool. Each area has two regional domain prefixes and two domain suffixes. The `Pool` class:

1. Starts with the first regional prefix and the first domain suffix
2. Resolves the best domain suffix via DNS every **30 seconds**
3. Constructs the full URL as `https://{prefix}.{suffix}/api/conversational-ai-agent` for global areas, and `https://{prefix}.{suffix}/cn/api/conversational-ai-agent` for `Area.CN`

### Region-to-domain mapping

| Area | Primary prefix | Fallback prefix | Primary suffix | Fallback suffix |
|---|---|---|---|---|
| `Area.US` | `api-us-west-1` | `api-us-east-1` | `agora.io` | `sd-rtn.com` |
| `Area.EU` | `api-eu-west-1` | `api-eu-central-1` | `agora.io` | `sd-rtn.com` |
| `Area.AP` | `api-ap-southeast-1` | `api-ap-northeast-1` | `agora.io` | `sd-rtn.com` |
| `Area.CN` | `api-cn-east-1` | `api-cn-north-1` | `sd-rtn.com` | `agora.io` |

Note: `Area.CN` uses `sd-rtn.com` as the primary suffix and the `/cn/api/conversational-ai-agent` path.

### Pool methods

These methods affect legacy v2 requests only. Calling `next_region()` does not move or retry a v3 session.

| Method | `Agora` | `AsyncAgora` | Description |
|---|---|---|---|
| `next_region()` | sync | sync | Cycle to the next domain prefix in the pool |
| `select_best_domain()` | sync | `async` (requires `await`) | Trigger a manual DNS resolution check |
| `get_current_url()` | sync | sync | Inspect the full URL currently being used |
| `pool` | sync | sync | Access the `Pool` instance for advanced usage |

```python
print(client.get_current_url())

client.select_best_domain()

# AsyncAgora requires await:
# await client.select_best_domain()
```
