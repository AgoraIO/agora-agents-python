---
sidebar_position: 3
title: AgentSession
description: Manage the full lifecycle of a running Agora Conversational AI agent.
---

# AgentSession

`AgentSession` (sync) and `AsyncAgentSession` (async) manage the lifecycle of a running AI agent. They handle starting, stopping, sending speech, interrupting, updating configuration, and retrieving history.

Configure vendors on the `Agent` builder. See [Quick Start](../getting-started/quick-start.md).

## State Machine

An agent session moves through these states:

```
idle → starting → running → stopping → stopped
                    ↓
                  error
```

| State | Description |
|---|---|
| `idle` | Session created, not yet started |
| `starting` | The session is being created, or exists and the agent isn't running yet |
| `running` | Agent is active and processing audio |
| `stopping` | The agent is shutting down |
| `stopped` | Agent has stopped (can be restarted) |
| `error` | The session failed, or a request failed. After a failed `stop()` you can call it again |

You can check the last known state with `session.status`. `session.get_info()` refreshes it.

### Wait for `running`

A session can still be `starting` when `start()` returns. Wait for `running` before you call `say()`, `inject()`, `interrupt()` or `update()`. The API answers `409 TaskNotRunning` until the agent is ready. You can call `stop()` at any point.

<!-- snippet: fragment -->
```python
import time

session.start()
while session.status == 'starting':
    time.sleep(0.5)
    session.get_info()
```

## Creating a Session

Use `Agent.create_session()` to create a session. The parent `Agent` must be constructed with `client=...`. `name` is a local label. It isn't sent to the API.

<!-- snippet: executable -->
```python
from agora_agent import Agent, Agora, Area, DeepgramSTT, ElevenLabsTTS, OpenAI
import time

client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')

agent = (
    Agent(client=client)
    .with_instructions('You are helpful.').with_llm(OpenAI(
        api_key='your-openai-key',
        base_url='https://api.openai.com/v1/chat/completions',
        model='gpt-4o-mini',
    ))
    .with_tts(ElevenLabsTTS(key='your-elevenlabs-key', model_id='eleven_flash_v2_5', voice_id='your-voice-id', base_url='wss://api.elevenlabs.io/v1'))
    .with_stt(DeepgramSTT(api_key='your-deepgram-key', language='en-US'))
)

session = agent.create_session(channel=f"demo-channel-{int(time.time())}", agent_uid='1', remote_uids=['100'], name=f"conversation-{int(time.time())}")
```

## Sync Methods

<!-- snippet: fragment -->
```python
# Start the agent. Returns the session ID.
session_id = session.start()

# Send text to be spoken
session.say('Hello! How can I help?')

# Send with priority and interruptability
session.say('Important message', priority='INTERRUPT', interruptable=False)

# Interrupt the agent while speaking
session.interrupt()

# Read the live conversation
history = session.history()
for message in history['items']:
    print(message['role'], message['content'])

# Update agent configuration at runtime
session.update(properties)

# Get current session info
info = session.get_info()

# Stop the agent
session.stop()
```

## Async Methods

`AsyncAgentSession` provides the same methods as coroutines. Every call that makes an HTTP request requires `await`:

<!-- snippet: fragment -->
```python
session_id = await session.start()
await session.say('Hello! How can I help?')
await session.say('Important message', priority='INTERRUPT', interruptable=False)
await session.interrupt()
history = await session.history()
await session.update(properties)
info = await session.get_info()
await session.stop()
```

## Method Comparison

| Action | Sync (`AgentSession`) | Async (`AsyncAgentSession`) |
|---|---|---|
| Start | `session.start()` → `str` | `await session.start()` → `str` |
| Stop | `session.stop()` → `None` | `await session.stop()` → `None` |
| Say | `session.say(text)` → `None` | `await session.say(text)` → `None` |
| Interrupt | `session.interrupt()` → `None` | `await session.interrupt()` → `None` |
| Update | `session.update(props)` → `None` | `await session.update(props)` → `None` |
| History | `session.history()` → `SessionHistory` | `await session.history()` → `SessionHistory` |
| Info | `session.get_info()` → response | `await session.get_info()` → response |
| Inject | `session.inject(messages)` → receipt | `await session.inject(messages)` → receipt |

## Agora-managed models and BYOK

When you omit credentials for supported Agora-managed global models on the builder, AgentKit sends the matching Agora-managed configuration at session start. Pass your own vendor API keys when you need BYOK. CN MiniMax TTS is not Agora-managed in the same way and typically includes `key`.

<!-- snippet: fragment -->
```python
from agora_agent import Agent, Agora, Area, DeepgramSTT, OpenAI, OpenAITTS

client = Agora(area=Area.US, app_id='your-app-id', app_certificate='your-app-certificate')

agent = (
    Agent(client=client)
    .with_stt(DeepgramSTT(model="nova-3", language="en-US"))
    .with_instructions("Be concise.").with_llm(OpenAI(
        model="gpt-4o-mini",
    ))
    .with_tts(OpenAITTS(voice="alloy"))
)
```

For the methods and their options, see [AgentSession Reference](../reference/session.md).

## Events

Both `AgentSession` and `AsyncAgentSession` support event handlers via `on()` and `off()`:

<!-- snippet: fragment -->
```python
def on_started(data):
    print(f'Agent started: {data["agent_id"]}')

def on_stopped(data):
    print(f'Agent stopped: {data["agent_id"]}')

def on_error(error):
    print(f'Error: {error}')

session.on('started', on_started)
session.on('stopped', on_stopped)
session.on('error', on_error)

# Remove a handler
session.off('started', on_started)
```

| Event | Payload | When |
|---|---|---|
| `started` | `{"agent_id": str}` | Agent successfully started |
| `stopped` | `{"agent_id": str}` | Agent successfully stopped |
| `error` | `Exception` | An error occurred during any operation |

## Properties

| Property | Type | Description |
|---|---|---|
| `session.id` | `Optional[str]` | The `agent_session_id` (set after `start()`) |
| `session.status` | `str` | Current state (`idle`, `starting`, `running`, etc.) |
| `session.agent` | `Agent` | The agent configuration |
| `session.app_id` | `str` | The Agora App ID |
| `session.raw` | `SessionsClient` | Direct access to the low-level session operations |

## Direct API access with `session.raw`

`session.raw` is the low-level sessions client, the same as `client.sessions`:

<!-- snippet: fragment -->
```python
page = session.raw.list(status='running')
```

## Error Handling

Session methods raise `RuntimeError` if called in an invalid state:

<!-- snippet: fragment -->
```python
import time
session = agent.create_session(channel=f"demo-channel-{int(time.time())}", agent_uid='1', remote_uids=['100'], name=f"conversation-{int(time.time())}")

# This raises RuntimeError — session hasn't started yet
session.say('Hello!')  # RuntimeError: Cannot say in idle state
```

The `stop()` method succeeds if the session has already ended or is already stopping. If the request fails, the session keeps its ID and you can call `stop()` again. See [restarting a session](../reference/session.md#restarting-a-session).
