# GrillMe decisions

Read before changing builder ownership, aliases or defaults. These are the Python consequences of the shared decisions in the Fern configuration repository.

## Configuration and identity

Use `create_session` on a builder to supply inline configuration and on a saved handle to reference its ID. This single choice replaces duplicate ephemeral factories. Saving persists configuration without starting a process, so we removed deployment terminology. Reading `saved.data` performs no I/O. Refresh by ID after another writer changes the agent. Earlier snapshots remain unchanged.

## Prompts and history

Instructions and text greeting belong to the agent. Compose prompt variants before calling the builder. An append helper would hide ordering and make repeated application ambiguous. `with_messages` replaces all initial messages. An empty list clears history. This keeps prompts and history portable across provider changes. Audio URL greeting options were removed. Set failure message, history limit, function tools and MCP servers on the appropriate model.

## Turn behavior

For cascaded speech, set start and end independently to `semantic`, `vad` or `manual`. The toolkit sends `manualSOS` and `manualEOS` over automatically enabled RTM. Put interruption under turn detection. With interruption off, `when_off` selects `append` or `ignore` for user speech. That API value has no connection to prompt composition.

The silence builder prompts a participant. A call policy can hang up after silence. Lifecycle idle timeout measures participant absence. Keep the three controls separate. Filler words default to enabled when configured. Keep an optional trigger mode with the wait interval. A supplied trigger defaults to `fixed_time`. Honor explicit false. The wire key is `filler_words.enabled`.

See [session defaults](session-lifecycle.md) and [model constraints](provider-integration.md).
