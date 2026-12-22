# SDK maintenance

This branch, `release/v2.x`, maintains **v2** of the SDK. v3 is on `main`.

- Target v2 fixes at `release/v2.x`, never `main`. Don't merge `main` into this branch.
- Keep changes compatible with existing v2 code. Breaking changes and v3 features belong in v3.
- v2 is maintained long term: some customers stay on v2 indefinitely. Describe it as still receiving fixes, never as deprecated, sunset or temporary.
- Keep v2 area routing (`US`, `EU`, `AP`, `CN`) and its hosts stable.
- v3 uses one general host for all regions. Future v3 regions are added on `main` as new v3 options, not mapped onto the v2 area model, so don't add v3 regions or hosts here.
- If v3 has the same problem, open a separate pull request against `main` and adapt the fix to the v3 API.
- When generating SDK code with Fern, set the target branch to `release/v2.x`.
- Read [RELEASING.md](RELEASING.md) before changing versions or tags. Pushing a `v*` tag starts a release, so get a maintainer's approval first.
