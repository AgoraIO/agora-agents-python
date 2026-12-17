---
sidebar_position: 4
title: Vendor Reference
description: Constructor options for all LLM, TTS, STT, MLLM, and Avatar vendor classes.
---

# Vendor Reference

All vendor classes are available from `agora_agent`:

<!-- snippet: fragment -->
```python
from agora_agent import AzureOpenAIRealtime, DeepgramSTT, OpenAI, TypecastTTS
from agora_agent.cn import QwenOmni
```

## Recommended vendors by area

Construct vendors directly from `agora_agent`, then bind a client with `Agent(client=client, ...)`. The bound client selects `CNAgent` or `GlobalAgent` for IDE hints based on `area`, but does not restrict which vendor classes you can configure.

| Area | STT classes | LLM classes | MLLM classes | TTS classes | Avatar classes |
|---|---|---|---|---|---|
| `Area.US`, `Area.EU`, `Area.AP` | `ElevenLabsSTT`, `FishAudioSTT`, `SpekoSTT`, `DeepgramSTT`, `SpeechmaticsSTT`, `MicrosoftSTT`, `OpenAISTT`, `GeminiSTT`, `GoogleSTT`, `AmazonSTT`, `AssemblyAISTT`, `AresSTT`, `SarvamSTT`, `XaiSTT` | `OpenAI`, `AzureOpenAI`, `Anthropic`, `Gemini`, `Groq`, `VertexAILLM`, `AmazonBedrock`, `Dify`, `CustomLLM`, `SpekoLLM` | `OpenAIRealtime`, `FishAudioRealtime`, `SonioxOmnio`, `RimePrism`, `AzureOpenAIRealtime`, `GeminiLive`, `VertexAI`, `XaiGrok` | `ElevenLabsTTS`, `MicrosoftTTS`, `OpenAITTS`, `CartesiaTTS`, `GeminiTTS`, `GoogleTTS`, `AmazonTTS`, `DeepgramTTS`, `GradiumTTS`, `MistralTTS`, `TypecastTTS`, `RimeTTS`, `FishAudioTTS`, `MiniMaxTTS`, `MurfTTS`, `SarvamTTS`, `GenericTTS`, `SpekoTTS`, `XaiTTS` | `LiveAvatarAvatar`, `HeyGenAvatar`, `AkoolAvatar`, `AnamAvatar`, `GenericAvatar`, `Tavus`, `Protoface`, `LemonSlice` |
| `Area.CN` | `QwenSTT`, `FengmingSTT`, `TencentSTT`, `MicrosoftCNSTT`, `XfyunSTT`, `XfyunBigModelSTT`, `XfyunDialectSTT` | `AliyunLLM`, `BytedanceLLM`, `DeepSeekLLM`, `TencentLLM` | `QwenOmni` | `MiniMaxCNTTS`, `TencentTTS`, `BytedanceTTS`, `MicrosoftCNTTS`, `CosyVoiceTTS`, `BytedanceDuplexTTS`, `StepFunTTS`, `GenericTTS` | `SenseTimeAvatar`, `SpatiusAvatar` |

Global example:

```python
from agora_agent import Agora, Area, DeepgramSTT, MiniMaxTTS, OpenAI

client = Agora(
    area=Area.US,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)

stt = DeepgramSTT(model="nova-3", language="en-US")
llm = OpenAI(model="gpt-4o-mini")
tts = MiniMaxTTS(
    model="speech_2_6_turbo",
    voice_id="English_captivating_female1",
)
```

CN example:

```python
import os

from agora_agent import Agora, Area, AliyunLLM, FengmingSTT, MiniMaxCNTTS

client = Agora(
    area=Area.CN,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)

stt = FengmingSTT()
llm = AliyunLLM(
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
    model="qwen-plus",
    api_key=os.environ["ALIYUN_API_KEY"],
)
tts = MiniMaxCNTTS(
    key=os.environ["MINIMAX_API_KEY"],
    model="speech-01-turbo",
    voice_id="female-shaonv",
)
```

---

## LLM Vendors

`greeting_configs` accepts either a dict or `LlmGreetingConfigs`. In v2.7, `greeting_configs.interruptable=False` makes the greeting uninterruptible; `True` follows the global `interruption` settings.

### `OpenAI`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | BYOK only | `None` | OpenAI API key. Optional for supported Agora-managed OpenAI models. |
| `model` | `str` | Yes | — | Model name |
| `base_url` | `str` | BYOK only | `None` | OpenAI Chat Completions endpoint URL. Required when `api_key` is set. |
| `temperature` | `float` | No | `None` | Sampling temperature (0.0–2.0) |
| `top_p` | `float` | No | `None` | Nucleus sampling (0.0–1.0) |
| `max_tokens` | `int` | No | `None` | Maximum tokens to generate |
| `system_messages` | `List[Dict]` | No | `None` | System messages |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `greeting_audio_url` | `str` | No | `None` | Publicly accessible greeting audio URL |
| `failure_message` | `str` | No | `None` | Failure message |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `params` | `Dict[str, Any]` | No | `None` | Additional model parameters |
| `headers` | `Dict[str, str]` | No | `None` | Custom HTTP headers forwarded to the LLM provider |
| `greeting_configs` | `Dict[str, Any]` | No | `None` | Greeting playback configuration |
| `template_variables` | `Dict[str, str]` | No | `None` | Template variables for messages |

`greeting_configs` may also include `audio_download_timeout_ms`, `audio_pcm_sample_rate`, and `uninterruptible_asr_policy`.

<!-- snippet: fragment -->
```python
from agora_agent import OpenAI

llm = OpenAI(api_key='your-key', base_url='https://api.openai.com/v1/chat/completions', model='gpt-4o-mini', temperature=0.7)
```

### `AzureOpenAI`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Azure OpenAI API key |
| `model` | `str` | Yes | — | Deployment's base model name. Emitted as `params.model`. |
| `endpoint` | `str` | Yes | — | Azure endpoint URL |
| `deployment_name` | `str` | Yes | — | Azure deployment name |
| `api_version` | `str` | No | `2024-08-01-preview` | Azure API version |
| `temperature` | `float` | No | `None` | Sampling temperature (0.0–2.0) |
| `top_p` | `float` | No | `None` | Nucleus sampling (0.0–1.0) |
| `max_tokens` | `int` | No | `None` | Maximum tokens |
| `system_messages` | `List[Dict]` | No | `None` | System messages |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Failure message |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `params` | `Dict[str, Any]` | No | `None` | Additional model parameters |
| `headers` | `Dict[str, str]` | No | `None` | Custom HTTP headers forwarded to the LLM provider |
| `greeting_configs` | `Dict[str, Any]` | No | `None` | Greeting playback configuration |
| `template_variables` | `Dict[str, str]` | No | `None` | Template variables for messages |

<!-- snippet: fragment -->
```python
from agora_agent import AzureOpenAI

llm = AzureOpenAI(
    api_key='your-azure-key',
    model='gpt-4o-mini',
    endpoint='https://your-resource.openai.azure.com',
    deployment_name='gpt-4o-mini',
)
```

### `Anthropic`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Anthropic API key |
| `model` | `str` | Yes | — | Model name |
| `url` | `str` | Yes | — | Anthropic messages endpoint URL |
| `headers` | `Dict[str, str]` | Yes | — | Request headers, including Anthropic API version |
| `max_tokens` | `int` | Yes | — | Maximum tokens |
| `temperature` | `float` | No | `None` | Sampling temperature (0.0–1.0) |
| `top_p` | `float` | No | `None` | Nucleus sampling (0.0–1.0) |
| `system_messages` | `List[Dict]` | No | `None` | System messages |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Failure message |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `params` | `Dict[str, Any]` | No | `None` | Additional model parameters |
| `greeting_configs` | `Dict[str, Any]` | No | `None` | Greeting playback configuration |
| `template_variables` | `Dict[str, str]` | No | `None` | Template variables for messages |

<!-- snippet: fragment -->
```python
from agora_agent import Anthropic

llm = Anthropic(
    api_key='your-anthropic-key',
    url='https://api.anthropic.com/v1/messages',
    headers={'anthropic-version': '2023-06-01'},
    model='claude-3-5-sonnet-20241022',
    max_tokens=1024,
)
```

### `Gemini`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Google AI API key |
| `model` | `str` | Yes | — | Model name |
| `url` | `str` | No | `None` | Custom Gemini `streamGenerateContent` URL. When omitted, the SDK constructs one from `model` and `api_key`. |
| `temperature` | `float` | No | `None` | Sampling temperature (0.0–2.0) |
| `top_p` | `float` | No | `None` | Nucleus sampling (0.0–1.0) |
| `top_k` | `int` | No | `None` | Top-k sampling |
| `max_output_tokens` | `int` | No | `None` | Maximum output tokens |
| `system_messages` | `List[Dict]` | No | `None` | System messages |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Failure message |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `params` | `Dict[str, Any]` | No | `None` | Additional model parameters |
| `headers` | `Dict[str, str]` | No | `None` | Custom HTTP headers forwarded to the LLM provider |
| `greeting_configs` | `Dict[str, Any]` | No | `None` | Greeting playback configuration |
| `template_variables` | `Dict[str, str]` | No | `None` | Template variables for messages |

<!-- snippet: fragment -->
```python
from agora_agent import Gemini

llm = Gemini(
    api_key='your-google-key',
    model='gemini-2.0-flash-exp',
)
```

### Other LLM vendors

The SDK also includes named helpers for the remaining Agora-supported LLM providers. These helpers choose the correct request format internally.

| Class | Provider | Key parameters |
|---|---|---|
| `Groq` | Groq | `api_key`, `model`, `base_url` |
| `VertexAILLM` | Google Vertex AI | `api_key`, `model`, `project_id`, `location`, `url?` |
| `AmazonBedrock` | Amazon Bedrock | `access_key`, `secret_key`, `region`, `model` |
| `Dify` | Dify | `api_key`, `url`, `model`, `user?`, `conversation_id?` |
| `CustomLLM` | OpenAI-compatible LLM | `api_key`, `model`, `base_url` |

### `SpekoLLM`

Speko Router uses `vendor="custom"` and `style="openai"` in the REST request. The SDK defaults to `https://router.speko.dev/v1/chat/completions` with model `auto` and sets `params.reasoning_effort` to `none` for low-latency voice interactions.

Pass `base_url` or `model` to override the defaults. Set `reasoning_effort` directly or through `params`. The named option takes precedence when both are set.

<!-- snippet: executable -->
```python
from agora_agent import SpekoLLM

llm = SpekoLLM(api_key="your-speko-key")
```

---

## TTS Vendors

### `ElevenLabsTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | ElevenLabs API key |
| `model_id` | `str` | Yes | — | Model ID (e.g., `eleven_flash_v2_5`) |
| `voice_id` | `str` | Yes | — | Voice ID |
| `base_url` | `str` | Yes | — | WebSocket base URL |
| `sample_rate` | `int` | No | `None` | Sample rate: 16000, 22050, 24000, or 44100 Hz |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |
| `optimize_streaming_latency` | `int` | No | `None` | Latency optimization level (0–4) |
| `stability` | `float` | No | `None` | Voice stability (0.0–1.0) |
| `similarity_boost` | `float` | No | `None` | Similarity boost (0.0–1.0) |
| `style` | `float` | No | `None` | Style exaggeration (0.0–1.0) |
| `use_speaker_boost` | `bool` | No | `None` | Enable speaker boost |

### `MicrosoftTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Azure subscription key |
| `region` | `str` | Yes | — | Azure region (e.g., `eastus`) |
| `voice_name` | `str` | Yes | — | Voice name (e.g., `en-US-JennyNeural`) |
| `sample_rate` | `int` | No | `None` | Sample rate: 8000, 16000, 24000, or 48000 Hz |
| `speed` | `float` | No | `None` | Speaking rate multiplier |
| `volume` | `float` | No | `None` | Audio volume |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `OpenAITTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | BYOK only | `None` | OpenAI API key |
| `voice` | `str` | Yes | — | Voice: `alloy`, `echo`, `fable`, `onyx`, `nova`, `shimmer` |
| `model` | `str` | BYOK only | `None` | Model: `tts-1` or `tts-1-hd` |
| `base_url` | `str` | BYOK only | `None` | OpenAI TTS endpoint URL |
| `instructions` | `str` | No | `None` | Custom instructions for voice style, accent, pace, and tone |
| `speed` | `float` | No | `None` | Speech speed multiplier |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

`api_key`, `model`, and `base_url` are required together for BYOK. Without `api_key`, `model` must be omitted or set to the Agora-managed `tts-1` path. Fixed sample rate: 24000 Hz.

### `CartesiaTTS`

Set `credential_mode=CredentialMode.MANAGED` to use Agora-managed credentials without an API key.
Omitting the mode retains BYOK behavior. An explicit mode is serialized as top-level `tts.credential_mode`; an empty or omitted API key is excluded from `tts.params`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `credential_mode` | `Literal["managed", "byok"]` | No | `None` | Defaults to BYOK when omitted |
| `api_key` | `str` | BYOK only | `None` | Cartesia API key; optional in managed mode |
| `voice_id` | `str` | Yes | — | Voice ID (serialized as `{"mode": "id", "id": "..."}`) |
| `model_id` | `str` | Yes | — | Model ID |
| `base_url` | `str` | No | `None` | WebSocket URL |
| `language` | `str` | No | `None` | Target language |
| `sample_rate` | `int` | No | `None` | Sample rate: 8000–48000 Hz |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `GeminiTTS`

Uses the configured regional production endpoint for synchronous and asynchronous
sessions. Package-root and historical preview imports alias the production class.
Credentials and options serialize inside `tts.params`, with `tts.vendor = "gemini"`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Google Gemini API key |
| `model` | `str` | No | `GeminiTTSModels.FLASH_38` | Model identifier, sent verbatim |
| `voice` | `str` | No | `Puck` | Voice name |
| `style` | `Optional[str]` | No | `None` | Natural-language speaking instruction |
| `additional_params` | `Optional[Dict[str, Any]]` | No | `None` | Provider-specific parameters merged into `tts.params`; named options take precedence |
| `skip_patterns` | `Optional[List[int]]` | No | `None` | Patterns to skip in TTS output |

Blank credentials, model, or voice are rejected. Existing v2.11.0 calls and raw
configs remain compatible without a preview feature header. No sample rate
option is exposed.

### `GoogleTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Google Cloud API key |
| `voice_name` | `str` | Yes | — | Voice name |
| `language_code` | `str` | No | `None` | Language code (e.g., `en-US`) |
| `sample_rate_hertz` | `int` | No | `None` | Sample rate in Hz |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `AmazonTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `access_key` | `str` | Yes | — | AWS access key |
| `secret_key` | `str` | Yes | — | AWS secret key |
| `region` | `str` | Yes | — | AWS region (e.g., `us-east-1`) |
| `voice_id` | `str` | Yes | — | Amazon Polly voice ID |
| `engine` | `str` | Yes | — | Amazon Polly engine type |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `DeepgramTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Deepgram API key |
| `model` | `str` | Yes | — | Deepgram TTS model (e.g., `aura-2-thalia-en`) |
| `base_url` | `str` | No | `None` | WebSocket endpoint; defaults server-side to `wss://api.deepgram.com/v1/speak` |
| `sample_rate` | `int` | No | `None` | Sample rate in Hz (for example, `24000`) |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Deepgram TTS parameters, flattened into `params` |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `GradiumTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Gradium API key |
| `url` | `str` | No | `None` | WebSocket endpoint for streaming TTS output |
| `model_name` | `str` | No | `None` | Gradium TTS model name (e.g., `default`) |
| `voice_id` | `str` | No | `None` | Gradium voice identifier. Cannot be combined with `speakers` |
| `speakers` | `List[GradiumSpeaker]` | No | `None` | Two-voice speakers, sent in order as `params.speakers`. Routes the session to the preview endpoint |
| `sample_rate` | `int` | No | `None` | Audio sample rate in Hz |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Gradium TTS parameters, flattened into `params` |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

`GradiumSpeaker` has two required fields, `name` and `voice_id`, serialized as `{"name": ..., "voice_id": ...}`. The
LLM writes the speaker name in braces before each speaker's words, such as `{Harper} Hi! {Nolan} Hello.`; a tag sets
the voice until the next tag, and each reply starts with the first speaker. `speakers` must be non-empty, with
non-blank names and voice IDs; names must be unique (case-sensitive) and must not contain `{` or `}`. Combining
`voice_id` with `speakers` raises a `ValidationError`. Sessions with speakers route to the preview endpoint;
single-voice Gradium stays on production. See
[Preview endpoint](../guides/preview-endpoint.md#gradium-two-voice-tts) for a full example.

<!-- snippet: fragment -->
```python
tts = GradiumTTS(
    api_key=os.environ["GRADIUM_API_KEY"],
    speakers=[
        GradiumSpeaker(name="Harper", voice_id="<harper-voice-id>"),
        GradiumSpeaker(name="Nolan", voice_id="<nolan-voice-id>"),
    ],
)
# LLM system prompt: "Write {Harper} or {Nolan} before each speaker's words."
```

### `RimeTTS`

`CredentialMode` is exported from `agora_agent` as the shared credential mode constants for provider integrations.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | BYOK: Yes; Managed: No | `None` | Rime API key |
| `speaker` | `str` | BYOK: Yes; Managed: No | `None` | Speaker ID |
| `model_id` | `str` | Yes | — | Model ID |
| `base_url` | `str` | Managed: Yes; BYOK: No | `None` | WebSocket URL |
| `credential_mode` | `CredentialMode` | No | `None` | Shared credential mode (`"managed"` or `"byok"`); omission uses BYOK validation |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

When `credential_mode` is omitted or set to `"byok"`, provide `key`, `speaker`, and `model_id`:

```python
import os

from agora_agent import RimeTTS

tts = RimeTTS(
    key=os.environ["RIME_API_KEY"],
    speaker="your-speaker-id",
    model_id="mist",
)
```

For Agora-managed credentials, set `credential_mode=CredentialMode.MANAGED` and provide `base_url` and `model_id`:

```python
from agora_agent import CredentialMode, RimeTTS

tts = RimeTTS(
    credential_mode=CredentialMode.MANAGED,
    base_url="wss://your-rime-endpoint.example.com",
    model_id="mist",
)
```

AgentKit serializes `credential_mode` at the top level of the Rime TTS configuration, alongside `vendor` and `params`. It omits the field when the option is not provided, preserving the existing BYOK request shape.

### `FishAudioTTS`

Set `credential_mode=CredentialMode.MANAGED` to use Agora-managed credentials without an API key.
Omitting the mode retains BYOK behavior. An explicit mode is serialized as top-level `tts.credential_mode`; an empty or omitted API key is excluded from `tts.params`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `credential_mode` | `Literal["managed", "byok"]` | No | `None` | Defaults to BYOK when omitted |
| `key` | `str` | BYOK only | `None` | Fish Audio API key; optional in managed mode |
| `reference_id` | `str` | Yes | — | Reference ID |
| `backend` | `str` | Yes | — | Backend model version |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `MiniMaxTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | BYOK only | `None` | MiniMax API key. Optional for supported Agora-managed MiniMax models |
| `group_id` | `str` | BYOK only | `None` | MiniMax group ID |
| `model` | `str` | Yes | — | Model name (e.g., `speech-02-turbo`) |
| `voice_id` | `str` | Conditional | `None` | Voice style identifier. Exactly one of `voice_id` or `timber_weights` is required. |
| `timber_weights` | `List[Dict[str, Any]]` | Conditional | `None` | Voice mixing configuration. Exactly one of `voice_id` or `timber_weights` is required. |
| `speed` | `float` | No | `None` | Speaking speed |
| `vol` | `float` | No | `None` | Volume gain |
| `pitch` | `float` | No | `None` | Pitch adjustment |
| `emotion` | `str` | No | `None` | Emotion style |
| `latex_read` | `bool` | No | `None` | Whether to read LaTeX expressions |
| `english_normalization` | `bool` | No | `None` | Whether to normalize English text |
| `sample_rate` | `int` | No | `None` | Output sample rate in Hz. Serialized as `params.audio_setting.sample_rate`. |
| `pronunciation_dict` | `Dict[str, Any]` | No | `None` | Pronunciation replacement dictionary |
| `language_boost` | `str` | No | `None` | Language boost strategy |
| `url` | `str` | No | `None` | Optional endpoint override |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

`key` and `group_id` are required together for BYOK. `url` is optional. In both BYOK and managed modes, exactly one of `voice_id` or `timber_weights` must be provided. Without `key`, `model` must be one of the supported Agora-managed MiniMax models.

### `SonioxTTS`

Global streaming TTS helper (`vendor: "soniox"`). Only `api_key` is required. Optional fields are `base_url`, `model`, `language`, `voice`, `sample_rate`, `speed` (0.7–1.3), `reduce_silence`, `return_timestamps`, `client_reference_id`, `dump`, `skip_patterns`, and `additional_params`. Named options override matching additional parameters. Omitted values remain with the provider's defaults.

<!-- snippet: executable -->
```python
from agora_agent import SonioxTTS

tts = SonioxTTS(api_key='your-soniox-key')
```

### `SpekoTTS`

Speko TTS sends `vendor="speko"`. Provide an `api_key` and a `sample_rate` in Hz. Optional `skip_patterns` goes on the `tts` object, and `additional_params` goes under `tts.params`. The explicit key and rate override matching entries in `additional_params`.

<!-- snippet: executable -->
```python
from agora_agent import SpekoTTS

tts = SpekoTTS(api_key="your-speko-key", sample_rate=24000)
```

### `MistralTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Mistral API key |
| `model` | `str` | No | `None` | Mistral TTS model name (e.g., `voxtral-mini-tts-2603`) |
| `voice` | `str` | No | `None` | Mistral voice identifier |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Mistral TTS parameters, flattened into `params` |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `TypecastTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Typecast API key |
| `voice_id` | `str` | Yes | — | Typecast voice identifier |
| `model` | `str` | Yes | — | Typecast TTS model name, for example `ssfm-v30` |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Typecast parameters, flattened into `params` |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `MurfTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Murf API key |
| `voice_id` | `str` | No | `None` | Voice ID (e.g., `Ariana`, `Natalie`) |
| `base_url` | `str` | No | `None` | WebSocket endpoint |
| `locale` | `str` | No | `None` | Voice locale |
| `rate` | `float` | No | `None` | Speech rate |
| `pitch` | `float` | No | `None` | Pitch adjustment |
| `model` | `str` | No | `None` | TTS model |
| `sample_rate` | `int` | No | `None` | Audio sample rate |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `SarvamTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Sarvam API key |
| `speaker` | `str` | Yes | — | Speaker name |
| `target_language_code` | `str` | Yes | — | Target language code |
| `pitch` | `float` | No | `None` | Pitch adjustment |
| `pace` | `float` | No | `None` | Speed of speech |
| `loudness` | `float` | No | `None` | Volume level |
| `speech_sample_rate` | `int` | No | `None` | Output speech sample rate in Hz |
| `enable_preprocessing` | `bool` | No | `None` | Normalize English words and numeric entities before synthesis |
| `model` | `str` | No | `None` | Sarvam TTS model; defaults to `bulbul:v3` |
| `sample_rate` | `int` | No | `None` | Deprecated alias for `speech_sample_rate` |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Sarvam TTS parameters, flattened into `params` |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `SmallestAITTS`

Global-only Smallest AI text-to-speech provider (`tts.vendor: "smallestai"`).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Smallest AI API key |
| `url` | `str` | No | `None` | Streaming HTTP endpoint |
| `model` | `str` | No | `None` | TTS model name |
| `voice_id` | `str` | No | `None` | Voice identifier |
| `sample_rate` | `int` | No | `None` | Output audio sample rate in Hz |
| `speed` | `float` | No | `None` | Speech rate multiplier |
| `language` | `str` | No | `None` | Synthesis language code |
| `number_pronunciation_language` | `str` | No | `None` | Language used to pronounce numbers |
| `math_notation` | `bool` | No | `None` | Verbalize mathematical notation |
| `pronunciation_dicts` | `List[str]` | No | `None` | Pronunciation dictionaries |
| `session_id` | `str` | No | `None` | Client-provided session identifier |
| `request_id` | `str` | No | `None` | Client-provided request identifier |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Smallest AI parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `GenericTTS`

`GenericTTS` currently supports HTTP and HTTPS endpoints. WebSocket endpoints are rejected until a WebSocket-backed generic TTS implementation is available. AgentKit serializes the current HTTP implementation with the internal vendor value `generic_http`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `url` | `str` | Yes | — | HTTP(S) endpoint of the generic TTS service |
| `headers` | `Dict[str, str]` | No | `None` | Custom headers to include in requests to the generic TTS service |
| `model` | `str` | No | `None` | TTS model name |
| `voice` | `str` | No | `None` | Voice name |
| `api_key` | `str` | No | `None` | API key for the generic TTS service |
| `speed` | `float` | No | `None` | Speech rate |
| `sample_rate` | `int` | No | `None` | Output audio sample rate in Hz |
| `response_format` | `str` | No | `None` | Output audio format; use `pcm` |
| `instruction` | `str` | No | `None` | Additional voice style control instruction |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional generic TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### `XaiTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | xAI API key |
| `language` | `str` | Yes | — | BCP-47 language code for speech synthesis |
| `voice_id` | `str` | No | `None` | xAI voice identifier |
| `sample_rate` | `int` | No | `None` | Audio sample rate in Hz |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional xAI TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

---

## STT Vendors

Use `turn_detection.language` for Agora interaction language; it defaults to `en-US`. Provider-specific language values remain under `asr.params` and may use a different format. If `with_stt()` is omitted, AgentKit defaults to `AresSTT` for global clients and `FengmingSTT` for `Area.CN` clients. AgentKit populates REST `asr.language` from `turn_detection.language`.

### `ElevenLabsSTT`

Global ElevenLabs ASR provider (`asr.vendor: "elevenlabs"`). The explicit key takes precedence over `additional_params["api_key"]`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Non-empty ElevenLabs ASR API key |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional provider parameters |

<!-- snippet: executable -->
```python
from agora_agent import ElevenLabsSTT

stt = ElevenLabsSTT(api_key="your-elevenlabs-key")
```

### `FishAudioSTT`

Global Fish Audio ASR provider (`asr.vendor: "fishaudio"`). The explicit key takes precedence over `additional_params["api_key"]`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Non-empty Fish Audio ASR API key |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional provider parameters |

<!-- snippet: executable -->
```python
from agora_agent import FishAudioSTT

stt = FishAudioSTT(api_key="your-fishaudio-key")
```

### `SpekoSTT`

Speko ASR sends `vendor="speko"` and requires an `api_key`. The explicit key overrides any key in `additional_params`. Set `turn_detection.language` on the agent to choose the ASR language.

<!-- snippet: executable -->
```python
from agora_agent import SpekoSTT

stt = SpekoSTT(api_key="your-speko-key")
```

### `SpeechmaticsSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | `None` | Speechmatics API key |
| `api_key` | `str` | No | `None` | Deprecated alias for `key`; retained for backward compatibility |
| `language` | `str` | Yes | — | Language code (e.g., `en`) |
| `uri` | `str` | No | `None` | Speechmatics streaming WebSocket URL |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

`SpeechmaticsSTT` always serializes its credential as `asr.params.key`. Passing `api_key` emits a `DeprecationWarning` and is normalized to `key`; when both are provided, `key` takes precedence.

### `DeepgramSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | BYOK only | `None` | Deepgram API key. Optional only for Agora-managed `nova-2` and `nova-3`. |
| `model` | `str` | No | `None` | Model (e.g., `nova-2`) |
| `language` | `str` | No | `None` | Language code (e.g., `en-US`) |
| `keyterm` | `str` | No | `None` | Boost specialized terms and brands; serialized as `asr.params.keyterm` |
| `smart_format` | `bool` | No | `None` | Enable smart formatting |
| `punctuation` | `bool` | No | `None` | Enable punctuation |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

For `nova-2` and `nova-3`, omit `api_key` to use Agora-managed credentials. For all other Deepgram models, AgentKit requires `api_key`.

### `MicrosoftSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Azure subscription key |
| `region` | `str` | Yes | — | Azure region (e.g., `eastus`) |
| `language` | `str` | Yes | — | Language code (e.g., `en-US`) |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `OpenAISTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | OpenAI API key |
| `model` | `str` | No | `None` | Model (default: `whisper-1`) |
| `language` | `str` | No | `None` | Language code |
| `prompt` | `str` | No | `None` | Prompt for OpenAI transcription |
| `input_audio_transcription` | `Dict[str, Any]` | No | `None` | OpenAI transcription settings |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `GoogleSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `project_id` | `str` | Yes | — | Google Cloud project ID |
| `location` | `str` | Yes | — | Google Cloud region |
| `adc_credentials_string` | `str` | Yes | — | Google service account credentials JSON string |
| `language` | `str` | Yes | — | Language code (e.g., `en-US`) |
| `model` | `str` | No | `None` | Recognition model |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `GeminiSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Google Gemini API key |
| `model` | `str` | No | `gemini-3.5-transcribe-live` | Gemini transcription model |
| `language` | `str` | No | `None` | Language code for speech recognition. Takes precedence over top-level `asr.language`. |
| `language_hints` | `List[str]` | No | `None` | Candidate transcription languages; `None` is omitted and an empty list is sent explicitly |
| `language_codes` | `List[str]` | No | `None` | Deprecated alias for `language_hints`; ignored when `language_hints` is provided |
| `custom_vocabulary` | `List[str]` | No | `None` | Words and phrases used to bias recognition |
| `word_timestamp` | `bool` | No | `None` | Include word-level timestamps; incompatible with non-empty `custom_vocabulary` and SMART mode |
| `mode` | `GeminiAsrParamsMode` | No | `None` | `SMART` or `VERBATIM`; `None` and an empty value are validated as VERBATIM and omitted from the request |
| `diarization` | `bool` | No | `None` | Include speaker labels; `None` is omitted and treated as false during validation; true is incompatible with SMART mode |
| `sample_rate` | `int` | No | `16000` | Audio sample rate in Hz |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Gemini ASR parameters |

Construction fails when non-empty `custom_vocabulary` is combined with `word_timestamp=True`, or when SMART mode is combined with `word_timestamp=True` or `diarization=True`. `additional_params` remains an unchecked passthrough dictionary.
Existing imports from `agora_agent.agentkit.preview` remain supported and
resolve to the same `GeminiSTT` class.

Set `model` to `gemini-transcribe-1` or `gemini-transcribe-live-1` to route the session to the preview endpoint.
The default `gemini-3.5-transcribe-live` uses the production endpoint.
[Gemini ASR preview models](../guides/preview-endpoint.md#gemini-asr-preview-models)

```python
from agora_agent import GeminiSTT

stt = GeminiSTT(
    api_key="your-google-api-key",
    language_hints=["en-US", "es-ES"],
    custom_vocabulary=["Agora"],
)
```

### `AmazonSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `access_key` | `str` | Yes | — | AWS Access Key ID |
| `secret_key` | `str` | Yes | — | AWS Secret Access Key |
| `region` | `str` | Yes | — | AWS region (e.g., `us-east-1`) |
| `language` | `str` | Yes | — | Amazon `language_code` |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `AssemblyAISTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | AssemblyAI API key |
| `language` | `str` | Yes | — | Language code |
| `ws_url` | `str` | No | `None` | AssemblyAI streaming WebSocket URL |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `AresSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `keywords` | `List[str]` | No | `None` | Hotwords serialized as top-level `asr.keywords` |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters serialized under `asr.params` |

### `SarvamSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Sarvam API key |
| `language` | `str` | Yes | — | Language code (e.g., `en`, `hi`) |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |

### `XaiSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | xAI API key |
| `base_url` | `str` | No | `None` | WebSocket endpoint URL for the xAI streaming STT API |
| `sample_rate` | `int` | No | `None` | Audio sample rate in Hz |
| `language` | `str` | No | `None` | Language code for speech recognition |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional xAI STT parameters |

### `RtzrSTT`

Global-only RTZR speech-to-text provider (`asr.vendor: "rtzr"`).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `client_id` | `str` | Yes | — | RTZR client ID |
| `client_secret` | `str` | Yes | — | RTZR client secret |
| `api_base` | `str` | No | `None` | RTZR API base URL |
| `model_name` | `str` | No | `None` | RTZR recognition model name |
| `language` | `str` | No | `None` | RTZR recognition language code |
| `sample_rate` | `int` | No | `None` | Input audio sample rate in Hz |
| `encoding` | `str` | No | `None` | Input audio encoding |
| `use_itn` | `bool` | No | `None` | Enable inverse text normalization |
| `use_disfluency_filter` | `bool` | No | `None` | Filter disfluencies |
| `use_profanity_filter` | `bool` | No | `None` | Filter profanity |
| `use_punctuation` | `bool` | No | `None` | Add punctuation to recognized text |
| `keywords` | `List[str]` | No | `None` | Keywords that improve recognition accuracy |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional RTZR parameters |

### `SmallestAISTT`

Global-only Smallest AI speech-to-text provider (`asr.vendor: "smallestai"`).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Smallest AI API key |
| `language` | `str` | No | `None` | Recognition language code |
| `url` | `str` | No | `None` | Streaming WebSocket endpoint |
| `sample_rate` | `int` | No | `None` | Input audio sample rate in Hz |
| `encoding` | `str` | No | `None` | Input audio encoding |
| `word_timestamps` | `bool` | No | `None` | Include word timestamps |
| `sentence_timestamps` | `bool` | No | `None` | Include sentence timestamps |
| `diarize` | `bool` | No | `None` | Enable speaker diarization |
| `vad_events` | `bool` | No | `None` | Return voice activity events |
| `endpointing` | `bool` | No | `None` | Enable endpoint detection |
| `eou_timeout_ms` | `int` | No | `None` | End-of-utterance timeout in milliseconds |
| `format` | `bool` | No | `None` | Format the transcript |
| `finalize_on_words` | `bool` | No | `None` | Finalize results based on recognized words |
| `max_words` | `str` | No | `None` | Maximum words per result |
| `punctuate` | `bool` | No | `None` | Add punctuation |
| `capitalize` | `bool` | No | `None` | Capitalize transcript text |
| `itn_normalize` | `bool` | No | `None` | Enable inverse text normalization |
| `full_transcript` | `bool` | No | `None` | Return the full transcript |
| `keywords` | `str` | No | `None` | Comma-separated `keyword:weight` boosts |
| `redact_pii` | `bool` | No | `None` | Redact personally identifiable information |
| `redact_pci` | `bool` | No | `None` | Redact payment-card information |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Smallest AI parameters |

Boolean options are exposed as Python `bool` values and serialized to the API's string representation (`"true"` or `"false"`).

---

## CN Vendors

### CN LLM Vendors

All CN LLM helpers reuse the `OpenAI`-compatible shape and set a different vendor internally.

| Class | Key parameters |
|---|---|
| `AliyunLLM` | `base_url`, `model`, `api_key?`, `system_messages?`, `greeting_message?`, `failure_message?`, `max_history?`, `params?`, `headers?`, `tools?`, `mcp_servers?` |
| `BytedanceLLM` | `base_url`, `model`, `api_key?`, `system_messages?`, `greeting_message?`, `failure_message?`, `max_history?`, `params?`, `headers?`, `tools?`, `mcp_servers?` |
| `DeepSeekLLM` | `base_url`, `model`, `api_key?`, `system_messages?`, `greeting_message?`, `failure_message?`, `max_history?`, `params?`, `headers?`, `tools?`, `mcp_servers?` |
| `TencentLLM` | `base_url`, `model`, `api_key?`, `system_messages?`, `greeting_message?`, `failure_message?`, `max_history?`, `params?`, `headers?`, `tools?`, `mcp_servers?` |

### CN TTS Vendors

CN TTS classes use explicit names when they differ from the global implementations. Use `MiniMaxCNTTS` and `MicrosoftCNTTS` for the CN-specific variants.

All CN TTS vendor classes support `skip_patterns` and `additional_params`.

#### `MiniMaxDuplexTTS`

Import from `agora_agent.cn`. This helper currently has only a CN implementation and emits `vendor: "minimax_duplex"`. `key`, `model`, and `voice_id` are required; it does not infer an Agora-managed MiniMax preset or accept `timber_weights` as a voice replacement.

<!-- snippet: executable -->
```python
from agora_agent.cn import MiniMaxDuplexTTS, StepFunSTT

tts = MiniMaxDuplexTTS(
    key='your-minimax-key',
    model='speech-2.8-turbo',
    voice_id='female-shaonv',
    sample_rate=24000,
    audio_format='pcm',
    channels=1,
)
stt = StepFunSTT(api_key='your-stepfun-key')
```

Voice options `speed`, `vol`, `pitch`, `emotion`, and `latex_read` serialize under `params.voice_setting`, following the existing CN MiniMax helper. `sample_rate`, `audio_format`, and `channels` serialize under `params.audio_setting` (with `audio_format` mapped to `format`).

Other optional fields are `url`, `pronunciation_dict`, `voice_modify` (`pitch`, `intensity`, `timbre`, `sound_effects`), `language_boost`, `text_normalization_mode`, `subtitle_enable`, `subtitle_type`, `continuous_sound`, `session_id`, `skip_patterns`, and `additional_params`. Explicit options override additional parameters and preserve `False` and `0`.

`StepFunSTT` is a CN ASR helper (`vendor: "stepfun"`). It requires `api_key`, accepts `additional_params`, and gets the wire recognition language from the agent's turn detection configuration.

#### `MiniMaxCNTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | No | `None` | MiniMax API key |
| `model` | `str` | Yes | — | MiniMax TTS model |
| `voice_id` | `str` | Conditional | `None` | Voice style identifier. Exactly one of `voice_id` or `timber_weights` is required. |
| `timber_weights` | `List[Dict[str, Any]]` | Conditional | `None` | Timbre mix configuration. Exactly one of `voice_id` or `timber_weights` is required. |
| `speed` | `float` | No | `None` | Speaking speed |
| `vol` | `float` | No | `None` | Volume gain |
| `pitch` | `float` | No | `None` | Pitch adjustment |
| `emotion` | `str` | No | `None` | Emotion style |
| `latex_read` | `bool` | No | `None` | Whether to read LaTeX expressions |
| `english_normalization` | `bool` | No | `None` | Whether to normalize English text |
| `sample_rate` | `int` | No | `None` | Output sample rate in Hz |
| `pronunciation_dict` | `Dict[str, Any]` | No | `None` | Pronunciation replacement dictionary |
| `language_boost` | `str` | No | `None` | Language boost strategy |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional MiniMax TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `TencentTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `app_id` | `str` | Yes | — | Tencent TTS app id |
| `secret_id` | `str` | Yes | — | Tencent TTS secret id |
| `secret_key` | `str` | Yes | — | Tencent TTS secret key |
| `voice_type` | `int` | Yes | — | Tencent TTS voice type |
| `volume` | `int` | No | `None` | Tencent TTS volume |
| `speed` | `int` | No | `None` | Tencent TTS speed |
| `emotion_category` | `str` | No | `None` | Tencent TTS emotion category |
| `emotion_intensity` | `int` | No | `None` | Tencent TTS emotion intensity |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Tencent TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `BytedanceTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `token` | `str` | Yes | — | Bytedance TTS token |
| `app_id` | `str` | Yes | — | Bytedance TTS app id |
| `cluster` | `str` | Yes | — | Bytedance TTS cluster |
| `voice_type` | `str` | Yes | — | Bytedance TTS voice type |
| `speed_ratio` | `float` | No | `None` | Speed ratio |
| `volume_ratio` | `float` | No | `None` | Volume ratio |
| `pitch_ratio` | `float` | No | `None` | Pitch ratio |
| `emotion` | `str` | No | `None` | Emotion |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Bytedance TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `MicrosoftCNTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Microsoft Azure subscription key |
| `region` | `str` | Yes | — | Azure region |
| `voice_name` | `str` | Yes | — | Voice name |
| `sample_rate` | `int` | No | `None` | Sample rate in Hz |
| `speed` | `float` | No | `None` | Speaking rate multiplier |
| `volume` | `float` | No | `None` | Volume |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Microsoft TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `CosyVoiceTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | No | `None` | CosyVoice API key |
| `model` | `str` | No | `None` | CosyVoice model |
| `sample_rate` | `int` | No | `None` | Sample rate in Hz |
| `voice` | `str` | No | `None` | CosyVoice voice |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional CosyVoice TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `BytedanceDuplexTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `app_id` | `str` | Yes | — | Bytedance Duplex TTS app id |
| `token` | `str` | Yes | — | Bytedance Duplex TTS token |
| `speaker` | `str` | Yes | — | Bytedance Duplex TTS speaker |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Bytedance Duplex TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

#### `StepFunTTS`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | No | `None` | StepFun TTS API key |
| `model` | `str` | No | `None` | StepFun TTS model |
| `voice_id` | `str` | No | `None` | StepFun TTS voice id |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional StepFun TTS parameters |
| `skip_patterns` | `List[int]` | No | `None` | Skip patterns |

### CN STT Vendors

#### `QwenSTT`

Mainland China Qwen ASR provider (`asr.vendor: "qwen"`). The explicit key takes precedence over `additional_params["api_key"]`. Set the agent's `turn_detection={"language": "zh-CN"}` for Chinese recognition; AgentKit writes REST `asr.language` from it (default `en-US`).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Non-empty DashScope API key |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Qwen ASR parameters |

<!-- snippet: executable -->
```python
from agora_agent.cn import QwenSTT

stt = QwenSTT(api_key="your-dashscope-key")
```

#### `TencentSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Tencent ASR secret key |
| `app_id` | `str` | Yes | — | Tencent ASR app id |
| `secret` | `str` | Yes | — | Tencent ASR secret |
| `engine_model_type` | `str` | Yes | — | Tencent ASR engine model type |
| `voice_id` | `str` | Yes | — | Tencent ASR voice id |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Tencent ASR parameters |

#### `FengmingSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `keywords` | `List[str]` | No | `None` | Hotwords serialized as top-level `asr.keywords` |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters serialized under `asr.params` |

#### `XfyunSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | No | `None` | Xfyun ASR API key |
| `app_id` | `str` | No | `None` | Xfyun ASR app id |
| `api_secret` | `str` | No | `None` | Xfyun ASR API secret |
| `language` | `str` | No | `None` | Xfyun ASR language |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Xfyun ASR parameters |

#### `XfyunBigModelSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | No | `None` | Xfyun BigModel ASR API key |
| `app_id` | `str` | No | `None` | Xfyun BigModel ASR app id |
| `api_secret` | `str` | No | `None` | Xfyun BigModel ASR API secret |
| `language_name` | `str` | No | `None` | Xfyun BigModel ASR language name |
| `language` | `str` | No | `None` | Xfyun BigModel ASR language |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Xfyun BigModel ASR parameters |

#### `XfyunDialectSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `app_id` | `str` | No | `None` | Xfyun Dialect ASR app id |
| `access_key_id` | `str` | No | `None` | Xfyun Dialect ASR access key id |
| `access_key_secret` | `str` | No | `None` | Xfyun Dialect ASR access key secret |
| `language` | `str` | No | `None` | Xfyun Dialect ASR language |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Xfyun Dialect ASR parameters |

#### `MicrosoftCNSTT`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `key` | `str` | Yes | — | Microsoft Azure subscription key |
| `region` | `str` | Yes | — | Azure region (for example, `chinaeast2`) |
| `language` | `str` | Yes | — | Language code (for example, `zh-CN`) |
| `phrase_list` | `List[str]` | No | `None` | Phrase hints |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Microsoft ASR parameters |

### CN Avatar Vendors

#### `SenseTimeAvatar`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `agora_token` | `str` | No | `None` | RTC token for avatar publisher; generated by AgentSession when omitted |
| `agora_uid` | `str` | Yes | — | Avatar RTC publisher uid |
| `appId` | `str` | No | `None` | SenseTime app id |
| `app_key` | `str` | Yes | — | SenseTime app key |
| `sceneList` | `List[Dict[str, Any]]` | No | `None` | SenseTime scene list |
| `enable` | `bool` | No | `None` | Whether to enable the avatar |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional SenseTime avatar parameters |

#### `SpatiusAvatar`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `spatius_api_key` | `str` | Yes | — | Spatius API key |
| `spatius_app_id` | `str` | Yes | — | Spatius application ID |
| `spatius_avatar_id` | `str` | Yes | — | Spatius avatar ID |
| `agora_uid` | `str` | Yes | — | Agora UID used by the avatar service |
| `agora_token` | `str` | No | `None` | RTC token for avatar publisher; generated by AgentSession when omitted |
| `region` | `str` | No | `None` | Spatius service region, for example `cn-beijing` |
| `sample_rate` | `int` | No | `None` | Optional avatar-declared sample rate; TTS sample rate should match when set |
| `session_expire_minutes` | `int` | No | `None` | Spatius session validity duration in minutes |
| `enable` | `bool` | No | `None` | Whether to enable the avatar |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional Spatius avatar parameters |

## MLLM Vendors

### `OpenAIRealtime`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | OpenAI API key |
| `model` | `str` | No | `None` | Model (e.g., `gpt-4o-realtime-preview`) |
| `url` | `str` | No | `wss://api.openai.com/v1/realtime` | OpenAI Realtime WebSocket URL |

| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `params` | `Dict[str, Any]` | No | `None` | Additional parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | MLLM turn detection configuration; overrides top-level `turn_detection` |

### Inline REST LLM tools

`LlmConfig.tools` accepts a list of dictionaries for synchronous pass-through REST tools, using the same public shape as `mcp_servers`. This is the inline equivalent of `mcp_servers`, and it requires `advanced_features.enable_tools=True` to execute. Enable it explicitly with `Agent.with_tools()`.

Each tool requires `function.name`, an object-shaped `function.parameters`, `server.method` (`GET` or `POST`), and `server.url`.

```python
from agora_agent import Agent, OpenAI

llm = OpenAI(
    api_key='your-openai-key',
    base_url='https://api.openai.com/v1/chat/completions',
    model='gpt-4o-mini',
    tools=[{
        'type': 'function',
        'function': {
            'name': 'lookup_order',
            'description': 'Look up an order by ID.',
            'parameters': {
                'type': 'object',
                'properties': {'order_id': {'type': 'string'}},
                'required': ['order_id'],
            },
        },
        'server': {
            'method': 'GET',
            'url': 'https://api.example.com/orders/{{args.order_id}}',
        },
    }],
)
agent = Agent(client=client).with_llm(llm).with_tools()
```

`server.body` is only valid for `POST`. Template values may use `{{args.name}}` in URLs and bodies, and `{{template_variables.name}}` or `{{tool_call_id}}` in URLs, headers, and bodies. `execution.mode` currently supports only `sync`; `timeout_ms` must be between `1000` and `100000`.

The same `tools` and `mcp_servers` fields are available on all AgentKit MLLM vendors. They serialize at the top level of `mllm`, not inside `mllm.params`. Use `LlmToolConfig` and `McpServerConfig` for typed configuration; dictionaries remain supported for backward compatibility. MCP transport defaults to `streamable_http` when omitted. Tool execution still requires `Agent.with_tools()`.
### OpenAIGPTLive

GPT Live v3 uses `mllm.vendor: "openai_gpt_live"`, model `gpt-live-1`, and `wss://api.openai.com/v1/live/sessions`. Sessions use the production gateway. The historical import from `agora_agent.agentkit.preview` remains a compatibility alias.

The SDK omits `params.alpha_selector` by default. Set `alpha_selector` only when a future preview contract requires an `OpenAI-Alpha` selector. Other tuning defaults remain owned by the provider. Explicit options override entries in `params`. Zero and false values are preserved.

| Option | Type | Wire parameter / behavior |
|---|---|---|
| `api_key` | string, required | `mllm.api_key` |
| `url` | string | `mllm.url`; overrides base/path. Only the legacy `/v1/live` route on OpenAI's host is rewritten to `/v1/live/sessions`. Custom endpoints are preserved. |
| `model` | `str` | `params.model`. Defaults to gpt-live-1. |
| `voice` | `str` | `params.voice`. Output voice; provider default marin. Custom voice objects require PR #1522; use params after rollout. |
| `prompt` | `str` | `params.prompt`. Session instructions. |
| `base_url` | `str` | `params.base_url`. Host when url is omitted; default wss://api.openai.com. |
| `path` | `str` | `params.path`. WebSocket path; default /v1/live/sessions. |
| `alpha_selector` | `str` | Optional `params.alpha_selector` for preview contracts; omitted by default. |
| `headers` | `str` | `params.headers`. Extra provider request headers as a JSON string; protocol headers win. |
| `output_idle_end_ms` | `int` | `params.output_idle_end_ms`. Assistant silence boundary in ms; provider default 600. Zero disables inference. |
| `input_idle_end_ms` | `int` | `params.input_idle_end_ms`. Caller silence boundary in ms; provider default 1500. |
| `output_silence_peak` | `int` | `params.output_silence_peak`. Speech amplitude threshold on the 16-bit scale; provider default 50. |
| `output_sample_rate` | `int` | `params.output_sample_rate`. Graph PCM sample rate; provider default 24000. |
| `output_buffer_ms` | `int` | `params.output_buffer_ms`. Initial audio cushion; provider default 0. Negative disables pacing. |
| `input_batch_ms` | `int` | `params.input_batch_ms`. Mic append batching in ms. Join default 0; extension class default 100. |
| `tool_enabled` | `bool` | `params.tool_enabled`. Advertise graph tools; provider default false. Does not control delegate built-ins. |
| `delegation` | `Literal["client", "responses"]` | `params.delegation`. Tool delegation mode; provider default responses. Fixed for the session. |
| `responses_model` | `str` | `params.responses_model`. Tool delegate model; provider default gpt-5.6-sol. |
| `interrupt_on_user_turn` | `bool` | `params.interrupt_on_user_turn`. Interrupt playback on caller speech; provider default false. |
| `session_params` | `Dict[str, Any]` | `params.session_params`. Unmodelled v3 session fields. Cannot override model, delegation, audio, instructions or input. |
| `instructions` | string | Compatibility alias for `prompt`; explicit prompt wins. |
| `greeting` | string | `mllm.greeting_message`; v3 may reword this request. |
| `messages` | list | `mllm.messages`; prior conversation seeded by Agora. |
| `mcp_servers` | list | `mllm.mcp_servers`; MCP servers exposed to GPT Live. Requires `Agent.with_tools()`. |
| `tools` | list | `mllm.tools`; inline REST tools exposed to GPT Live. Requires `Agent.with_tools()`. |
| `failure_message` | string | `mllm.failure_message` |
| `input_modalities / output_modalities` | string lists | Agora outer `mllm.input_modalities` / `mllm.output_modalities` |
| `params` | object | Additional snake_case provider parameters. |
| `turn_detection` | object | Unsupported in v3; ignored with a warning. |
| `input_audio_transcription` | object | Legacy Realtime option; rejected for GPT Live v3. |

Backend PR #1522 is not assumed to be deployed, so custom voice objects, `responses_params`, and first-class `context_management` have no typed options. After rollout, opt in through raw `params`; before rollout, use `params.session_params.context_management` for context management. Leaving context management unset preserves the provider default.

For complete examples and main-body settings, see [GPT Live v3](../guides/openai-gpt-live-v3.md).

### `FishAudioRealtime`

Fish Audio Realtime-1 Mini (preview). Speaks the OpenAI Realtime protocol and sends `mllm.vendor: "openai"`, so `to_config()` equals `OpenAIRealtime` with the Fish URL and model. Sessions route to the preview endpoint with `agora-feature: fish-audio`; see [Preview endpoint](../guides/preview-endpoint.md).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Fish Audio API key |
| `voice` | `str` | Yes | — | Fish voice ID (non-empty) |
| `model` | `str` | No | `realtime-1-mini` | Model (`FishAudioRealtimeModels.MINI`) |
| `url` | `str` | No | `wss://api.fish.audio/v1/realtime` | WebSocket URL (`FISH_AUDIO_REALTIME_URL`) |
| `instructions` | `str` | No | `None` | System instructions |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` / `output_modalities` | `List[str]` | No | `None` | Modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `params` | `Dict[str, Any]` | No | `None` | Additional parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | MLLM turn detection configuration |
| `tools` / `mcp_servers` | `List` | No | `None` | Tools and MCP servers |

```python
from agora_agent import FishAudioRealtime

mllm = FishAudioRealtime(api_key="your-fish-key", voice="your-fish-voice-id")
```

### `SonioxOmnio`

Soniox Omnio speech-to-speech model. Sends `mllm.vendor: "soniox"`. Soniox Omnio is served through Agora's preview endpoint, so sessions route there with `agora-feature: avatar-actions`; see [Preview endpoint](../guides/preview-endpoint.md#soniox-omnio). Omnio decides end of turn itself, so there is no `turn_detection` or `input_audio_transcription` option, and both are rejected inside `params` too.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Soniox API key (not empty or whitespace-only) |
| `voice` | `str` | No | `Emma` | Voice (`mllm.params.voice`); empty uses the default |
| `model` | `str` | No | `omnio-v1` | Model (`SonioxOmnioModels.V1`); empty uses the default |
| `url` | `str` | No | `wss://interactions-rt.soniox.com/v1/interactions-websocket` | WebSocket URL (`SONIOX_OMNIO_URL`); empty uses the default |
| `instructions` | `str` | No | `None` | System prompt (optional), sent as the first `system` entry in `mllm.messages` |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `single_language` | `bool` | No | `None` | Keep the whole call in the initial language |
| `initial_language` | `str` | No | `None` | Initial language code, for example `"en"` |
| `language_hints` | `List[str]` | No | `None` | Expected language codes |
| `speed` | `float` | No | `None` | Speech speed, `0.7` to `1.3`; Soniox rejects other values (no SDK-side check) |
| `params` | `Dict[str, Any]` | No | `None` | Extra `mllm.params` fields, sent unchanged; typed options win |
| `tools` / `mcp_servers` | `List` | No | `None` | Tools and MCP servers |

```python
from agora_agent import SonioxOmnio

mllm = SonioxOmnio(api_key="your-soniox-key", instructions="You are Emma, a friendly assistant.")
```

Other Soniox Omnio session fields, for example `timezone`, `recognition_context`, `max_duration_ms`, and `voice_isolation_enabled`, can be set through `params`. Soniox ignores fields it doesn't recognise, so check the spelling against the [Soniox Omnio configuration reference](https://docs.soniox.com/omnio/configuration).

### `RimePrism`

Rime Prism speech-to-speech model. Sends `mllm.vendor: "rime"`. Rime Prism is served through Agora's preview endpoint, so sessions route there with `agora-feature: avatar-actions`; see [Preview endpoint](../guides/preview-endpoint.md#rime-prism). `RimeTTS` sessions are not affected.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Rime API key (not empty or whitespace-only); sent as `mllm.api_key` |
| `url` | `str` | No | `wss://prism.api.rime.ai/v1/realtime` | WebSocket URL (`RIME_PRISM_URL`); empty uses the default |
| `voice` | `str` | No | `aurora` | Voice (`mllm.params.voice`). Defaults to `aurora` when neither `voice` nor `params["voice"]` is set |
| `instructions` | `str` | No | `None` | System prompt, sent as the first `system` entry in `mllm.messages` |
| `messages` | `List[Dict]` | No | `None` | Conversation messages, appended after `instructions`; omitted when empty |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `turn_detection` | `dict` | No | `{"mode": "server_vad"}` | Turn detection sent as `mllm.turn_detection`. `mllm_direct_audio` needs `server_vad` |
| `params` | `Dict[str, Any]` | No | `None` | Extra Prism session fields merged into `mllm.params`; typed options win |
| `tools` / `mcp_servers` | `List` | No | `None` | Tools and MCP servers |

Prism waits for the caller to finish speaking. Backchannels such as "mm-hm" don't cut its reply; an explicit interruption such as "wait, stop" does.

Set the session parameter `mllm_direct_audio` to send caller audio straight to Prism, which cuts the time from end of speech to first audio to about 0.35 to 0.5 s (about 0.75 to 1.4 s without it). It only applies with `turn_detection` mode `server_vad`, mono audio, SAL off, and no SIP, and it is fixed when the agent starts; an update can't change it. The SDK never sets it for you.

```python
from agora_agent import Agent, RimePrism
from agora_agent.agentkit import AdvancedFeatures

mllm = RimePrism(api_key="your-rime-key", instructions="You are Emma, a friendly assistant.")

session = (
    Agent(client)
    .with_advanced_features(AdvancedFeatures(enable_rtm=True))
    .with_parameters({"mllm_direct_audio": True})
    .with_mllm(mllm)
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
```

### `AzureOpenAIRealtime`

Global Azure OpenAI Realtime vendor (`mllm.vendor`: `"azure"`).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Azure OpenAI API key |
| `url` | `str` | Yes | — | Azure OpenAI Realtime WebSocket URL |
| `model` | `str` | No | `None` | Model or deployment name |
| `voice` | `str` | No | `None` | Voice identifier |
| `instructions` | `str` | No | `None` | System instructions |
| `input_audio_transcription` | `Dict[str, Any]` | No | `None` | Audio transcription settings |
| `max_history` | `int` | No | `None` | Number of conversation history messages to cache; Azure-only MLLM field |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `params` | `Dict[str, Any]` | No | `None` | Additional Azure OpenAI parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | Yes | — | Required MLLM turn detection configuration; overrides top-level `turn_detection` |

### `QwenOmni`

CN Alibaba Cloud Qwen Omni Realtime vendor (`mllm.vendor`: `"qwen_omni"`). Import it with `from agora_agent.cn import QwenOmni`.

`QwenOmni` accepts both `tools` and `mcp_servers`. Both fields serialize at the top level of `mllm`; typed `LlmToolConfig`/`McpServerConfig` values and dictionaries are supported. Enable execution with `Agent.with_tools()`.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Alibaba Cloud Model Studio API key |
| `url` | `str` | Yes | — | Qwen Omni Realtime WebSocket URL |
| `model` | `str` | No | `None` | Qwen Omni Realtime model name |
| `voice` | `str` | No | `None` | Voice identifier |
| `instructions` | `str` | No | `None` | System instructions |
| `input_audio_transcription` | `Dict[str, Any]` | No | `None` | Audio transcription settings |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `params` | `Dict[str, Any]` | No | `None` | Additional Qwen Omni parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | MLLM turn detection configuration; overrides top-level `turn_detection` |

### `GeminiLive`

`GeminiLive` supports existing Gemini Live models and both public Gemini 3.8 voice models on the production gateway. Preview-era imports remain available as compatibility aliases.

The Gemini Live preview models (`gemini-4-live`, `gemini-4-live-translate`, `models/gemini-live-1`) use the same class and request body, but the model name routes the session to the preview endpoint with `agora-feature: gemini`. Gemini Live Duplex 1 uses [`GeminiLiveDuplex`](#geminilive-duplex) instead. See [Gemini Live preview models](../guides/preview-endpoint.md#gemini-live-preview-models).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Google Gemini API key |
| `model` | `str` | No | `models/gemini-3.8-live` | Gemini Live model name |
| `thinking_level` | `str` | No | `None` | `low`, `medium`, or `high`, sent as `mllm.params.thinking_level`; only for 3.8 Extended Thinking and the `gemini-4-live` and `models/gemini-live-1` preview models, omitted when unset |
| `language_codes` | `List[str]` | No | `None` | 3.8 language codes in `mllm.params.language_codes` |
| `translate_to` | `str` | No | `None` | Target language code, sent as `mllm.params.translate_to`; used by the `gemini-4-live-translate` preview translation model |
| `echo_target_language` | `bool` | No | `None` | Sent as `mllm.params.echo_target_language` |
| `url` | `str` | No | `None` | Custom endpoint; 3.8 defaults to the Gemini Developer API host |
| `instructions` | `str` | No | `None` | System instructions |
| `voice` | `str` | No | `None` | Voice name |
| `greeting_message` | `str` | No | `None` | Greeting message; sent as `mllm.greeting` for 3.8 models |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | MLLM turn detection configuration; overrides top-level `turn_detection` |

### `GeminiLiveDuplex`

Gemini Live Duplex 1 preview full-duplex voice model. It only works with the Interactions API, so it has its own class instead of running on `GeminiLive`; `GeminiLive(model="models/gemini-live-duplex-1")` raises an error pointing here. Sends `mllm.vendor: "gemini_duplex"`, and any session with that vendor routes to the preview endpoint with `agora-feature: gemini`. See [Gemini Live Duplex 1](../guides/preview-endpoint.md#gemini-live-duplex-1).

Limits: English (en-US) only, server VAD only, no conversation history or text input, prebuilt voices only.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Google API key |
| `model` | `str` | No | `models/gemini-live-duplex-1` | Model (`GeminiLiveDuplexModels.LIVE_DUPLEX_1`) |
| `url` | `str` | No | `wss://generativelanguage.googleapis.com/v1beta/interactions/live` | Interactions live WebSocket URL (`GEMINI_LIVE_DUPLEX_URL`); empty uses the default |
| `voice` | `str` | No | `None` | Prebuilt voice, sent as `mllm.params.voice` |
| `language` | `str` | No | `None` | Language code, sent as `mllm.params.language`; the preview supports `en-US` only |
| `instructions` | `str` | No | `None` | System instructions, sent as `mllm.params.instructions` |
| `thinking_level` | `str` | No | `None` | `low`, `medium`, or `high`, sent as `mllm.params.thinking_level`; omitted when unset |
| `google_search` | `bool` | No | `None` | Sent as `mllm.params.google_search`; omitted when unset |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional `mllm.params` |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | Always sent as `server_vad`; any other mode is rejected |

### `VertexAI`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `model` | `str` | Yes | — | Model name (e.g., `gemini-2.0-flash-exp`) |
| `project_id` | `str` | Yes | — | Google Cloud project ID |
| `location` | `str` | Yes | — | Google Cloud location (e.g., `us-central1`) |
| `adc_credentials_string` | `str` | Yes | — | Application Default Credentials JSON string |
| `instructions` | `str` | No | `None` | System instructions |
| `voice` | `str` | No | `None` | Voice name (e.g., `Aoede`, `Charon`) |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `additional_params` | `Dict[str, Any]` | No | `None` | Additional parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | MLLM turn detection configuration; overrides top-level `turn_detection` |

### `XaiGrok`

xAI Grok MLLM vendor (`mllm.vendor`: `"xai"`). Matches the [xAI Grok](https://docs.agora.io/en/conversational-ai/models/mllm/xai) product docs.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | xAI API key |
| `url` | `str` | No | `wss://api.x.ai/v1/realtime` | xAI realtime WebSocket URL |
| `voice` | `str` | No | `None` | Voice identifier, for example `eve` or `rex` |
| `language` | `str` | No | `None` | Language code, for example `en` |
| `sample_rate` | `int` | No | `None` | Audio sample rate in Hz |
| `greeting_message` | `str` | No | `None` | Greeting message |
| `failure_message` | `str` | No | `None` | Message played when the model call fails |
| `input_modalities` | `List[str]` | No | `None` | Input modalities |
| `output_modalities` | `List[str]` | No | `None` | Output modalities |
| `messages` | `List[Dict]` | No | `None` | Conversation messages |
| `params` | `Dict[str, Any]` | No | `None` | Additional xAI parameters |
| `turn_detection` | `MllmTurnDetectionConfig` | No | `None` | Supports `agora_vad` and `server_vad` for xAI |

---

## Avatar Vendors

Avatar vendors are currently supported only with the cascading ASR + LLM + TTS pipeline.

### `HeyGenAvatar`

Required TTS sample rate: **24000 Hz**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | HeyGen API key |
| `quality` | `str` | Yes | — | Avatar quality: `low`, `medium`, or `high` |
| `agora_uid` | `str` | Yes | — | Agora UID for avatar video stream |
| `agora_token` | `str` | No | `None` | Avatar token. When omitted, `AgentSession.start()` generates one for `agora_uid` using the same token path as the agent. |
| `avatar_id` | `str` | No | `None` | HeyGen avatar ID |
| `enable` | `bool` | No | `True` | Enable or disable the avatar |
| `disable_idle_timeout` | `bool` | No | `None` | Disable the idle timeout |
| `activity_idle_timeout` | `int` | No | `None` | Idle timeout in seconds (default: 120) |

### `AkoolAvatar`

Required TTS sample rate: **16000 Hz**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Akool API key |
| `avatar_id` | `str` | No | `None` | Avatar ID |

### `LiveAvatarAvatar`

Required TTS sample rate: **24000 Hz**

Same options as `HeyGenAvatar`, but serializes `vendor: "liveavatar"`. `agora_token` is optional and generated by `AgentSession.start()` when omitted.

### `AnamAvatar`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Anam API key |
| `avatar_id` | `str` | Yes | — | Anam avatar ID |
| `avatar_model` | `str` | No | `None` | Anam model, such as `cara_mk4` for Cara 4 portrait mode |
| `video_width` | `int` | No | `None` | Output width in pixels; set together with `video_height` |
| `video_height` | `int` | No | `None` | Output height in pixels; set together with `video_width` |
| `enable` | `bool` | No | `True` | Enable or disable the avatar |

### `GenericAvatar`

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `api_key` | `str` | Yes | — | Generic avatar provider API key |
| `agora_uid` | `str` | Yes | — | Avatar RTC UID. Must differ from the agent UID. |
| `api_base_url` | `str` | Yes | — | Avatar provider API base URL |
| `avatar_id` | `str` | Yes | — | Avatar ID |
| `agora_token` | `str` | No | `None` | Optional avatar token. Generated by `AgentSession.start()` when omitted. |
| `agora_appid` | `str` | No | `None` | Optional; filled from the session App ID when omitted. |
| `agora_channel` | `str` | No | `None` | Optional; filled from the session channel when omitted. |
| `enable` | `bool` | No | `True` | Enable or disable the avatar |

Avatar tokens are separate from the agent join token but generated with the same `generate_convo_ai_token` path, using the avatar's `agora_uid` as `uid`.

### `Tavus`, `Protoface`, and `LemonSlice`

`Tavus`, `Protoface`, and `LemonSlice` are provider wrappers around `GenericAvatar`,
exported from `agora_agent`, `agora_agent.agentkit`, and `agora_agent.agentkit.vendors`.
All serialize with `vendor="generic"` and retain generic session enrichment and token
handling. Explicit `api_base_url` overrides are supported; `GenericAvatar` still requires it.

| Provider | Default `api_base_url` | `avatar_id` |
|---|---|---|
| `Tavus` | `https://tavusapi.com/v2/conversations/agora` | Required |
| `Protoface` | `https://api.protoface.com/v1/agora` | Required |
| `LemonSlice` | `https://lemonslice.com/api/liveai/agora` | Defaults to `lemonslice` |

LemonSlice requires exactly one nonempty string selector: `agent_id`, `agent_image_url`,
or `agent_image_base64`. These optional typed fields serialize directly as snake_case
keys in `avatar.params`. Selectors may also be supplied through `additional_params`;
provided typed values override matching additional params before validation. Malformed
alternative selectors (including whitespace and nonstrings) and multiple selectors are rejected.
`aspect_ratio` accepts only `2x3`, `9x16`, or `1x1`; omitted values stay off the wire
and use the provider default `2x3`. Options and caller maps are not mutated.
LemonSlice recommends the fixed `avatar_id="lemonslice"`; explicit overrides remain
supported for backwards compatibility. Branded providers are no longer exact aliases,
and LemonSlice selector validation is now mandatory.
