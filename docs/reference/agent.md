---
sidebar_position: 2
title: Agent
description: Full API reference for the Python Agent builder class.
---

# Agent Reference

**Import:** `from agora_agent import Agent, CNAgent, GlobalAgent`

Bind the client on every `Agent` builder via `Agent(client=client, ...)`, then pass vendor classes directly. The bound client sets the API routing region and provides area-specific IDE hints via `CNAgent` / `GlobalAgent`:
it also selects the default ASR vendor when `with_stt()` is omitted (`Fengming` for `Area.CN`, otherwise `Ares`).

> **`client` is required.** `create_session()` and `create_async_session()` raise `ValueError` if no client was bound on the agent.

<!-- snippet: fragment -->
```python
from agora_agent import Agent, Agora, Area

client = Agora(area=Area.US, app_id="...", app_certificate="...")
agent = Agent(client=client)
```

## Constructor

<!-- snippet: fragment -->
```python
Agent(
    client: Agora | AsyncAgora,
    instructions: Optional[str] = None,
    turn_detection: Optional[TurnDetectionConfig] = None,
    *,
    sal: Optional[SalConfig] = None,
    greeting: Optional[str] = None,
    filler_words: Optional[FillerWordsConfig] = None,
    pipeline_id: Optional[str] = None,
)
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `client` | `Agora` / `AsyncAgora` | — | **Required.** Authenticated client used by `create_session()` and `create_async_session()` |
| `instructions` | `Optional[str]` | `None` | Set the agent’s behavioral instructions. |
| `turn_detection` | `Optional[TurnDetectionConfig]` | `None` | Interaction language and turn detection configuration |
| `sal` | `Optional[SalConfig]` | `None` | Not supported on v3 sessions |
| `greeting` | `Optional[str]` | `None` | Text spoken when a participant joins. |
| `filler_words` | `Optional[FillerWordsConfig]` | `None` | Filler words while waiting for LLM |
| `pipeline_id` | `Optional[str]` | `None` | Not supported on v3 sessions |

v3 sessions don't support `pipeline_id`. Starting or saving an agent that sets it fails.


## Builder Methods

All builder methods return a new `Agent` instance (immutable pattern).

### `with_llm(vendor: BaseLLM) -> Agent`

Set the LLM vendor for cascading flow.

<!-- snippet: fragment -->
```python
from agora_agent import Agora, Area, Agent, OpenAI
client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')
agent = Agent(client=client).with_llm(OpenAI(model='gpt-4o-mini'))
```

### `with_tts(vendor: BaseTTS) -> Agent`

Set the TTS vendor. Records the vendor's `sample_rate` for avatar validation.

<!-- snippet: fragment -->
```python
from agora_agent import Agora, Area, Agent, ElevenLabsTTS
client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')
agent = Agent(client=client).with_tts(ElevenLabsTTS(key='your-key', model_id='eleven_flash_v2_5', voice_id='your-voice-id', base_url='wss://api.elevenlabs.io/v1'))
```

### `with_stt(vendor: BaseSTT) -> Agent`

Set the STT (ASR) vendor.

<!-- snippet: fragment -->
```python
from agora_agent import Agora, Area, Agent, DeepgramSTT
client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')
agent = Agent(client=client).with_stt(DeepgramSTT(api_key='your-key', language='en-US'))
```

### `with_mllm(vendor: BaseMLLM) -> Agent`

Set the MLLM vendor for multimodal flow. Calling `with_mllm()` automatically sets `mllm.enable = True`. MLLM sessions do not require TTS, STT, or LLM vendors.

<!-- snippet: fragment -->
```python
from agora_agent import Agent, Agora, Area, OpenAIRealtime

client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')
agent = Agent(client=client).with_mllm(OpenAIRealtime(api_key='your-key'))
```

### `with_avatar(vendor: BaseAvatar) -> Agent`

Set the avatar vendor for the cascading ASR + LLM + TTS pipeline. Avatars are not supported when MLLM is enabled — combining `with_mllm()` and an enabled `with_avatar()` is rejected at `to_properties()` and `AgentSession.start()`. A disabled avatar (`enable=False`) is allowed alongside MLLM.

Raises `ValueError` if the TTS sample rate does not match the avatar's `required_sample_rate`.

<!-- snippet: fragment -->
```python
from agora_agent import HeyGenAvatar
agent = agent.with_avatar(HeyGenAvatar(api_key='your-key', quality='medium', agora_uid='2'))
```

**Raises:** `ValueError` — `"Avatar requires TTS sample rate of {required} Hz, but TTS is configured with {actual} Hz. Please update your TTS sample_rate to {required}."`

### `with_silence(config: SilenceConfig)`

Return a new agent that prompts the participant after 0–60,000 ms of silence. Use `speak` for fixed text or `think` for an instruction to the model.

### `with_turn_detection(config: TurnDetectionConfig) -> Agent`

Override cascading-flow turn detection settings. Use `language` for the Agora interaction language, `start_of_speech` and `end_of_speech` for SOS/EOS detection, the nested `interruption` field for interruption behavior, and MLLM vendor `turn_detection` for MLLM turn detection.

Pause-state detection is configured under semantic end-of-speech:

```python
agent = agent.with_turn_detection({
    "end_of_speech": {"type": "semantic", "pause_state_enabled": True},
})
```

### `with_instructions(instructions: str) -> Agent`

Set the agent’s behavioral instructions.

### `with_messages(messages: list[AgentMessage]) -> Agent`

Return a new agent with the entire initial conversation history replaced. Each message has a `user` or `assistant` role and string content. The builder copies the input and preserves its order. Pass an empty list to clear the history. Instructions and running sessions stay unchanged.

For example, `agent.with_messages([{"role": "user", "content": "I need help."}])` starts the history with one user message.

### `with_greeting(text: str, *, on=None, delay_ms=None) -> Agent`

Sets the agent greeting. Choose `each_join` (default) or `first_join` and an optional delay of 0–5000 milliseconds.

### `with_sal(config: SalConfig) -> Agent`

Set SAL (Selective Attention Locking) configuration. v3 sessions don't support it, so starting or saving an agent that sets it fails.

### `with_filler_words(filler_words: FillerWordsConfig) -> Agent`

Configure [filler words](../guides/agent-builder-features.md#filler-words) to play while waiting for the LLM. A supplied trigger defaults to `fixed_time`. Generated content uses the agent’s LLM and requires instructions.

<a id="save-configurations-preview-checkout"></a>

## Save configurations

`with_variable(name, definition=None, **fields)` returns a new builder with a typed variable definition. `save(name=None, agent_id=None)` stores the configuration with an `Agora` client; `await save_async(...)` does so with `AsyncAgora`. These arguments are keyword-only. After saving, use `saved.update(config)` to reuse its ID/name with a fresh ETag; an advanced `agent_id` argument is also supported. Updates require the same bound client object.

The returned `SavedAgent` / `AsyncSavedAgent` supports loading, `update(config)`, deletion, number assignment/unassignment, and `list_numbers()` project-page scans. Saving does not start a session. See the [v3 workflow guide](../guides/v3-api-preview.md) and [complete reference](./v3.md) for strict mapping, language precedence, secrets, pagination, conflicts and limits.

## `create_session()`

<!-- snippet: fragment -->
```python
create_session(
    channel: str,
    agent_uid: Optional[str] = None,
    remote_uids: Optional[List[str]] = None,
    name: Optional[str] = None,
    token: Optional[str] = None,
    idle_timeout: Optional[int] = None,
    debug: Optional[bool] = None,
    warn: Optional[Callable[[str], None]] = None,
    max_duration: Optional[float] = None,
    labels: Optional[Dict[str, str]] = None,
    values: Optional[Dict[str, Union[str, int, float, bool]]] = None,
    idempotency_key: Optional[str] = None,
    encryption: Optional[RtcEncryption] = None,
    audio_scenario: Optional[Literal["aiserver", "chorus"]] = None,
    graceful_stop: Optional[GracefulStop] = None,
    data_policy: Optional[DataPolicy] = None,
    geofence: Optional[RtcGeofence] = None,
) -> AgentSession
```

Creates an ephemeral `AgentSession` using the client bound to `Agent(client=...)`. Call `start()` to run it.

| Parameter | Description |
|---|---|
| `channel` | Channel name. Required. |
| `agent_uid` | UID for the agent. Omit it to let the server assign one. |
| `remote_uids` | A list with exactly one UID: the one your end user joins with. Required, and `"*"` is rejected. |
| `name` | Local label for the session. It isn't sent to the API. |
| `token` | Pre-built RTC + RTM + ConvoAI token. Generated when the client has an App Certificate. |
| `idle_timeout`, `max_duration` | Limits in seconds. |
| `labels` | String pairs returned with session details and notifications. |
| `values` | Values for variables declared with `with_variable()`. |
| `idempotency_key` | Makes `start()` safe to retry. |
| `encryption`, `audio_scenario` | [RTC media settings](../guides/v3-api-preview.md#rtc-media-encryption). |
| `graceful_stop`, `data_policy` | [Graceful stop](../guides/v3-api-preview.md#graceful-stop) and [data retention](../guides/v3-api-preview.md#data-retention). |
| `geofence` | Not supported by the v3 API yet. Starting a session that sets it fails. |

UIDs can be numbers or strings. AgentKit sends them as strings. The v2 options `enable_string_uid`, `preset`, `pipeline_id` and `expires_in` are rejected.

`create_session()` requires that the agent was constructed with `client=...`. If no client is bound, it raises `ValueError`.

Example:

```python
import time
session = agent.create_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid="1",
    remote_uids=["100"],
    name=f"conversation-{int(time.time())}",
)
```

**Returns:** `AgentSession`

## `create_async_session()`

Same parameters and behavior as `create_session()`, but returns `AsyncAgentSession` for `asyncio` applications.

<!-- snippet: fragment -->
```python
import time

session = agent.create_async_session(
    channel=f"demo-channel-{int(time.time())}",
    agent_uid="1",
    remote_uids=["100"],
    name=f"conversation-{int(time.time())}",
)
agent_id = await session.start()
```

**Returns:** `AsyncAgentSession`

Requires `client=...` on the agent builder, same as `create_session()`.

When you omit credentials for supported Agora-managed global models, AgentKit sends the matching Agora-managed configuration automatically:

- Deepgram STT: `nova-2`, `nova-3`
- OpenAI LLM: `gpt-4o-mini`, `gpt-4.1-mini`, `gpt-5-nano`, `gpt-5-mini`
- OpenAI TTS: `tts-1`
- MiniMax TTS: `speech-2.6-turbo`, `speech-2.8-turbo`, `speech_2_6_turbo`, `speech_2_8_turbo`

If you provide your own vendor API key for those same models, AgentKit keeps the request in BYOK mode.

## `to_properties()`

Converts the agent configuration into a `StartAgentsRequestProperties` object for the v2 API. v3 sessions don't use it.

<!-- snippet: fragment -->
```python
to_properties(
    channel: str,
    agent_uid: str,
    remote_uids: List[str],
    idle_timeout: Optional[int] = None,
    enable_string_uid: Optional[bool] = None,
    token: Optional[str] = None,
    app_id: Optional[str] = None,
    app_certificate: Optional[str] = None,
    expires_in: Optional[int] = None,
) -> StartAgentsRequestProperties
```

**Raises:** `ValueError` if neither `token` nor `app_id`+`app_certificate` is provided, or if required vendors (LLM, TTS) are missing in cascading mode.

## Properties

| Property | Type | Description |
|---|---|---|
| `instructions` | `Optional[str]` | System prompt |
| `greeting` | `Optional[str]` | Agent greeting message |
| `llm` | `Optional[Dict[str, Any]]` | LLM config dict (from `to_config()`) |
| `tts` | `Optional[Dict[str, Any]]` | TTS config dict |
| `stt` | `Optional[Dict[str, Any]]` | STT config dict |
| `mllm` | `Optional[Dict[str, Any]]` | MLLM config dict |
| `avatar` | `Optional[Dict[str, Any]]` | Avatar config dict |
| `turn_detection` | `Optional[TurnDetectionConfig]` | Interaction language and turn detection settings |
| `sal` | `Optional[SalConfig]` | SAL configuration |
| `filler_words` | `Optional[FillerWordsConfig]` | Filler words configuration |
| `config` | `Dict[str, Any]` | Full configuration dict |

## Type aliases

Public aliases over Fern-generated types: `LlmConfig`, `SttConfig`, `AsrConfig` (= `SttConfig`), `MllmConfig`, `AvatarConfig`, session/conversation types, and think types (`ThinkOnListeningAction`, etc.).

Think value constants: `ThinkOnListeningActionInject`, `ThinkOnListeningActionInterrupt`, `ThinkOnListeningActionIgnore`, `ThinkOnThinkingActionInterrupt`, `ThinkOnThinkingActionIgnore`, `ThinkOnSpeakingActionInterrupt`, `ThinkOnSpeakingActionIgnore`.
