# Python v3 verification

December 17, 2026 release worktree. Mypy found no issues in 404 files. All 1,136 pytest cases passed against the local source. The environment reported dependency deprecations and a test returning a value. No live traffic was used. All 62 local Markdown links from the AI docs and AGENTS.md resolved.

| Question | Where to verify |
| --- | --- |
| What does a builder start after save? | [Configuration and identity](L2/agentkit-design-decisions.md) explains why it stays inline. |
| Can an application stop after restart? | [Session lifecycle](L2/session-lifecycle.md) gives the direct call and pending state. |
| Which credential is required for PSTN? | [Authentication](L1/08_security.md) separates customer keys from RTC tokens. |
| Where do model options go? | [Provider integration](L2/provider-integration.md) distinguishes cascaded and realtime options. |
| How should a v2 sample change? | [Migration](L2/v2-v3-migration.md) covers the request, IDs and update rules. |

The compatibility audit matched 32 of 35 routes. Speak, inject and interrupt are missing. Start response codes, session ordering and secret creation headers also differ. The engineering contract and public snapshots still require reconciliation. Follow [setup](L1/01_setup.md) to reproduce the SDK checks.
