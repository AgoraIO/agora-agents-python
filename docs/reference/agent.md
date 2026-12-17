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
    interruption: Optional[InterruptionConfig] = None,
    sal: Optional[SalConfig] = None,
    advanced_features: Optional[Dict[str, Any]] = None,
    parameters: Optional[SessionParams] = None,
    greeting: Optional[str] = None,
    failure_message: Optional[str] = None,
    max_history: Optional[int] = None,
    geofence: Optional[GeofenceConfig] = None,
    labels: Optional[Dict[str, str]] = None,
    rtc: Optional[RtcConfig] = None,
    filler_words: Optional[FillerWordsConfig] = None,
    pipeline_id: Optional[str] = None,
)
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `client` | `Agora` / `AsyncAgora` | — | **Required.** Authenticated client used by `create_session()` and `create_async_session()` |
| `instructions` | `Optional[str]` | `None` | Set the agent’s behavioral instructions. |
| `turn_detection` | `Optional[TurnDetectionConfig]` | `None` | Interaction language and turn detection configuration |
| `interruption` | `Optional[InterruptionConfig]` | `None` | Unified interruption control configuration |
| `sal` | `Optional[SalConfig]` | `None` | Speech Activity Level configuration |
| `advanced_features` | `Optional[Dict[str, Any]]` | `None` | Advanced features dict (e.g., `{'enable_rtm': True}`) |
| `parameters` | `Optional[SessionParams]` | `None` | Additional session parameters |
| `greeting` | `Optional[str]` | `None` | Text spoken when a participant joins. |
| `failure_message` | `Optional[str]` | `None` | Deprecated. Use LLM/MLLM vendor `failure_message` instead. |
| `max_history` | `Optional[int]` | `None` | Deprecated. Use LLM vendor `max_history` instead. |
| `geofence` | `Optional[GeofenceConfig]` | `None` | Regional access restriction |
| `labels` | `Optional[Dict[str, str]]` | `None` | Custom key-value labels (returned in callbacks) |
| `rtc` | `Optional[RtcConfig]` | `None` | RTC media encryption |
| `filler_words` | `Optional[FillerWordsConfig]` | `None` | Filler words while waiting for LLM |
| `pipeline_id` | `Optional[str]` | `None` | Published AI Studio pipeline ID used as this agent's base configuration |

`pipeline_id` is an AI Studio base configuration. Explicit Agent config such as `with_llm()`, `with_tts()`, `with_stt()`, `with_mllm()`, `advanced_features`, and other builder options may send fields in `properties` that override the saved pipeline settings. Session-level `pipeline_id` overrides the agent-level value.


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

### `with_turn_detection(config: TurnDetectionConfig) -> Agent`

Override cascading-flow turn detection settings. Use `language` for the Agora interaction language, `config.start_of_speech` and `config.end_of_speech` for SOS/EOS detection, `with_interruption()` for interruption behavior, and MLLM vendor `turn_detection` for MLLM turn detection.

Pause-state detection is configured under semantic end-of-speech:

```python
agent = agent.with_turn_detection({
    "mode": "default",
    "config": {
        "end_of_speech": {
            "mode": "semantic",
            "semantic_config": {
                "pause_state_enabled": True,
            },
        },
    },
})
```

### `with_interruption(config: InterruptionConfig) -> Agent`

Configure unified interruption behavior using the top-level `interruption` object. Use this for `start_of_speech` and `keywords` interruption modes.

### `with_instructions(instructions: str) -> Agent`

Set the agent’s behavioral instructions.

### `with_messages(messages: list[AgentMessage]) -> Agent`

Return a new agent with the entire initial conversation history replaced. Each message has a `user` or `assistant` role and string content. The builder copies the input and preserves its order. Pass an empty list to clear the history. Instructions and running sessions stay unchanged.

For example, `agent.with_messages([{"role": "user", "content": "I need help."}])` starts the history with one user message.

### `with_greeting(text: str, *, on=None, delay_ms=None) -> Agent`

Sets the agent greeting. Choose `each_join` (default) or `first_join` and an optional delay of 0–5000 milliseconds.

### `with_sal(config: SalConfig) -> Agent`

Set SAL (Selective Attention Locking) configuration.

### `with_advanced_features(features: AdvancedFeatures) -> Agent`

Set advanced features (e.g. `{'enable_rtm': True}`).

When `enable_rtm=True`, AgentKit defaults `parameters.data_channel` to `"rtm"` unless you explicitly set another data channel.

### `with_tools(enabled: bool = True) -> Agent`

Enable or disable MCP and inline REST tool invocation by setting `advanced_features.enable_tools`.

### `with_parameters(parameters: SessionParams) -> Agent`

Set session parameters (silence config, farewell config, data channel, audio scenario, etc.).
Use `SpeakConfig(batch=False)` in the `speak` field to control sentence segmentation for speak requests.

### `with_audio_scenario(audio_scenario: ParametersAudioScenario) -> Agent`

Set `parameters.audio_scenario` without replacing existing session parameters.

### `with_failure_message(message: str) -> Agent`

Deprecated. Configure `failure_message` on the LLM or MLLM vendor instead.

### `with_max_history(max_history: int) -> Agent`

Deprecated. Configure `max_history` on the LLM vendor instead.

### `with_geofence(geofence: GeofenceConfig) -> Agent`

Set geofence configuration (restricts backend server regions).

### `with_labels(labels: Dict[str, str]) -> Agent`

Set custom labels (key-value pairs returned in notification callbacks).

### `with_rtc(rtc: RtcConfig) -> Agent`

Set RTC configuration.

### `with_filler_words(filler_words: FillerWordsConfig) -> Agent`

Set filler words configuration (played while waiting for LLM response).

Generated filler words can use the service defaults, or accept an optional prompt and OpenAI-compatible provider:

```python
from agora_agent import (
    FillerWordsConfig,
    FillerWordsContent,
    FillerWordsContentGeneratedConfig,
)

filler_words = FillerWordsConfig(
    enable=True,
    content=FillerWordsContent(
        mode="generated",
        generated_config=FillerWordsContentGeneratedConfig(
            prompt="Respond with a brief conversational acknowledgment.",
        ),
    ),
)
agent = agent.with_filler_words(filler_words)
```

`generated_config` is optional. Its `llm_provider`, `prompt`, and `fallback_strategy` fields are optional as well; when omitted, the service uses its defaults. Set `context_message_limit` to cap the number of recent messages and `history_character_limit` to cap the number of conversation-history characters passed to the filler-word model.

## Save configurations (preview checkout)

`with_variable(name, definition=None, **fields)` returns a new builder with a typed variable definition. `save(name=None, agent_id=None)` stores the configuration with an `Agora` client; `await save_async(...)` does so with `AsyncAgora`. Deploy arguments are keyword-only. After saving, use `saved.update(config)` to reuse its ID/name with a fresh ETag; an advanced `agent_id` argument is also supported. Updates require the same bound client object.

The returned `SavedAgent` / `AsyncSavedAgent` supports loading, `update(config)`, deletion, number assignment/unassignment, and `list_numbers()` project-page scans. Saving does not start a session. See the [v3 workflow guide](../guides/v3-api-preview.md) and [complete reference](./v3.md) for strict mapping, language precedence, secrets, pagination, conflicts and preview limits.

## `create_session()`

<!-- snippet: fragment -->
```python
create_session(
    channel: str,
    agent_uid: str,
    remote_uids: List[str],
    name: Optional[str] = None,
    token: Optional[str] = None,
    idle_timeout: Optional[int] = None,
    enable_string_uid: Optional[bool] = None,
    preset: Optional[Union[str, Sequence[str]]] = None,
    pipeline_id: Optional[str] = None,
    expires_in: Optional[int] = None,
) -> AgentSession
```

Creates an `AgentSession` using the client already bound to `Agent(client=...)`. Pass the agent instance name with the `name` parameter.

| Parameter | Type | Required | Description |
|---|---|---|---|
| `channel` | `str` | Yes | Channel name |
| `agent_uid` | `str` | Yes | UID for the agent |
| `remote_uids` | `List[str]` | Yes | UIDs of remote participants |
| `name` | `Optional[str]` | No | Session name sent to the Start Agent API (defaults to `agent-{timestamp}` if omitted) |
| `token` | `Optional[str]` | No | Pre-built RTC + RTM + ConvoAI token |
| `expires_in` | `Optional[int]` | No | Token lifetime in seconds (default: `86400` = 24 h, Agora max). Only applies when the token is auto-generated. Use `expires_in_hours()` or `expires_in_minutes()` for clarity. Valid range: 1–86400. |
| `idle_timeout` | `Optional[int]` | No | Idle timeout in seconds |
| `enable_string_uid` | `Optional[bool]` | No | Enable string UIDs |
| `preset` | `Optional[Union[str, Sequence[str]]]` | No | Advanced preset value for project-specific routing |
| `pipeline_id` | `Optional[str]` | No | Published AI Studio pipeline ID for this session. Overrides `agent.pipeline_id`. |

`pipeline_id` is sent as the top-level `/join` field `pipeline_id`, not inside `properties`.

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

Converts the agent configuration into a `StartAgentsRequestProperties` object for the Agora API. Called internally by `AgentSession.start()`.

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
| `instructions` | `Optional[str]` | Deprecated Agent-level system prompt |
| `greeting` | `Optional[str]` | Agent greeting message |
| `failure_message` | `Optional[str]` | Deprecated Agent-level failure message |
| `max_history` | `Optional[int]` | Deprecated Agent-level max history |
| `llm` | `Optional[Dict[str, Any]]` | LLM config dict (from `to_config()`) |
| `tts` | `Optional[Dict[str, Any]]` | TTS config dict |
| `stt` | `Optional[Dict[str, Any]]` | STT config dict |
| `mllm` | `Optional[Dict[str, Any]]` | MLLM config dict |
| `avatar` | `Optional[Dict[str, Any]]` | Avatar config dict |
| `turn_detection` | `Optional[TurnDetectionConfig]` | Interaction language and turn detection settings |
| `sal` | `Optional[SalConfig]` | SAL configuration |
| `advanced_features` | `Optional[Dict[str, Any]]` | Advanced features |
| `parameters` | `Optional[SessionParams]` | Session parameters |
| `geofence` | `Optional[GeofenceConfig]` | Geofence configuration |
| `labels` | `Optional[Dict[str, str]]` | Custom labels |
| `rtc` | `Optional[RtcConfig]` | RTC configuration |
| `filler_words` | `Optional[FillerWordsConfig]` | Filler words configuration |
| `config` | `Dict[str, Any]` | Full configuration dict |

## Type aliases

Public aliases over Fern-generated types: `LlmConfig`, `SttConfig`, `AsrConfig` (= `SttConfig`), `MllmConfig`, `AvatarConfig`, session/conversation types, and think types (`ThinkOnListeningAction`, etc.).

Think value constants: `ThinkOnListeningActionInject`, `ThinkOnListeningActionInterrupt`, `ThinkOnListeningActionIgnore`, `ThinkOnThinkingActionInterrupt`, `ThinkOnThinkingActionIgnore`, `ThinkOnSpeakingActionInterrupt`, `ThinkOnSpeakingActionIgnore`.
