# Provider integration

Read before adding a model, vendor option or EAP route.

1. Check the [vendor adapters](../../../src/agora_agent/agentkit/vendors/) and existing model builders. Compare v2.21 additions against the actual v3 schema. Provider support and gateway entitlement are separate questions.
2. Put cascaded options under ASR, LLM or TTS. Realtime uses `pipeline.mode = realtime` and `pipeline.mllm`. Keep cascaded speech controls out of realtime. The engineering union lists OpenAI, Azure, Gemini, Vertex AI, OpenAI GPT Live and xAI. Check RTC and entitlement limits for Gemini preview models.
3. Map secrets through `secret_ref` for saved agents. Keep non-secret vendor options in provider parameters. Test managed, saved BYOK and inline credentials as applicable. Check both requests and redacted responses.
4. For EAP, verify the assigned endpoint and project access. The SDK cannot infer the model from a saved ID. The proposed US preview routing belongs in Platform. Never infer region or forward arbitrary internal headers. Track unresolved cases in the Fern repository's `platform/EAP.md`.

See [BYOK](../../guides/byok.md) and [realtime models](../../guides/mllm-flow.md).
