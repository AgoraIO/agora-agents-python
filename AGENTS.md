# SDK maintenance

This branch, `release/v2.x`, maintains **v2** of the SDK. v3 is on `main`.

- Target v2 fixes at `release/v2.x`, never `main`. Don't merge `main` into this branch.
- Keep changes compatible with existing v2 code. Breaking changes and v3 features belong in v3.
- If v3 has the same problem, open a separate pull request against `main` and adapt the fix to the v3 API.
- When generating SDK code with Fern, set the target branch to `release/v2.x`.
- Read [RELEASING.md](RELEASING.md) before changing versions or tags. Pushing a `v*` tag starts a release, so get a maintainer's approval first.
