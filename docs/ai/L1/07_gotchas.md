# Gotchas

- A saved agent name is not unique. Saving per invitation creates extra agents. Keep the returned ID.
- An active handle can finish locally before the remote session ends. Check status by session ID.
- The bundled API snapshots can lag the v3 API contract. A passing suite proves only the exercised requests. Verify response shapes and units before replacing a snapshot.
- A server `idle` session is `starting` locally. The local `idle` means that nothing has started.
- A missing field in a response can mean write-only data. Replacing a whole SIP trunk without its authentication can remove configured credentials.
- See [the migration checklist](../L2/v2-v3-migration.md) before reusing older examples.
