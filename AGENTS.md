# SDK maintenance

## Working on v3

Start with the [repository card](docs/ai/L0_repo_card.md). Follow the relevant links for your change. Read the [AgentKit design decisions](docs/ai/L2/agentkit-design-decisions.md) before changing AgentKit behavior. Keep the public guides, request tests and this record aligned.

## Release branches

- `main` is v3. `release/v2.x` is v2, a long-term maintained line that still receives fixes. Check which one a change belongs to before you branch.
- Read [regions and v2](docs/ai/L2/agentkit-design-decisions.md#regions-and-v2) before changing hosts, areas or regional vendors.
- Target v2 fixes at `release/v2.x` and never merge one branch into the other. If a fix belongs in both, open a pull request for each and adapt it to that version's API.
- Read [RELEASING.md](RELEASING.md) before changing versions or tags. For a v2 release, follow the `RELEASING.md` on `release/v2.x`. Pushing a `v*` tag starts a release, so get a maintainer's approval first.
- Before retiring a branch, verify its changes are preserved and check open PR bases, installation instructions, GitHub Actions and Fern targets.
