# Conventions

Mirror synchronous and asynchronous entry points. Pair `save_async` with `AsyncSavedAgent.get` and `create_async_session`. Preserve the difference between omitted fields and `None` in patches.

Keep public names idiomatic and preserve wire field names. Separate session options from the agent builder. Avoid secondary aliases for the same operation. When updating a default, test absence, explicit disablement and the configured value. The [decision record](../L2/agentkit-design-decisions.md) explains why these cases differ.
