# AgentKit design decisions

Read before changing builder ownership, aliases or defaults. The Go, Python and TypeScript SDKs share these decisions.

## Configuration and identity

Use `create_session` on a builder to supply inline configuration and on a saved handle to reference its ID. This single choice replaces duplicate ephemeral factories. Saving persists configuration without starting a process, so we removed deployment terminology. Reading `saved.data` performs no I/O. Refresh by ID after another writer changes the agent. Earlier snapshots remain unchanged.

## Prompts and history

Instructions and text greeting belong to the agent. Compose prompt variants before calling the builder. An append helper would hide ordering and make repeated application ambiguous. `with_messages` replaces all initial messages. An empty list clears history. This keeps prompts and history portable across provider changes. Audio URL greeting options were removed. Set failure message, history limit, function tools and MCP servers on the appropriate model.

## Turn behavior

For cascaded speech, set start and end independently to `semantic`, `vad` or `manual`. The toolkit sends `manualSOS` and `manualEOS` over automatically enabled RTM. Put interruption under turn detection. With interruption off, `when_off` selects `append` or `ignore` for user speech. That API value has no connection to prompt composition.

The silence builder prompts a participant. A call policy can hang up after silence. Lifecycle idle timeout measures participant absence. Keep the three controls separate. Filler words default to enabled when configured. Keep an optional trigger mode with the wait interval. A supplied trigger defaults to `fixed_time`. Honor explicit false. The wire key is `filler_words.enabled`.

## Regions and v2

- v2 on `release/v2.x` is a long-term maintained line. It still receives fixes, and projects in the CN Console region may stay on it indefinitely. Never call it temporary or on its way out, and keep its area routing stable.
- v3 uses one general host, `https://agents.api.agora.io`, that serves every region. Don't add region- or country-specific hosts.
- Keep the CN vendors in the v3 SDK so one codebase can support CN when v3 is available there. Until then, selecting `Area.CN` raises a `V3ConfigurationError` that points developers to SDK v2.21, so no request reaches the global host by mistake. See the base URL check in [v3/_transport.py](../../../src/agora_agent/v3/_transport.py). Don't remove the vendors or the error.
- Future v3 regions will be country-level, not v2's US, EU, AP and CN areas. When product announces one, add it as a new v3 region option with the hostname and supported vendors product provides. Don't map it onto `Area`, and don't add regions, hosts or vendor lists that haven't been announced publicly.
- Public text, including docs, comments and tests, never names a region or country that hasn't been announced. The CN area is already public.

See [session defaults](session-lifecycle.md) and [model constraints](provider-integration.md).
