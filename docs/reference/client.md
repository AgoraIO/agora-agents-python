---
sidebar_position: 1
title: Agora / AsyncAgora Client
description: Constructor options and public methods for the Agora Python client.
---

# Agora / AsyncAgora Client

**Import:** `from agora_agent import Agora, AsyncAgora, AgentClient, AsyncAgentClient`

`AgentClient` and `AsyncAgentClient` are aliases for `Agora` and `AsyncAgora`.

## `Agora` Constructor

<!-- snippet: fragment -->
```python
from agora_agent import Agora, Area

client = Agora(
    area=Area.US,
    app_id='your-app-id',
    app_certificate='your-app-certificate',
)
```

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `area` | `Area` | No | `Area.US` | Selects the default vendors, the v3 host and the regional host for legacy v2 resources (`Area.US`, `Area.EU`, `Area.AP`, `Area.CN`). The v3 API doesn't cover `Area.CN` yet; see [regional routing](../guides/regional-routing.md) |
| `app_id` | `str` | Yes | — | Agora App ID identifying the project |
| `app_certificate` | `str` | Unless token or Basic auth supplied | `None` | Agora App Certificate for signing |
| `auth_token` | `str` | No | — | Pre-built raw REST token; SDK sets `Authorization: agora token=<auth_token>` |
| `customer_id` | `str` | With `customer_secret` | `None` | Customer ID for Basic REST authentication |
| `customer_secret` | `str` | With `customer_id` | `None` | Customer Secret for Basic REST authentication |
| `headers` | `Dict[str, str]` | No | `None` | Additional headers sent with every request |
| `timeout` | `float` | No | `60` | Request timeout in seconds |
| `follow_redirects` | `bool` | No | `True` | Whether to follow HTTP redirects |
| `httpx_client` | `httpx.Client` | No | `None` | Custom httpx client instance |
| `debug` | `bool` | No | `False` | Log HTTP requests and responses when `True` |
| `v3` | `V3Options` | No | `None` | Origin and header overrides; see the [v3 reference](./v3.md) |

`app_id` is always required. Configure either a raw `auth_token`, both `customer_id` and `customer_secret` for Basic auth, or `app_certificate` for automatic Token007 signing. Basic credentials and `auth_token` are mutually exclusive. With token or Basic REST auth, `app_certificate` is optional and can still generate RTC transport tokens. Customer ID must not contain a colon.

When `area=Area.CN`, the constructor returns a `CNAgora` instance; global areas return `GlobalAgoraClient`. Both are subclasses of `Agora` and behave the same at runtime.

## `AsyncAgora` Constructor

Identical to `Agora` except:

| Parameter | Difference |
|---|---|
| `httpx_client` | Accepts `httpx.AsyncClient` instead of `httpx.Client` |

`AsyncAgora(area=Area.CN, ...)` returns `CNAsyncAgora`; global areas return `GlobalAsyncAgoraClient`.

<!-- snippet: fragment -->
```python
from agora_agent import AsyncAgora, Area

client = AsyncAgora(
    area=Area.US,
    app_id='your-app-id',
    app_certificate='your-app-certificate',
)
```

## Properties

| Property | Type | Description |
|---|---|---|
| `client.area` | `Area` | Configured API area |
| `client.area_scope` | `Literal["cn", "global"]` | Vendor scope implied by `area` (`"cn"` for `Area.CN`, otherwise `"global"`) |
| `client.app_id` | `str` | Agora App ID |
| `client.app_certificate` | `str` | Agora App Certificate |
| `client.auth_mode` | `Literal["app-credentials", "basic", "token"]` | Active authentication mode |
| `client.pool` | `Pool` | Domain pool for regional URL cycling |

## Public Methods

### `stop_agent(agent_id: str) -> None`

Stop a running agent by ID without holding an `AgentSession` reference. Idempotent when the agent has already stopped (404 is treated as success).

<!-- snippet: fragment -->
```python
client.stop_agent(agent_id)
```

- **`AsyncAgora`:** `await client.stop_agent(agent_id)`

### `validate_agent_region(agent) -> None`

No-op. The SDK does not enforce area and vendor compatibility.

### `next_region()`

Cycle to the next region prefix in the pool. Call this when a request fails to try a different endpoint.

<!-- snippet: fragment -->
```python
client.next_region()
```

- **Returns:** `None`
- **Sync on both `Agora` and `AsyncAgora`**

### `select_best_domain()`

Trigger DNS-based domain selection to find the fastest-responding domain suffix.

<!-- snippet: fragment -->
```python
# Sync (Agora)
client.select_best_domain()

# Async (AsyncAgora) — MUST use await
await client.select_best_domain()
```

- **Returns:** `None`
- **`Agora`:** regular method
- **`AsyncAgora`:** coroutine — requires `await`
- Results are cached for 30 seconds

### `get_current_url()`

Get the current base URL being used for requests.

<!-- snippet: fragment -->
```python
url = client.get_current_url()
# "https://api-us-west-1.agora.io/api/conversational-ai-agent"
```

- **Returns:** `str`
- **Sync on both `Agora` and `AsyncAgora`**

## Sub-Clients (Fern-Generated)

Both `Agora` and `AsyncAgora` expose Fern-generated sub-clients as properties:

| Property | Type (sync / async) | Description |
|---|---|---|
| `client.agents` | `AgentsClient` / `AsyncAgentsClient` | Saved agent configurations |
| `client.sessions` | `SessionsClient` / `AsyncSessionsClient` | Start, stop, list and control sessions |
| `client.campaigns` | `CampaignsClient` / `AsyncCampaignsClient` | Outbound call campaigns |
| `client.secrets` | `SecretsClient` / `AsyncSecretsClient` | Stored credentials |
| `client.numbers` | `NumbersClient` / `AsyncNumbersClient` | SIP numbers |
| `client.telephony` | `TelephonyClient` / `AsyncTelephonyClient` | v2 telephony operations |
| `client.phone_numbers` | `PhoneNumbersClient` / `AsyncPhoneNumbersClient` | v2 phone number management |

These are created on first access. For most use cases, prefer the [AgentSession](./session.md) API. See the [v3 reference](./v3.md) for the first five.

## Project provisioning

Use `client.secrets` and `client.numbers` for project provisioning (await methods with `AsyncAgora`). The [agent workflow](../guides/agent-workflow.md) combines these with `Agent.save()` and saved-handle updates. Numbers, campaigns and phone calls require `customer_id` and `customer_secret`.
