---
sidebar_position: 10
title: Early Access Providers
description: Provider availability in v3 and the imports kept for compatibility.
---

<a id="preview-endpoint"></a>

# Early Access Providers

v3 sessions use the standard v3 endpoint. They don't use the preview gateway that v2.21 selected for some providers, and this version doesn't include those early access providers.

OpenAI GPT Live, Gemini STT, Gemini Live 3.8 and Gemini TTS are available without early access. Imports from `agora_agent.agentkit.preview` still work and return the same classes as the package root.

```python
from agora_agent import Agent, OpenAIGPTLive

session = (
    Agent(client)
    .with_instructions("Be concise").with_mllm(OpenAIGPTLive(api_key=openai_api_key))
    .create_session(channel="demo", agent_uid="1", remote_uids=["100"])
)
session_id = session.start()
```
