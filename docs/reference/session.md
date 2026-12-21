---
sidebar_position: 3
title: AgentSession
description: Full API reference for the Python AgentSession class.
---

# AgentSession / AsyncAgentSession Reference

**Import:**
<!-- snippet: fragment -->
```python
from agora_agent import AgentSession
from agora_agent import AsyncAgentSession
# or from top-level:
from agora_agent import AgentSession, AsyncAgentSession
```

## Creating a session

Create sessions with `agent.create_session(...)` or `saved.create_session(...)`. See [`create_session()`](./agent.md#create_session) for the options. To control a session that is already running, use its ID:

<!-- snippet: fragment -->
```python
session = AgentSession.get(client, session_id)
session = await AsyncAgentSession.get(async_client, session_id)
```

`AgentSession(...)` can still be constructed directly. Those sessions use the v2 API.

## Methods

### `start()`

Start the session. The SDK generates an RTC token if you don't provide one and the client has an App Certificate.

`status` is `starting` until the agent is running. Wait for `running` before calling `say()`, `inject()`, `interrupt()` or `update()`. The API answers `409 TaskNotRunning` until the agent is ready.

| | Sync (`AgentSession`) | Async (`AsyncAgentSession`) |
|---|---|---|
| **Signature** | `start() -> str` | `async start() -> str` |
| **Returns** | Session ID | Session ID |
| **Raises** | `RuntimeError` if a session is active on this handle, or if starting could dial a phone number twice | Same |
| **Raises** | `ValueError` if avatar/TTS sample rate mismatch or an enabled avatar is used with MLLM | Same |

<!-- snippet: fragment -->
```python
# Sync
session_id = session.start()

# Async
session_id = await session.start()
```

### `stop()`

Stop the agent session. Succeeds if the session has already ended or is already stopping. Stopping is asynchronous, so `status` can be `stopping` afterwards. Call `get_info()` to confirm that the session has ended.

If the request fails, the session may still be running. It keeps its ID, and you can call `stop()` again.

| | Sync | Async |
|---|---|---|
| **Signature** | `stop() -> None` | `async stop() -> None` |
| **Raises** | `RuntimeError` if there is no session to stop, or the API error if the request fails | Same |

<!-- snippet: fragment -->
```python
# Sync
session.stop()

# Async
await session.stop()
```

### `say(text, priority=None, interruptable=None)`

Send text to be spoken by the agent's TTS.

| | Sync | Async |
|---|---|---|
| **Signature** | `say(text: str, priority: Optional[str] = None, interruptable: Optional[bool] = None) -> None` | Same with `async` |
| **Raises** | `RuntimeError` if the session is not `starting` or `running`; `409 TaskNotRunning` from the API if the agent isn't ready | Same |

| Parameter | Type | Required | Description |
|---|---|---|---|
| `text` | `str` | Yes | Text to speak |
| `priority` | `str` | No | `INTERRUPT`, `APPEND`, or `IGNORE` |
| `interruptable` | `bool` | No | Whether the message can be interrupted |

<!-- snippet: fragment -->
```python
# Sync
session.say('Hello!', priority='INTERRUPT', interruptable=False)

# Async
await session.say('Hello!', priority='INTERRUPT', interruptable=False)
```

### `interrupt()`

Interrupt the agent while speaking or thinking.

| | Sync | Async |
|---|---|---|
| **Signature** | `interrupt() -> None` | `async interrupt() -> None` |
| **Raises** | `RuntimeError` if the session is not `starting` or `running`; `409 TaskNotRunning` from the API if the agent isn't ready | Same |

<!-- snippet: fragment -->
```python
# Sync
session.interrupt()

# Async
await session.interrupt()
```

### `history()`

Read the conversation history of a session (`GET /sessions/{agent_session_id}/history`). Delegates to `client.sessions.history(agent_session_id=session.id)`.

| | Sync | Async |
|---|---|---|
| **Signature** | `history() -> SessionHistory` | `async history() -> SessionHistory` |
| **Raises** | `RuntimeError` if the session has no ID (not started); `NotImplementedError` on v2 sessions; `V3ApiError` for `403 HistoryDisabled`, `404 TaskNotFound` or `409 TaskNotRunning` | Same |

The result has `agent_session_id`, `status` (`SessionStatus`), optional `start_ts` in Unix seconds and `items`, oldest first. Each `HistoryMessage` has `role` (`user` or `assistant`), `content` and, when the runtime measured them, `turn_id`, `speech_started_ms`, `speech_ended_ms` and `audio_processing_delay_ms`. `items` is empty before the first committed message. Replace your previous view on each read. Unknown additive fields are returned unchanged.

History is live-only for now: it is available while the session is running. The SDK does not check the local status, so a later release can return retained history for stopped or failed sessions without an SDK change. Sessions started with `data_policy` retention `none` return `403 HistoryDisabled`.

<!-- snippet: fragment -->
```python
# Sync
history = session.history()

# Async
history = await session.history()

for message in history["items"]:
    print(message["role"], message["content"])
```

### `update(properties)`

Update a running session. Accepts `token`, `messages`, `llm.params`, `mllm.params` and `mllm.messages`. Each value replaces the whole previous value, so include the system message in `messages` to keep the instructions.

| | Sync | Async |
|---|---|---|
| **Signature** | `update(properties: Any) -> None` | `async update(properties: Any) -> None` |
| **Raises** | `RuntimeError` if the session is not `starting` or `running`; `409 TaskNotRunning` from the API if the agent isn't ready | Same |

<!-- snippet: fragment -->
```python
session.update({"llm": {"params": {"temperature": 0.2}}})
```

### `inject(messages)`

Add a user message to the conversation. The agent responds to it.

<!-- snippet: fragment -->
```python
session.inject([{"role": "user", "content": "Summarize the last answer."}])
```

### v2 methods

`think()`, `get_history()`, `get_turns()` and `get_all_turns()` work only on sessions that use the v2 API. On v3 sessions they raise `NotImplementedError`. Use `inject()` instead of `think()`, and `history()` instead of `get_history()`.

### `get_info()`

Retrieve the current session info.

| | Sync | Async |
|---|---|---|
| **Signature** | `get_info() -> Any` | `async get_info() -> Any` |
| **Raises** | `RuntimeError` if no agent ID | Same |

<!-- snippet: fragment -->
```python
# Sync
info = session.get_info()

# Async
info = await session.get_info()
```

### `get_turns(page_index=None, page_size=None)`

v2 sessions only. Retrieve paginated turn analytics for a completed or running session. In v2.7, the API defaults to page 1 and up to 50 turns per page. Responses include `agent_id`, `name`, `channel`, `total_turn_count`, `pagination`, and `turns`.

In each turn's `end.metadata`, `playback_duration_ms` is the actual audio playback duration in milliseconds for `ok` and `interrupted` turns. `intended_playback_duration_ms` is the intended playback duration and is included only for `interrupted` turns. For example, actual playback of `120` with an intended duration of `300` means playback was interrupted before the intended duration elapsed.

Both fields are optional. Check that `end` and `metadata` exist and compare each duration with `None` before using it, including for older responses that omit playback metadata; a returned `0` is a valid duration. Sync and async `get_turns()` and `get_all_turns()` preserve both fields.

```python
page = session.get_turns(page_index=1, page_size=50)
```

### `get_all_turns(page_size=None)`

v2 sessions only. Fetch all turn pages and return a single `GetTurnsAgentsResponse` with the combined `turns` list.

```python
all_turns = session.get_all_turns(page_size=50)
```

### `on(event, handler)`

Register an event handler. This method is synchronous on both `AgentSession` and `AsyncAgentSession`.

<!-- snippet: fragment -->
```python
session.on('started', lambda data: print(f'Started: {data}'))
```

| Parameter | Type | Description |
|---|---|---|
| `event` | `str` | Event type: `started`, `stopped`, or `error` |
| `handler` | `Callable[..., None]` | Callback function |

### `off(event, handler)`

Remove a previously registered event handler.

<!-- snippet: fragment -->
```python
session.off('started', my_handler)
```

<a id="presets-and-byok"></a>

## Managed models and BYOK

Omit vendor credentials on the builder to use an Agora-managed global model. Provide vendor API keys to use your own account. CN MiniMax TTS is not Agora-managed in the same way and typically includes `key`. v3 sessions reject the `preset` option.

Supported Agora-managed models:

- Deepgram STT: `nova-2`, `nova-3`
- OpenAI LLM: `gpt-4o-mini`, `gpt-4.1-mini`, `gpt-5-nano`, `gpt-5-mini`
- OpenAI TTS: `tts-1`
- MiniMax TTS: `speech-2.6-turbo`, `speech-2.8-turbo`, `speech_2_6_turbo`, `speech_2_8_turbo`

## Properties

| Property | Type | Description |
|---|---|---|
| `id` | `Optional[str]` | The `agent_session_id` (set after `start()`) |
| `status` | `str` | Current state: `idle`, `starting`, `running`, `stopping`, `stopped`, `error` |
| `agent` | `Agent` | The agent configuration |
| `app_id` | `str` | Agora App ID |
| `raw` | `SessionsClient` / `AsyncSessionsClient` | Low-level session operations |

## State Transitions

| Current State | Allowed Actions |
|---|---|
| `idle` | `start()` |
| `starting` | Once `start()` has returned: `stop()`, `get_info()`. `say()`, `inject()`, `interrupt()` and `update()` are sent, but the API rejects them until the agent is ready |
| `running` | `stop()`, `say()`, `inject()`, `interrupt()`, `history()`, `update()`, `get_info()` |
| `stopping` | `stop()`, `get_info()`, `start()` (checks that the previous session has ended) |
| `stopped` | `start()` (restart) |
| `error` | `start()` (retry), and `stop()` if the previous `stop()` failed |

The API can report a new session as `idle`. The SDK shows that as `starting`, because the session exists. A local `idle` means that you haven't called `start()`.

A status the SDK doesn't recognize is returned as is. The session counts as active, so you can stop it.

### Restarting a session

After a `stopping` status or a failed `stop()`, `start()` first looks up the previous session:

- If it has ended, the new session starts.
- If it is still active, `start()` raises an error with its ID. Call `stop()` again, or create a new session.
- If the lookup fails, RTC sessions still start, because the API rejects a second agent on the same channel and UID. Phone calls raise instead, because a second start would dial again.

A phone call whose `start()` failed without a clear answer, such as a timeout, can only be retried if you passed `idempotency_key`. A newly created session is never blocked by an earlier one.
