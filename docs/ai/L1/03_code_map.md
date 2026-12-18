# Code map

| Change | Start here |
| --- | --- |
| Agent options | [Builder](../../../src/agora_agent/agentkit/agent.py) |
| Saved handles and mapping | [Persistence](../../../src/agora_agent/agentkit/v3.py) |
| Model adapters | [Vendors](../../../src/agora_agent/agentkit/vendors/) |
| Session state and retrieval | [Handle](../../../src/agora_agent/agentkit/agent_session.py) and [tests](../../../tests/custom/test_session_retrieval.py) |
| Stop method | [Resource](../../../src/agora_agent/v3/client.py) and [request tests](../../../tests/custom/test_v3_preview.py) |
| Request schema | [Compatibility JSON](../../../openapi.json) and [public YAML](../../../openapi.yaml) |
| Build checks | [CI](../../../.github/workflows/ci.yml) and [Fern exclusions](../../../.fernignore) |
