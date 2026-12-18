# Architecture

A [configuration](../../../src/agora_agent/agentkit/agent.py) holds instructions, greeting, initial messages and model builders. [Mapping](../../../src/agora_agent/agentkit/v3.py) produces the provider and credential fields. Saving creates a server resource and returns a snapshot. A session can be started directly from either handle.

The [project client](../../../src/agora_agent/pool_client.py) binds credentials. [Session state](../../../src/agora_agent/agentkit/agent_session.py) tracks one execution. The [HTTP layer](../../../src/agora_agent/v3/_transport.py) owns transport concerns. Keep provider serialization out of the HTTP layer. Trace an invitation from `create_session` to the final HTTP request in [these tests](../../../tests/custom/test_v3_preview.py).

See [why these boundaries exist](../L2/agentkit-design-decisions.md).
