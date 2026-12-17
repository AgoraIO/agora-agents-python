---
sidebar_position: 4
title: Vendors
description: Typed vendor classes for LLM, TTS, STT, MLLM, and Avatar providers.
---

# Vendors

The SDK provides typed vendor classes for every supported provider. Each vendor class validates its configuration with Pydantic and produces the correct API payload automatically.

All vendor classes are imported from `agora_agent`.

<!-- snippet: executable -->
```python
from agora_agent import OpenAI, ElevenLabsTTS, DeepgramTTS, DeepgramSTT
```

## LLM Vendors

Used with `agent.with_llm()` for the cascading flow (ASR → LLM → TTS).

| Class | Provider | Required Parameters |
|---|---|---|
| `OpenAI` | OpenAI | `model` for Agora-managed global models; `api_key`, `base_url`, `model` for BYOK |
| `AzureOpenAI` | Azure OpenAI | `api_key`, `model`, `endpoint`, `deployment_name` |
| `Anthropic` | Anthropic | `api_key`, `model`, `url`, `headers`, `max_tokens` |
| `Gemini` | Google Gemini | `api_key`, `model`; optional `url` |
| `Groq` | Groq | `api_key`, `model`, `base_url` |
| `VertexAILLM` | Google Vertex AI | `api_key`, `model`, `project_id`, `location` |
| `AmazonBedrock` | Amazon Bedrock | `access_key`, `secret_key`, `region`, `model` |
| `Dify` | Dify | `api_key`, `url`, `model` |
| `CustomLLM` | OpenAI-compatible LLM | `api_key`, `base_url`, `model` |
| `SpekoLLM` | Speko Router | `api_key` |

### CN LLM Vendors

Used with `agent.with_llm()` when routing to `Area.CN`. All CN LLM helpers use an OpenAI-compatible shape.

| Class | Provider | Required Parameters |
|---|---|---|
| `AliyunLLM` | Alibaba Cloud | `base_url`, `model`; `api_key?` for BYOK |
| `BytedanceLLM` | ByteDance | `base_url`, `model`; `api_key?` for BYOK |
| `DeepSeekLLM` | DeepSeek | `base_url`, `model`; `api_key?` for BYOK |
| `TencentLLM` | Tencent | `base_url`, `model`; `api_key?` for BYOK |

<!-- snippet: executable -->
```python
from agora_agent import OpenAI

llm = OpenAI(api_key='your-openai-key', base_url='https://api.openai.com/v1/chat/completions', model='gpt-4o-mini')
```

## TTS Vendors

Used with `agent.with_tts()`. Each TTS vendor produces audio at a specific sample rate — this matters when using [avatars](../guides/avatars.md).

| Class | Provider | Required Parameters | Sample Rate |
|---|---|---|---|
| `ElevenLabsTTS` | ElevenLabs | `key`, `model_id`, `voice_id`, `base_url` | 16000, 22050, 24000, or 44100 Hz |
| `MicrosoftTTS` | Microsoft Azure | `key`, `region`, `voice_name` | 8000, 16000, 24000, or 48000 Hz |
| `OpenAITTS` | OpenAI | `voice` for Agora-managed global `tts-1`; `api_key`, `model`, `base_url`, `voice` for BYOK | 24000 Hz (fixed) |
| `CartesiaTTS` | Cartesia | `voice_id`, `model_id`; `api_key` unless `credential_mode="managed"` | 8000–48000 Hz |
| `GoogleTTS` | Google Cloud | `key`, `voice_name` | — |
| `GeminiTTS` | Google Gemini TTS | `api_key`; model and voice have defaults | — |
| `AmazonTTS` | Amazon Polly | `access_key`, `secret_key`, `region`, `voice_id`, `engine` | — |
| `RimeTTS` | Rime | `model_id`; BYOK also requires `key` and `speaker`, managed requires `base_url` | — |
| `FishAudioTTS` | Fish Audio | `reference_id`, `backend`; `key` unless `credential_mode="managed"` | — |
| `MurfTTS` | Murf | `key`, `voice_id`, `model` | — |
| `MiniMaxTTS` | MiniMax | `model` for supported Agora-managed global models; `key`, `group_id`, `model`, `voice_id`, `url` for BYOK | — |
| `GenericTTS` | Generic OpenAI-compatible TTS over HTTP(S) | `url` | Configurable |
| `DeepgramTTS` | Deepgram | `api_key`, `model` | Configurable |
| `GradiumTTS` | Gradium | `api_key` | Configurable |
| `MistralTTS` | Mistral | `api_key` | — |
| `TypecastTTS` | Typecast | `api_key`, `voice_id`, `model` | — |
| `SarvamTTS` | Sarvam | `api_key` | — |
| `XaiTTS` | xAI | `api_key`, `language` | Configurable |
| `SonioxTTS` | Soniox | `api_key` | Configurable |
| `SpekoTTS` | Speko | `api_key`, `sample_rate` | Configurable |

`GradiumTTS` also supports two voices through `speakers`; those sessions use the [preview endpoint](../guides/preview-endpoint.md#gradium-two-voice-tts).

For `RimeTTS`, omitting `credential_mode` selects BYOK validation. Set `credential_mode=CredentialMode.MANAGED` to use managed credentials. See the [RimeTTS vendor reference](../reference/vendors.md#rimetts) for both configurations.

### CN TTS Vendors

Used with `agent.with_tts()` when routing to `Area.CN`. Use `MiniMaxCNTTS` and `MicrosoftCNTTS` for CN-specific implementations that differ from the global classes.

| Class | Provider | Required Parameters | Sample Rate |
|---|---|---|---|
| `MiniMaxCNTTS` | MiniMax (CN) | `model`, `voice_id` or `timber_weights`; `key` typically required | — |
| `MiniMaxDuplexTTS` | MiniMax Duplex (CN only) | `key`, `model`, `voice_id` | Configurable |
| `TencentTTS` | Tencent | `app_id`, `secret_id`, `secret_key`, `voice_type` | — |
| `BytedanceTTS` | ByteDance | `token`, `app_id`, `cluster`, `voice_type` | — |
| `MicrosoftCNTTS` | Microsoft Azure (CN) | `key`, `region`, `voice_name` | 8000, 16000, 24000, or 48000 Hz |
| `CosyVoiceTTS` | CosyVoice | `api_key`, `model`, `voice` | — |
| `BytedanceDuplexTTS` | ByteDance Duplex | `app_id`, `token`, `resource_id`, `speaker` | — |
| `StepFunTTS` | StepFun | `api_key`, `model`, `voice_id` | — |
| `GenericTTS` | Generic OpenAI-compatible TTS over HTTP(S) | `url` | Configurable |

<!-- snippet: executable -->
```python
from agora_agent import ElevenLabsTTS

tts = ElevenLabsTTS(
    key='your-elevenlabs-key',
    model_id='eleven_flash_v2_5',
    voice_id='your-voice-id',
    base_url='wss://api.elevenlabs.io/v1',
    sample_rate=24000,
)
```

## STT Vendors

Used with `agent.with_stt()`.

Use `turn_detection.language` for Agora interaction language; it defaults to `en-US`. STT vendor `language` options are serialized under `asr.params` using each provider's own format. If `with_stt()` is omitted, AgentKit defaults to `AresSTT` for global clients and `FengmingSTT` for `Area.CN` clients. Ares does not take a provider language option; AgentKit uses `turn_detection.language` for REST `asr.language`.

`AresSTT` and `FengmingSTT` accept an optional `keywords: List[str]` hotword list, serialized as
top-level `asr.keywords`. Both vendors also accept `additional_params`, serialized separately under `asr.params`.

| Class | Provider | Required Parameters |
|---|---|---|
| `SpeechmaticsSTT` | Speechmatics | `key`, `language`; deprecated `api_key` remains supported |
| `ElevenLabsSTT` | ElevenLabs (global) | `api_key`; optional `additional_params` |
| `FishAudioSTT` | Fish Audio (global) | `api_key`; optional `additional_params` |
| `SpekoSTT` | Speko (global) | `api_key`; optional `additional_params` |
| `DeepgramSTT` | Deepgram | `model` for Agora-managed `nova-2`/`nova-3`; `api_key` for BYOK; `language?`, `keyterm?` |
| `MicrosoftSTT` | Microsoft Azure | `key`, `region`, `language` |
| `OpenAISTT` | OpenAI | `api_key` |
| `GeminiSTT` | Google Gemini | `api_key`; `model` defaults to `gemini-3.5-transcribe-live`; optional `mode` supports SMART or VERBATIM |
| `GoogleSTT` | Google Cloud | `project_id`, `location`, `adc_credentials_string`, `language` |
| `AmazonSTT` | Amazon Transcribe | `access_key`, `secret_key`, `region`, `language` |
| `AssemblyAISTT` | AssemblyAI | `api_key`, `language` |
| `AresSTT` | Ares | — (all optional) |
| `SarvamSTT` | Sarvam | `api_key`, `language` |
| `RtzrSTT` | RTZR | `client_id`, `client_secret` |
| `XaiSTT` | xAI | `api_key` |

### CN STT Vendors

Used with `agent.with_stt()` when routing to `Area.CN`.

| Class | Provider | Required Parameters |
|---|---|---|
| `QwenSTT` | Qwen | `api_key`; optional `additional_params` |
| `FengmingSTT` | Fengming | — (all optional) |
| `TencentSTT` | Tencent | `key`, `app_id`, `secret`, `engine_model_type`, `voice_id` |
| `MicrosoftCNSTT` | Microsoft Azure (CN) | `key`, `region`, `language` |
| `XfyunSTT` | iFlytek | `app_id`, `access_key_id`, `access_key_secret` |
| `XfyunBigModelSTT` | iFlytek Big Model | `app_id`, `access_key_id`, `access_key_secret` |
| `XfyunDialectSTT` | iFlytek Dialect | `app_id`, `access_key_id`, `access_key_secret` |

<!-- snippet: executable -->
```python
from agora_agent import DeepgramSTT

stt = DeepgramSTT(api_key='your-deepgram-key', language='en-US', model='nova-2')
```

Preview providers, when available, are exposed from `agora_agent.agentkit.preview` and route through the
preview gateway automatically. `GeminiSTT` uses the production API for its default model,
`gemini-3.5-transcribe-live`. Its old preview import remains
available as a compatibility alias. See [Preview Endpoint](../guides/preview-endpoint.md).

`GeminiSTT` routes models `gemini-transcribe-1` and `gemini-transcribe-live-1` to the preview gateway automatically.
[Gemini ASR preview models](../guides/preview-endpoint.md#gemini-asr-preview-models)

## MLLM Vendors

Used with `agent.with_mllm()` for the [MLLM flow](../guides/mllm-flow.md). These handle audio input and output end-to-end.

| Class | Provider | Area | Required Parameters |
|---|---|---|---|
| `OpenAIRealtime` | OpenAI Realtime | Global | `api_key`; optional `turn_detection` |
| `FishAudioRealtime` | Fish Audio Realtime-1 Mini (preview; sends `mllm.vendor`: `openai`) | Global | `api_key`, `voice`; `model` and `url` have Fish defaults; caller transcripts are on by default |
| `SonioxOmnio` | Soniox Omnio (served through Agora's preview endpoint; `mllm.vendor`: `soniox`) | Global | `api_key`; `voice` defaults to `Emma`, `model` to `omnio-v1`, `url` to the Soniox Omnio URL |
| `RimePrism` | Rime Prism (served through Agora's preview endpoint; `mllm.vendor`: `rime`) | Global | `api_key`; `voice` defaults to `aurora`, `url` to the Rime Prism URL; `turn_detection` defaults to `server_vad` |
| `GeminiLiveDuplex` | Gemini Live Duplex 1 preview (Interactions API; `mllm.vendor`: `gemini_duplex`; preview endpoint) | Global | `api_key`; `model` defaults to `models/gemini-live-duplex-1`, `url` to the Interactions live URL; `turn_detection` is always `server_vad` |
| `OpenAIGPTLive` | OpenAI GPT Live | Global | `api_key`; optional `greeting` |
| `AzureOpenAIRealtime` | Azure OpenAI Realtime | Global | `api_key`, `url`, `turn_detection`; optional `max_history` |
| `GeminiLive` | Google Gemini Live API | Global | `api_key`; `model` defaults to `models/gemini-3.8-live`. All model IDs use production routing. |
| `VertexAI` | Vertex AI (Gemini Live) | Global | `model`, `project_id`, `location`, `adc_credentials_string`; optional `turn_detection` |
| `XaiGrok` | xAI Grok (`mllm.vendor`: `xai`) | Global | `api_key`; optional `voice`, `language`, `sample_rate`, `turn_detection` |
| `QwenOmni` | Alibaba Cloud Qwen Omni Realtime | CN | `api_key`, `url`; optional `turn_detection` |

<!-- snippet: executable -->
```python
from agora_agent import OpenAIRealtime

mllm = OpenAIRealtime(api_key='your-openai-key', model='gpt-4o-realtime-preview')
```

Import the CN-only Qwen helper from `agora_agent.cn`:

```python
from agora_agent.cn import QwenOmni
```

## Avatar Vendors

Used with `agent.with_avatar()` in the cascading ASR + LLM + TTS pipeline. Some avatars require specific TTS sample rates — see [Avatar Integration](../guides/avatars.md).

| Class | Provider | Required Parameters | Required TTS Sample Rate |
|---|---|---|---|
| `HeyGenAvatar` | HeyGen (deprecated alias) | `api_key`, `quality`, `agora_uid` | 24000 Hz |
| `LiveAvatarAvatar` | LiveAvatar | `api_key`, `quality`, `agora_uid` | 24000 Hz |
| `AkoolAvatar` | Akool | `api_key` | 16000 Hz |
| `AnamAvatar` | Anam | `api_key`, `avatar_id` | None |
| `GenericAvatar` | Generic Avatar | `api_key`, `api_base_url`, `avatar_id`, `agora_uid` | None |
| `Tavus` | Tavus | `api_key`, `avatar_id`, `agora_uid` | None |
| `Protoface` | Protoface | `api_key`, `avatar_id`, `agora_uid` | None |
| `LemonSlice` | LemonSlice | `api_key`, `agora_uid`, exactly one image or agent selector | None |
| `SenseTimeAvatar` | SenseTime (CN) | `agora_uid`, `app_key` | None |
| `SpatiusAvatar` | Spatius (CN) | `spatius_api_key`, `spatius_app_id`, `spatius_avatar_id`, `agora_uid` | Optional avatar-declared sample rate |

<!-- snippet: executable -->
```python
from agora_agent import HeyGenAvatar

avatar = HeyGenAvatar(api_key='your-heygen-key', quality='medium', agora_uid='2')
```

Tavus, Protoface, and LemonSlice use the generic wire configuration with provider URL defaults. LemonSlice also defaults the avatar ID to `lemonslice` and requires exactly one image or agent selector; its optional aspect ratio accepts `2x3`, `9x16`, or `1x1`. See the [Avatar Integration guide](../guides/avatars.md) for defaults, typed fields, and additional-parameter compatibility.

## Base Classes

If you need to create a custom vendor, extend the appropriate base class:

| Base Class | Abstract Method |
|---|---|
| `BaseLLM` | `to_config() -> Dict[str, Any]` |
| `BaseTTS` | `to_config() -> Dict[str, Any]`, `sample_rate -> Optional[int]` |
| `BaseSTT` | `to_config() -> Dict[str, Any]` |
| `BaseMLLM` | `to_config() -> Dict[str, Any]` |
| `BaseAvatar` | `to_config() -> Dict[str, Any]`, `required_sample_rate -> int` |

For the full constructor options for every vendor, see the [Vendor Reference](../reference/vendors.md).
