---
sidebar_position: 10
title: Low-Level API
description: Use generated clients for escape-hatch APIs while keeping agent sessions on AgentKit.
---

# Low-Level API

Use the `Agent` builder and `AgentSession` for conversational agent starts. That path generates ConvoAI REST auth and RTC join tokens from `app_id` and `app_certificate`, so application code does not need prebuilt REST tokens, RTC tokens, Customer ID, or Customer Secret.

Generated clients are still available for API surface that AgentKit does not wrap yet, such as telephony and phone-number management.

Use `client.agents` for saved configurations and `client.sessions` for runs. The same client exposes `client.secrets`, `client.numbers` and `client.campaigns`.

## Client setup

```python
from agora_agent import Agora, Area

client = Agora(
    area=Area.US,
    app_id="your-app-id",
    app_certificate="your-app-certificate",
)
```

## Raw telephony and phone-number APIs

AgentKit focuses on realtime agent session helpers. Use generated clients for operational APIs:

- `client.telephony` for call status and hangup operations
- `client.phone_numbers` for phone-number list, create, retrieve, update, and delete operations

```python
calls = client.telephony.list(
    appid=client.app_id,
    type="sip",
)

for call in calls:
    print(call.id, call.state)
```

## Direct agent APIs

`client.agents` and `client.sessions` cover every v3 agent and session operation. Prefer `agent.create_session(...).start()` for new sessions, because it handles tokens, vendor settings and session state.

`session.raw` is the low-level sessions client:

```python
info = session.raw.get(agent_session_id=session.id)
```
