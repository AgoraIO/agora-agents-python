# Session lifecycle

Read when changing start, stop or recovery.

| Operation | Identity and body |
| --- | --- |
| POST `/sessions/ephemeral` | Inline `agent` and `transport` (returns `201` `Session`) |
| POST `/sessions` | Saved `agent_id` and `transport` (returns `201` `Session`) |
| GET `/sessions/{agent_session_id}` | Read the individual run (`Session`, lowercase status) |
| POST `/sessions/{agent_session_id}:speak` | Speak `text` with `if_busy` / `interruption` (`SessionActionReceipt`) |
| POST `/sessions/{agent_session_id}:inject` | Inject `messages` with `if_busy` / `interruption` (`SessionActionReceipt`) |
| POST `/sessions/{agent_session_id}:interrupt` | No body. Interrupt current output (`SessionActionReceipt`) |
| GET `/sessions/{agent_session_id}/history` | Read the conversation window (`SessionHistory`). `status` is any `SessionStatus`, `start_ts` is Unix seconds, `items` may be empty. Keep the response open to additive fields. `403 HistoryDisabled`, `404 TaskNotFound`, `409 TaskNotRunning` |
| POST `/sessions/{agent_session_id}:stop` | No body. Returns `Session` (`stopping` or `stopped`). |

Use `AgentSession.get(client, session_id)` to resume control after restart. If the ID is known, `client.sessions.stop(agent_session_id=session_id)` needs no preceding list or get. A local stop transition or a successful response can precede remote completion. The returned status may be `stopping`. Poll by ID if completion matters. Check status casing at the adapter boundary. Preserve 404 and 409 reasons. A timeout does not establish completion, so a failed stop keeps the session ID and stays retryable. Restarting after `stopping` or a failed stop looks up the previous session first.

For an unknown ID, narrow the list by channel, status and start time and follow opaque cursors. Phone sessions have no RTC channel. Never stop the first result on a name match. Reconcile an ambiguous start before retrying and reuse its idempotency key.

Keep labels on the session or individual call. Set audio scenario, encryption and geofence only on RTC. Pass exactly one subscriber. AgentKit idle and maximum durations are seconds. The wire uses milliseconds. Graceful stop is off when omitted. Supplying options enables it by default. Preserve explicit false and zero milliseconds. Omit retention to keep 30 days. Explicit `none` disables extraction.

AgentKit `session.history()` checks only that the session has an ID. It does not gate on local status, so the server decides availability and retained history can arrive later without an SDK change.

See the [stop request test](../../../tests/custom/test_v3_preview.py), [retrieval test](../../../tests/custom/test_session_retrieval.py) and [history test](../../../tests/custom/test_v3_session_history.py).
