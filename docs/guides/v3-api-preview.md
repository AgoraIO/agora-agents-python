# Agents and sessions in v3

<a id="migrating-from-v2"></a>

## Upgrade from v2

Update the package, then change how you set up each session.

```sh
python -m pip install agora-agents==3.0.0b1
```

Before, with v2.21:

```python
agent = Agent(client, failure_message="Please try again.", max_history=20).with_llm(OpenAI(
    model="gpt-4o-mini",
    system_messages=[{"role": "system", "content": "Help callers briefly."}],
    greeting_message="Hello!",
)).with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1"))
agent = agent.with_labels({"team": "support"}).with_parameters({
    "silence_config": {"timeout_ms": 5000, "action": "speak", "content": "Are you still there?"},
})
session = agent.create_session(channel="room", agent_uid="1001", remote_uids=["*"])
```

After, with v3:

```python
agent = Agent(client).with_instructions("Help callers briefly.").with_greeting("Hello!").with_llm(OpenAI(
    model="gpt-4o-mini", failure_message="Please try again.", max_history=20,
)).with_tts(MiniMaxTTS(model="speech-2.6-turbo", voice_id="English_captivating_female1"))
agent = agent.with_silence({"timeout_ms": 5000, "action": "speak", "content": "Are you still there?"})
session = agent.create_session(
    channel="room", agent_uid="1001", remote_uids=["1002"], labels={"team": "support"},
)
```

`1002` is the UID your end user joins the channel with. The [changelog](../../changelog.md) lists every breaking change. The sections below cover each setting that moved.

### Before you switch

- Get REST credentials (`customer_id` and `customer_secret`) if you use calls, numbers or campaigns.
- Stay on v2.21 if you need `pipeline_id`, `with_sal()`, `get_turns()` or `parameters.mllm_direct_audio`.
- Stay on v2.21 if you rely on geofencing. The [v3 API doesn't support it yet](#rtc-session-geofencing).

### Wait until the session is running

`start()` returns once the API accepts the session. `session.status` is `starting` until the agent joins, then `running`. Call `session.get_info()` to refresh it. `say()`, `inject()`, `interrupt()` and `update()` fail with `409 TaskNotRunning` if the agent isn't ready. You can call `stop()` at any point after `start()` returns.

### Low-level requests

The client exposes `client.agents`, `client.sessions`, `client.secrets`, `client.numbers`, `client.campaigns`. Use `agents` for saved configurations and `sessions` for individual runs.

Calling `create_session` on an `Agent` creates an ephemeral session. The same method on a saved agent starts a session by agent ID. Neither path falls back to v2. AgentKit sends user IDs as strings, so `1002` and `"1002"` are the same. Choose one explicit RTC subscriber. Wildcards and multiple subscribers are unsupported.

For low-level clients, replace the join request with one of the following project endpoints.

| Endpoint | Request |
| --- | --- |
| POST /sessions/ephemeral | Inline `agent` plus `transport` |
| POST /sessions | Saved `agent_id` plus `transport` |

Move channel, token, agent UID and remote UIDs into RTC transport as `channel`, `token`, `uid` and `subscribe_uids`. Move provider settings into `agent.pipeline` and use milliseconds for `lifecycle.idle_timeout_ms`. Saved BYOK credentials require secret references. Inline agents can supply provider credentials directly.

Persist the returned `agent_session_id` separately from the saved agent ID. Read status after a restart with `client.sessions.get(agent_session_id=session_id)`. Session updates replace the full messages or LLM parameters supplied. Include the initial system message to retain instructions.

RTC sessions support token authentication. For phone calls, numbers and campaigns configure Basic authentication with `app_id, customer_id, customer_secret` from the project and Agora Console RESTful API keys. The SDK enforces this policy before HTTP. Use a registered number ID for `from` and an E.164 destination for `to`. Omit RTC settings. Campaigns require a saved agent.

<a id="realtime-sessions-and-preview-access"></a>

## Realtime sessions

Use `with_mllm` with a single realtime vendor. AgentKit sets `pipeline.mode` to `realtime`, puts the provider under `pipeline.mllm`, and places realtime `turn_detection` and `silence_config` directly on `pipeline`. Leave out the separate ASR, LLM, TTS, and cascaded turn settings. Set instructions and initial messages on the agent. Configure realtime voice detection on the vendor or with `with_turn_detection`.

`mllm.vendor` is an extensible string (for example `openai`, `azure`, `gemini`, `vertexai`, `openai_gpt_live`, or `xai`). The API checks that your project can use the provider. Supply a secret reference for a saved agent. An ephemeral session also accepts a direct provider credential. Vertex AI takes either an API key or an ADC credential string. Azure requires a `wss://` resource URL. Gemini and Vertex AI use provider-managed endpoints.

Some providers are in early access and work in ephemeral sessions only. See [early access providers](./preview-endpoint.md).

Requests go to `https://agents.api.agora.io`. V3 supports global regions only. If you use `Area.CN` or the CN vendors, stay on v2.21. To use another gateway, set `V3Options(base_url=...)` on the client or `AGORA_AGENTS_V3_BASE_URL` for the process. The client option takes precedence. Use an origin without a path.

Define function tools and MCP servers directly on the model. Remove the old advanced-feature and tool switches.

V3 checks function tools more strictly than v2, and rejects the agent or session if one doesn't pass:

- **Name:** letters and digits only, starting with a letter, up to 64 characters. Rename a tool such as `get_weather` to `getWeather`, and update any prompt that mentions the old name. A name can't start with `mcp`.
- **Description:** required.
- **Server URL:** must start with `https://`.

A session update can replace `agent.overrides.pipeline.mllm.messages` or `params`. Send the complete replacement for each field. To change model, credentials, endpoint, Vertex project or location, or translation settings, start a new session.

Audit preset and pipeline IDs, speech controls, history and turn retrieval before switching.


For the everyday builder → session or saved-agent flow, start with the [agent workflow guide](./agent-workflow.md). Use `Agent.save()` to save a reusable configuration and assign it to an existing inbound number. The client covers all 36 operations, including session actions (`:speak`, `:inject`, `:interrupt`), conversation history (`sessions.history`, or `session.history()` in AgentKit) and eight campaign operations. See the [complete v3 reference](../reference/v3.md) for method arguments and required headers.

| Object or API | Meaning | Use |
|---|---|---|
| `Agent` | Immutable local builder | Configure providers and settings, then start a session or save |
| v3 stored agent / `SavedAgent` | Persisted configuration identified by `agent_id` | Create, read, conditional update, delete, inbound-number assignment and number listing |
| v3 session | Running instance identified by `agent_session_id` | Start saved/ephemeral (`201`), list, get, update, speak, inject, interrupt, read history, and stop |

Saving stores configuration; it does not itself start a session. Call `saved.create_session(...).start()` to start by ID. Use `agent.call(...)` or `saved.call(...)` for outbound sessions and `client.campaigns` for campaigns. Session information includes optional typed `analysis`. The SDK package version continues to describe package compatibility independently of the REST API version.

### Provider changes since v2.21

Gradium supports ordered `speakers` in `pipeline.tts.params`. Choose either a single voice or a speaker list. Multiple speakers use Gradium Full-Duplex TTS, which is in early access.

Early access providers now use the standard v3 endpoint and work in ephemeral sessions only. Set their instructions, greeting and messages on the agent.

`parameters.mllm_direct_audio`, which streams the caller's audio straight to the speech-to-speech model, has no v3 field yet. Use v2.21 for it.

## Move behavioral instructions to the agent

Use `with_instructions(text)` for both saved and ephemeral agents. Each call returns a new agent and replaces its full prompt. Compose shared rules and model-specific guidance into one string before calling it.

Move system entries from the old vendor `system_messages` option and any realtime behavioral prompt into that string. Move user and assistant history from the model vendor to `with_messages(messages)` on the agent. Each call replaces the full list. An empty list clears it. Switching providers preserves it. The API receives `instructions` first, followed by `messages`. A running session’s message update replaces the entire history, so include the system message first to retain the instructions.

For example, `agent.with_messages([{"role": "user", "content": "I need help."}])` returns a new agent. Saving it makes that history available to every new session using the saved agent. Keep private caller history on an ephemeral agent.

## Set the context limit on the LLM

Move `max_history` from the agent to the LLM vendor options. AgentKit sends it as `pipeline.llm.max_history`. The API accepts 1–1,024 recent messages and defaults to 32. Each user or assistant message counts separately. Agent instructions do not count.

Switching models keeps the initial messages set by `with_messages()`. The new model uses its own history limit or the API default.

## Configure the fallback on the LLM

Move the failure message from the agent to the LLM vendor’s `failure_message` option. AgentKit sends it as `pipeline.llm.failure_message`. If the model fails to respond, the TTS stage speaks that text. When switching providers, set the fallback on the new vendor to keep it.

## Control speech boundaries manually

Choose `semantic`, `vad`, or `manual` independently for each boundary. For push-to-talk, use this v3 `pipeline.turn_detection` value.

```json
{
  "start_of_speech": {"type": "manual"},
  "end_of_speech": {"type": "manual"}
}
```

In AgentKit, remove the v2 `mode` and `config` wrapper. Give each boundary a `type` and put timing settings directly alongside it. Omit either boundary to use semantic detection for that boundary.

```python
push_to_talk = agent.with_turn_detection({
    "start_of_speech": {"type": "manual"},
    "end_of_speech": {"type": "manual"},
})
```

The platform enables RTM automatically. Omit the v2 fields `advanced_features.enable_rtm` and `parameters.data_channel`. The client still sends `manualSOS` on press and `manualEOS` on release through the client toolkit over RTM. Send only the signal for each boundary configured as manual.

## Migrating agent parameters

Remove `with_parameters()` and the agent-level `parameters` object. V3 manages the data channel automatically. The current contract has no equivalent for `speak.batch`, `enable_metrics`, or `enable_error_message`. Configure graceful stop, retention and RTC audio when creating a session. Configure silence handling on the agent.

Keep provider-specific `params` on the ASR, LLM and TTS stages. Function tools still use `parameters` for their JSON Schema.

## Graceful stop

Replace the v2 agent parameter `farewell_config` with `graceful_stop` on each AgentKit session or outbound call. Convert timeout values from seconds to milliseconds. This example lets the agent finish speaking for up to 10 seconds after a stop request or idle timeout.

```python
session = agent.create_session(
    channel="room", remote_uids=["2"], graceful_stop={"timeout_ms": 10000}
)
```

Omit the option to leave graceful stop off. An empty options object enables it with the platform timeout of 30 seconds. For an explicit override, use `graceful_stop={"enabled": False}`. Graceful stop never adds a farewell message or extends the maximum session duration.

This convenience applies to saved and ephemeral agents in AgentKit. When using the low-level API directly, set `lifecycle.graceful_stop.enabled` explicitly to enable it.

## Data retention

The platform keeps conversation data for **30 days by default**. Omit `data_policy` to keep that default. To migrate a v2 agent that used `parameters.opt_out` with a value of `true`, set retention to `none` on every RTC session or outbound call. This also disables variable extraction.

```python
session = agent.create_session(
    channel="room", remote_uids=["2"], data_policy={"retention": "none"}
)
```

The option works the same way for saved and ephemeral agents. Set it at session start. For campaigns, set `data_policy` on the campaign creation request to apply the policy to every call.

## RTC session geofencing

In v3, a geofence belongs to the RTC session instead of the agent, so `with_geofence()` is now the `geofence` session option. The SDK sends it under `transport.geofence` for both saved and ephemeral agents. Phone calls reject this option.

```python
session = agent.create_session(
    channel="room", remote_uids=["2"], geofence={"area": "europe"}
)
```

Region constants now use lowercase values. Choose `global`, `north_america`, `europe`, `asia`, `india`, or `japan`. Only `global` allows excluding one non-global region.

**Not supported yet.** The v3 API rejects this field, so starting a session that sets `geofence` fails. Leave it out until the API supports it.

## RTC media encryption

Replace `with_rtc()` with the encryption option on each RTC session. Use the same session options for saved and ephemeral agents. The SDK sends these values in `transport.encryption` and rejects them on phone calls.

```python
session = agent.create_session(
    channel="room",
    remote_uids=["2"],
    encryption={"mode": "aes_256_gcm2", "key": encryption_key, "salt": encryption_salt},
)
```

Use a named mode in place of the v2 numeric code. For example, mode `8` becomes `aes_256_gcm2`. Both GCM2 modes require a Base64-encoded salt that decodes to 32 bytes. Supply the key and salt for the channel each time you start an encrypted session. Retrieving a saved agent never returns them.

## RTC audio scenario

Move the audio scenario from the agent builder to `audio_scenario` when creating a saved or ephemeral RTC session. Omit it to use the platform default (`aiserver`), or select `chorus` for ultra-low latency. The SDK rejects this option on phone calls.

```python
session = agent.create_session(channel="room", remote_uids=["2"], audio_scenario="chorus")
```

## Session labels

Move labels from the agent builder to each RTC session or outbound phone call. Saved and ephemeral agents accept the same string pairs. Reuse a map to apply the same labels across sessions.

```python
labels = {"team": "support"}
rtc = agent.create_session(channel="room", agent_uid="1", remote_uids=["2"], labels=labels)
phone = agent.call(from_number=number_id, to="+12025550123", labels=labels)
```

The platform returns labels in session details and notification payloads. It reserves `_direction` and names starting with `v3_studio_`. Campaigns, contacts and phone numbers have no custom labels field.

## Filler words

While the agent waits for the LLM, it can play a short phrase. This example waits 1.5 seconds and shuffles the phrases.

```python
support = agent.with_filler_words({
    "trigger": {"response_wait_ms": 1500},
    "content": {"mode": "static", "phrases": ["Let me check.", "One moment."]},
})
```

AgentKit enables filler words when configured. Set `"enabled": False` alongside the trigger and content to disable playback while keeping those settings. If you supply a trigger, its mode defaults to `fixed_time` and `response_wait_ms` must be an integer from 100 to 10,000. Omit the whole configuration to leave filler words off on a new agent.

Use `static` with 1–100 phrases and a selection rule of `shuffle` (default) or `round_robin`. For `generated` content, supply nonblank instructions directly on the content object. The agent uses its own BYOK OpenAI, Groq, or xAI LLM with OpenAI style, a model, and no custom headers.

The REST field is `filler_words.enabled`. Move timing out of `fixed_time_config` and place phrases or instructions directly under `content`.

## Prompt after silence

Move `parameters.silence_config` to `with_silence`. This sets `pipeline.silence_config.enabled` to `true` for both saved and ephemeral agents. Omit the call to inherit the platform default.

```python
support = agent.with_silence({
    "timeout_ms": 5000,
    "action": "speak",
    "content": "Are you still there?",
})
```

Choose an integer timeout from 0 to 60,000 milliseconds. Use `speak` to read the text aloud or `think` to give the model an instruction. To end a phone call after silence, set `call_policy.max_silence_duration_ms` separately.

## Configure interruptions

Move the policy from `with_interruption()` into the same turn detection configuration as the speech boundaries. Each builder call replaces the whole turn detection configuration. Pass `Agent` constructor arguments after `turn_detection` by keyword. This prevents a positional interruption policy from being mistaken for `sal`.

```python
support = agent.with_turn_detection({
    "start_of_speech": {"type": "vad"},
    "interruption": {"mode": "keywords", "keywords": ["stop", "wait"]},
})
```

The default mode, `start_of_speech`, allows any speech to interrupt. Use `keywords` for specific phrases or `off` to prevent interruptions. In `off` mode, set `when_off` to `append` (the default) to process speech after the reply or `ignore` to discard it. Saved and ephemeral agents send this policy under `pipeline.turn_detection.interruption`.

## Configure the greeting

Use `agent.with_greeting("Hello {{name}}!", on="first_join", delay_ms=500)` on a builder that declares the `name` variable. For fixed text, pass only the message. Omit the greeting to stay silent. This setting belongs to the agent and survives changes to the model provider.

The default is `each_join` with no delay. Choose `first_join` for a single greeting. The delay accepts 0–5000 milliseconds. The greeting uses text playback only.

## Save and retrieve an agent

With a configured client, save once and store the returned agent ID. A later process can use that ID with a client for the same project. Neither operation starts a session.

```python
saved = Agent(client=client).save(name="Support")
loaded = SavedAgent.get(client, saved.id)
print(loaded.id, loaded.name, loaded.etag)
```

Read the configuration returned by the server from the handle, for example `loaded.data.get("instructions")`. The snapshot stays in memory and reading it sends no request. Objects are read-only mappings and arrays are tuples, including nested values. This also applies to async handles. Write-only credentials are omitted.

Saving, loading and updating each return a new handle. Earlier snapshots stay unchanged. Call `SavedAgent.get(client, saved.id)` to fetch the latest version.

## Retrieve an existing session

After a process restart, use a client for the same project and the saved `agent_session_id`. The lookup makes a single GET request. It works for RTC and phone sessions, including sessions started with inline configuration.

```python
from agora_agent import AgentSession

session = AgentSession.get(client, session_id)
if session.status == "running":
    session.update({"messages": [{"role": "system", "content": "Help with billing."}]})
```

Use `session.get_info()` to refresh status. A new session is `starting` before it is `running`. Use `session.stop()` to request a stop. With an async client, use `await AsyncAgentSession.get(client, session_id)` and await each operation.

A retrieved handle controls only that run. It cannot start another session or reconstruct the original agent configuration. Stopped and failed sessions are read-only while the service retains them. If the service returns 404, the lookup propagates the API error.

<a id="quick-start-v3"></a>

## Quick start

Install the SDK:

```sh
python -m pip install agora-agents==3.0.0b1
```

See [installation](../getting-started/installation.md) for prerequisites. Configure App ID and App Certificate (or supply `auth_token`), then set:

```sh
export AGORA_APP_ID='YOUR_APP_ID'
export AGORA_APP_CERTIFICATE='YOUR_APP_CERTIFICATE'
export OPENAI_API_KEY='YOUR_OPENAI_KEY'
export DEEPGRAM_API_KEY='YOUR_DEEPGRAM_KEY'
```

The default origin is `https://agents.api.agora.io`; the SDK appends `/v1/projects/{appid}`. Optional `V3Options(base_url=...)` or `AGORA_AGENTS_V3_BASE_URL` overrides accept an origin without path/query/fragment. A blank or whitespace-only value counts as unset, and surrounding whitespace is ignored. Authentication supports a prebuilt `auth_token`, App ID/App Certificate signing, or Basic authentication through `customer_id` and `customer_secret`. Basic credentials and `auth_token` cannot be combined. An App Certificate can accompany Basic credentials to generate RTC transport tokens without changing REST authentication. Internal gateway headers and `X-Studio-Region` remain unsupported. Current rollout availability is described in the [release notes](../../changelog.md#preview-rollout); the SDK does not enforce region availability.

This complete cascaded configuration stores one project secret set, then saves a reusable agent. Set creation is a one-time provisioning step; subsequent runs can update secrets separately using the [secret methods](../reference/v3.md#secrets-eight-operations).

```python
import os
from agora_agent import (
    Agent, Agora, Area, DeepgramSTT, OpenAI, OpenAITTS, V3Options, secret_ref,
)

client = Agora(
    area=Area.US,
    app_id=os.environ["AGORA_APP_ID"],
    app_certificate=os.environ["AGORA_APP_CERTIFICATE"],
)
client.secrets.create(
    name="support",
    secrets={"openai": os.environ["OPENAI_API_KEY"], "deepgram": os.environ["DEEPGRAM_API_KEY"]},
)
agent = (
    Agent(client=client)
    .with_stt(DeepgramSTT(api_key=secret_ref("support", "deepgram"), model="nova-3"))
    .with_greeting("Hello. How can I help?").with_instructions("Help callers briefly.").with_llm(OpenAI(
        api_key=secret_ref("support", "openai"), model="gpt-4o-mini",
        base_url="https://api.openai.com/v1/chat/completions",
    ))
    .with_tts(OpenAITTS(
        api_key=secret_ref("support", "openai"), model="tts-1", voice="alloy",
        base_url="https://api.openai.com/v1/audio/speech",
    ))
    .with_variable("customer_name", type="str", required=True)
    .with_variable("resolved", type="bool", extract=True, description="Was the issue resolved?")
)
support = agent.save(name="Support")
print(support.id, support.etag)  # Persist the ID for the next update.
```

The example endpoints are existing vendor configuration, not additional v3 defaults. Managed modules omit top-level and parameter URLs; the server selects the endpoint. BYOK modules retain their configured URLs.

## Update, load and delete

Use `saved.update(config)` to update the same stored agent while preserving its ID and name. Pass `name="New name"` to rename it. The configuration must use the exact same client object, preventing accidental writes to another project. `agent.save()` creates another configuration; matching names do not provide upsert or deduplication. The advanced `agent.save(agent_id=...)` form remains available.

```python
from agora_agent import SavedAgent

support = support.update(agent)  # Preserve the saved ID and name.
loaded = SavedAgent.get(client, support.id)
print(loaded.id, loaded.name, loaded.etag, loaded.data)
# loaded.delete()  # Delete the stored configuration when it is no longer needed.
```

Updating GETs the latest ETag, then sends one conditional PATCH. It recursively nulls stale readable mutable fields, including nested provider params; IDs, timestamps and resolved credential metadata are excluded. Credentials come from the builder. Switching an existing module to managed mode explicitly nulls `credential.fields`. Updates null omitted known credential-field names of the previous vendor before writing the desired fields, including alternate credential forms for the same vendor.

Agent PATCH uses JSON Merge Patch with If-Match. The SDK clears readable stale fields and known provider credential fields, and does not assume name-based upsert. Custom credential-field names and write-only headers cannot be reconstructed from GET; use a deliberate targeted [low-level update](../reference/v3.md#agents-five-operations) when retaining existing hidden credentials matters. Saved-agent update conflicts are surfaced without retry.

## Assign and discover inbound numbers

Create the SIP number in the same project before assignment, either through your provisioning workflow or `client.numbers.create(number=..., sip_trunk={"hostname": ...})`. Number registration details are in the [reference](../reference/v3.md#numbers-five-operations).

```python
support.assign_number("+12025550123", max_call_duration_ms=900000,
                      max_silence_duration_ms=30000)
assigned = support.list_numbers()
for number in assigned:
    print(number["number_id"], number["number"])
support.unassign_number("+12025550123")
```

Assignment accepts an E.164 string, a number ID (without assuming UUID format), or a v3 number dictionary with `number_id`. A leading `+` selects E.164 lookup. The lookup scans project number pages with `limit=100` and normalizes spaces, parentheses, periods and hyphens. Unknown numbers raise `NumberNotFoundError` naming the project.

An ID assignment costs one GET for its ETag and one PATCH of `inbound.agent_id`; E.164 resolution adds list requests. A 412 triggers one fresh GET and one retry, adding two requests. Policy options map directly to `inbound.call_policy` (`max_call_duration_ms`, `max_silence_duration_ms`, `end_call`, `transfer_enabled`, `transfer`). Unassignment sets `inbound.agent_id` to JSON null.

`list_numbers()` scans **every project number page** at 100 items per request, filters `inbound.agent_id == support.id`, and returns a list of matching wire dictionaries. It performs no per-number GETs. A scan costs one request per page and is not an atomic snapshot of concurrent assignment changes.

There is no reliable stored-agent session filter: the current session summary lacks `agent_id`, and detail provides only a potentially nonunique `agent_name`. Use project-wide `client.sessions.list(...)` / `.get(...)`; no guessed name-based `list_sessions()` helper is provided.

## Raw responses, pagination and conflicts

Normal methods return typed wire dictionaries from `agora_agent.v3.types`. The same methods under `.with_raw_response` return `.data`, `.headers`, `.etag`, `.status_code` and the underlying httpx `.response`.

```python
from agora_agent import PreconditionFailedError

response = client.agents.with_raw_response.get(agent_id=support.id)
if response.etag is None:
    raise RuntimeError("Server omitted ETag; refusing an unguarded update")
try:
    client.agents.update(agent_id=support.id, if_match=response.etag,
                            instructions="Updated support instructions")
except PreconditionFailedError as error:
    latest = error.latest()  # GET current data; does not repeat the write.
    print(error.status_code, error.reason, error.request_id, latest)

page = client.sessions.list(limit=20, status="running", channel="room")
if page["has_more"]:
    next_page = client.sessions.list(limit=20, status="running", channel="room",
                                       cursor=page["next_cursor"])
for number in client.numbers.iter_all(limit=100):
    print(number["number_id"])
```

`iter_pages()` yields complete pages with `data.count`, `data.list`, `has_more` and `next_cursor`; `iter_all()` yields their items. A missing or repeated continuation cursor raises `V3ApiError` with the page's 2xx status and `violation` set. Cursor state is opaque: keep the same filters on subsequent requests. `list()` itself fetches one page. Session reads default to running sessions at the backend; request a historical filter such as `status="stopped,failed"` or `status=["stopped", "failed"]` when needed. Iteration preserves the chosen filter rather than implicitly scanning every status.

A 412 raises `PreconditionFailedError`, a subclass of `V3ApiError` (and therefore of `ApiError`); other non-2xx responses, and 2xx responses that violate the API contract, raise `V3ApiError`. Both retain status, response headers and body and expose the server `detail` / `reason` and the `Agora-Request-Id` as `request_id`. `latest()` reloads the affected resource; a secret-key conflict reloads its set. It preserves authentication/context headers while stripping all SDK, per-request and HTTP-client default `If-Match`, `If-None-Match` and `Idempotency-Key` headers from the reload. It returns normal parsed data rather than a raw response. To obtain the new ETag for a deliberate retry, GET through `.with_raw_response` again.

## Handling errors

Every error a v3 operation raises, from `client.*` and from the AgentKit save, session and number helpers, derives from `AgoraV3Error` and belongs to exactly one category. Each category also inherits the built-in exception that code caught before, so existing handlers keep working.

| Exception | Also an instance of | Raised when | Typical response |
|---|---|---|---|
| `V3ValidationError` | `ValueError` | Input is rejected locally before any request: identifiers, bodies, secret names and references, `Idempotency-Key` values, unsupported builder fields, conflicting options. `UnsupportedFieldError`, `SecretRefNotSupportedError` and `NumberNotFoundError` are subclasses. | Fix the call; retrying fails again. |
| `V3ConfigurationError` | `ValueError` | The client is misconfigured: an `Area.CN` client without a v3 base URL, invalid `V3Options.base_url` / `AGORA_AGENTS_V3_BASE_URL`, internal or malformed client headers, missing authorization, HTTPX client `auth`. | Fix the deployment configuration. |
| `V3ConnectionError` | `ConnectionError` | The request did not complete: DNS, refused or reset connection, TLS, protocol error, aborted body. The `httpx` error is `__cause__`. | A write may or may not have been applied; read before retrying it. |
| `V3TimeoutError` | `V3ConnectionError`, `TimeoutError` | Connect, read, write or pool timeout. | As for connection errors. |
| `V3ApiError` | `ApiError` | Non-2xx responses and 2xx responses that violate the API contract (body that is not JSON, missing or repeated pagination cursor, missing `ETag` before a guarded update, session start without `agent_session_id`). Exposes `status_code` (the real status, 2xx included), `headers` (lower-case names), `body` (parsed JSON or text), `raw_body`, `detail`, `reason`, `request_id` and `violation` (set only for 2xx contract violations). | Branch on `status_code` / `reason`; quote `request_id` to support. |
| `PreconditionFailedError` | `V3ApiError` | HTTP 412 on a conditional write. | Call `latest()` and decide whether to retry. |

```python
from agora_agent import (AgoraV3Error, PreconditionFailedError, V3ApiError,
                         V3ConnectionError, V3ValidationError)

try:
    support = client.agents.get(agent_id=agent_id)
except V3ValidationError as error:   # bad input; nothing was sent
    print("invalid request:", error)
except V3ConnectionError as error:   # includes V3TimeoutError
    print("network failure:", error, "caused by", repr(error.__cause__))
except PreconditionFailedError as error:
    print("stale ETag; latest is", error.latest())
except V3ApiError as error:
    print(error.status_code, error.reason, error.detail, error.request_id)
except AgoraV3Error as error:        # V3ConfigurationError: fix the deployment
    print("v3 client misconfigured:", error)
```

Messages never include tokens, credentials or `Authorization` values. Python's own `TypeError` for an unknown keyword argument, and the `TypeError` raised when `save()` / `save_async()` receive the other client kind, are not wrapped. Session-handle state errors (`RuntimeError`, and `NotImplementedError` for operations that stored or ephemeral sessions do not support) are unchanged. v2 and generated (non-v3) resources keep raising plain `ApiError`, `ValueError` and `httpx` exceptions.

## Async applications

Use `AsyncAgora`, the same low-level keyword arguments, and `await agent.save_async(...)`. The saved handle is `AsyncSavedAgent`; `get`, `update`, `delete`, `assign_number`, `unassign_number` and `list_numbers` are awaitable. `with_variable` and the vendor builders stay local and synchronous.

```python
import os
from agora_agent import Agent, AsyncAgora, AsyncSavedAgent, Area, V3Options

async def inspect_stored_agent(agent_id: str):
    client = AsyncAgora(
        area=Area.US, app_id=os.environ["AGORA_APP_ID"],
        app_certificate=os.environ["AGORA_APP_CERTIFICATE"],
    )
    support = await AsyncSavedAgent.get(client, agent_id)
    numbers = await support.list_numbers()
    async for page in client.sessions.iter_pages(limit=20, status="running"):
        print(page["data"]["count"])
    return support, numbers

# With a fully configured Agent bound to AsyncAgora:
# support = await agent.save_async(name="Support")
# support = await support.update(agent)
# await support.assign_number("+12025550123")
# await support.unassign_number("+12025550123")
# await support.delete()
```

Use `await error.latest()` after an async 412. `save()` requires an `Agora` client; `save_async()` requires `AsyncAgora`. Passing the other client kind raises `TypeError` before saving.

<a id="compatibility-and-backend-limits"></a>

## Compatibility and limits

`with_variable` returns a new builder. Names match `^[a-z][a-z0-9_]{0,63}$`; supported types are `str`, `int`, `float`, `bool`, `date`, `datetime`; `extract=True` requires a nonempty description (at most 2,000 characters). `options`, when supplied, contains 1–100 unique primitive values: equivalent numbers such as `1` and `1.0` count as duplicates, while `True`, `1`, and `"1"` remain distinct JSON types. `secret_ref(set_name, key)` validates 1–64 letters, digits, underscores per component and returns `$secrets.<set>.<key>`. It creates a reference, not a secret value.

The central mapper reuses existing vendor configs. Agent instructions map to `instructions`. User and assistant history maps to `messages`. Provider keys become `{mode: "byok", fields: {<vendor-field>: ...}}`; for example OpenAI uses `api_key`, Microsoft ASR uses `key`, and Amazon ASR uses `access_key_id` / `secret_access_key`. Multipart Amazon and Google credentials retain their vendor field names. Saving BYOK configuration requires explicit `$secrets.<set>.<key>` references; ephemeral session start also accepts inline values. The SDK never auto-stores keys. Absent keys select `managed`. Cascaded turn detection, supported text greetings, silence settings and filler words are converted to the v3 format. A managed MiniMax TTS preset model is retained in `tts.params.model`.

For cascaded deployment, `with_turn_detection({"language": "de-DE"})` sets `pipeline.asr.language`; otherwise the configured vendor language is used. AssemblyAI, Google, Microsoft, Sarvam and Speechmatics retain the provider language separately in `params.language`. Ares defaults to `en-US`. An explicit interaction language without an STT vendor uses the existing managed `ares` fallback, without inventing a URL; managed modules omit URLs and let the server select the endpoint. A partial builder with neither STT nor an interaction language keeps ASR absent.

`pipeline.turn_detection.start_of_speech` accepts `interrupt_duration_ms` (120–1200, server default 160; shorter speech is ignored) and `prefix_padding_ms` (0–5000, server default 800; audio kept from before the detected start so speech is not clipped) for both `type: "vad"` and `type: "semantic"`. Set these values directly on the boundary.

```python
agent = agent.with_turn_detection({"start_of_speech": {
    "type": "semantic", "interrupt_duration_ms": 240, "prefix_padding_ms": 600,
}})
```

Out-of-range values raise `V3ValidationError` before any request. The SDK sends only the fields you set; omitted fields use the server defaults.

| Constraint | Current behavior |
|---|---|
| Builder fields without stored-agent equivalents | One `UnsupportedFieldError.fields` list before network access: SAL and pipeline IDs |
| Value-valued `template_variables` | Rejected; use `with_variable` definitions |
| Unmapped multipart credentials, numeric v2 TTS `skip_patterns`, unmappable deprecated turn/greeting settings | Rejected rather than guessed or silently omitted |
| Number policies | Inbound `end_call` (including `on_voicemail`), `max_call_duration_ms`, `transfer_enabled`/`transfer` rules, and IPv4/CIDR/`*` `allowed_ips` are supported; SIP password references are not supported |
| Writes and retry options | All low-level writes disable automatic retries, even when `max_retries` is requested; assignment has only its explicit one-conflict retry |
| Agent and number creation | Agent and number creation do not support idempotency keys and reject explicit key arguments/headers. Secret set creation (`POST /secrets`) supports an optional `Idempotency-Key` header |
| Routing | v3 requests use the production host unless you set an origin. `Area.CN` clients must set one, because v3 supports global regions only |
| Session controls and analysis helpers | PATCH supports token, messages and LLM/MLLM params; `:speak`, `:inject`, and `:interrupt` return typed `SessionActionReceipt` responses. `session.history()` returns the live `SessionHistory` window while the session is running. The v2 `get_history()` and turn analytics helpers aren't available on v3 sessions |

The origin override applies only to v3 resources.

## Maintainer provenance

[OpenAPI JSON](../../openapi.json) is the generation input, and [openapi.yaml](../../openapi.yaml) is the same contract as YAML. Run `python3 scripts/generate-v3-preview.py` to regenerate TypedDict wire models, sync/async resources and the packaged `src/agora_agent/v3/openapi.json` snapshot, then run Homebrew Ruff on generated Python. Transport, validation and AgentKit mapping are handwritten. All are protected by `.fernignore`; the output comes from a local script, **not Fern**. Campaign retry fields have been removed from the current contract; no retry algorithm is implemented.

See [the v3 source](../../src/agora_agent/v3/client.py), [wire schemas](../../src/agora_agent/v3/types.py), [AgentKit mapping](../../src/agora_agent/agentkit/v3.py), and [offline contract tests](../../tests/custom/test_v3_preview.py). Preserve `.fernignore` protection when integrating a future canonical Fern namespace.

## Compatibility names

Saved handles start sessions by ID. Inline agents start ephemeral sessions.


## Session idempotency

Session starts accept a 1–256 character visible ASCII `Idempotency-Key`. After an uncertain outcome, list sessions before retrying with the same key. A duplicate returns `409 IdempotencyKeyConflict` without the original response. The API does not guarantee campaign idempotency. Check campaign state before retrying a write.

After an idempotent start succeeds, use a new session handle and a new key for a genuinely new session. Restarting the same successful handle with its old explicit key is rejected locally because the key already identifies a session. An initial failed/unknown request without a returned ID may retry on the same handle with the original key.
