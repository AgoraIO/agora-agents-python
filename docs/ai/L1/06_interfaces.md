# Interfaces

| Intent | Python expression |
| --- | --- |
| Save once | `agent.save(name="Ada")` |
| Refresh by saved agent ID | `SavedAgent.get(client, agent_id)` |
| Read the current snapshot locally | `saved.data` |
| Retrieve a session handle | `AgentSession.get(client, session_id)` |
| Read status directly | `client.sessions.get(agent_session_id=session_id)` |
| Request a stop | `client.sessions.stop(agent_session_id=session_id)` |

Expressions assume an authenticated project client. Handle errors and persist the two IDs separately. See the [resource reference](../../reference/v3.md) and [session notes](../L2/session-lifecycle.md).
