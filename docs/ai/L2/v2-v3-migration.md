# Migration checklist

Read before porting v2 code. Start with the [public migration guide](../../guides/v3-api-preview.md).

- Replace join payloads with an agent configuration and transport. Expose project resources directly. Do not retry rejected v3 requests against v2.
- Use `create_session` and retain the runtime ID returned by start. Keep RTC examples ephemeral. Show `agent.save(name="Ada")` as a separate one-time step outside the invitation handler.
- Move prompts, greetings and initial messages off the model. Remove legacy RTM switches and wildcard subscribers. Move labels and lifetime settings to the run.
- Use saved secret references for persisted BYOK configuration. Keep App Certificate authentication for RTC. Use REST customer keys for PSTN.
- For runtime message changes include the original system instruction if it must survive. Send complete replacement provider parameters. For saved agent patches preserve explicit null deletions.
- Test [direct session recovery](../../../tests/custom/test_session_retrieval.py) and [bodyless stop](../../../tests/custom/test_v3_preview.py). Do not assume speak, inject or interrupt support from v2 examples. Confirm those actions separately before documenting them as implemented.
