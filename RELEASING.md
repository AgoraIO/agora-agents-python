# Releasing v3

This branch releases **v3** of the SDK. The steps for v2 are in `RELEASING.md` on [`release/v2.x`](https://github.com/AgoraIO/agora-agents-python/blob/release/v2.x/RELEASING.md).

| Line | Branch | Tags | Changes allowed |
|---|---|---|---|
| v2 | `release/v2.x` | `v2.x.y` | Fixes and small compatible additions |
| v3 | `main` | `v3.x.y` | Current development |

Never merge one branch into the other. If a fix belongs in both, open a pull request for each. The two versions use different APIs, so adapt the fix instead of copying it.

## Before you tag

**Pushing a `v*` tag starts the release, and a published version can't be replaced.** Coding agents must get a maintainer's approval before creating or pushing a tag.

1. Merge the fix into `main` through a pull request.
2. In a release pull request, add a dated `## [v3.0.0-beta.2]` section to `changelog.md` and update the version in:

- `pyproject.toml`
- `compat/agora-agent-server-sdk/pyproject.toml`: the version and the `agora-agents` range, for example `>=3.0.0b2,<4.0.0`

The version headers read the installed package version, so they need no change.

3. Run the checks:

```sh
poetry run python scripts/check_release_workflow.py --tag v3.0.0-beta.2
poetry run mypy .
poetry run pytest tests/custom
```

4. Merge the release pull request and wait for CI to pass on `main`.

## Tag the release

Replace `v3.0.0-beta.2` with your version. Check that the first command's output is the release commit before you go on.

```sh
git fetch origin && git log -1 --oneline origin/main
git tag -s v3.0.0-beta.2 origin/main -m "v3.0.0-beta.2"
git push origin v3.0.0-beta.2
```

## What gets published

- The tag publishes to PyPI. pip skips betas unless someone asks for one.
- Python writes betas as `3.0.0b2`, but the Git tag must be `v3.0.0-beta.2`. The hyphen makes GitHub mark it as a prerelease.
- Don't publish a stable `3.0.0` without a maintainer's decision. It becomes the default install for everyone who hasn't pinned v2.

## After the release

Check that the release workflow passed, the GitHub release has the right notes, and a fresh install gets the version you expect.
