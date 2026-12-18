# GPT Live v3

GPT Live targets `gpt-live-1` on `/v1/live/sessions` through the production gateway. Existing imports from `agora_agent.agentkit.preview` remain supported as compatibility aliases.

<!-- snippet: fragment -->
```python
from agora_agent import Agent, OpenAIGPTLive

agent = Agent(client=client).with_instructions("You are a helpful assistant. Keep responses concise.").with_mllm(OpenAIGPTLive(
    api_key=openai_key,
    voice="cedar",
    tool_enabled=True,
    output_idle_end_ms=600,
    input_idle_end_ms=1500,
    mcp_servers=[{"name": "lookup", "endpoint": "https://tools.example/mcp"}],
))
```

## Request placement

The following fragment shows a saved agent using an MCP server. Supply the key through a secret reference. An ephemeral session can also use the key directly.

```json
{
  "pipeline": {
    "mode": "realtime",
    "mllm": {
      "vendor": "openai_gpt_live",
      "model": "gpt-live-1",
      "credential": {"mode": "byok", "fields": {"api_key": "$secrets.prod.openai"}},
      "params": {"voice": "cedar", "tool_enabled": true},
      "mcp_servers": [{
        "name": "lookup",
        "endpoint": "https://tools.example/mcp",
        "transport": "streamable_http"
      }]
    }
  }
}
```

## Silence and backend rollout

Use `with_silence` for cascaded agents. GPT Live handles endpointing internally.

## Compatibility options

The supplied backend contract marks custom voice objects, `responses_params`, and first-class context management as pending PR #1522. The SDK does not expose typed options for those fields. Use raw params only once your target backend supports that PR. Until then, context management is reachable via `session_params.context_management`.

`session_params` cannot override `model`, `delegation`, `audio`, `instructions`, `prompt`, or `input`; put modelled values in their dedicated options instead. Unknown session fields may still be rejected by the alpha API. Delegation and voice are fixed for a session: apply changes when creating a new session. See the [vendor reference](../reference/vendors.md) for every option and provider default.
