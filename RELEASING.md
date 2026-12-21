# Releasing v2

This branch releases **v2** of the SDK. The steps for v3 are in `RELEASING.md` on [`main`](https://github.com/AgoraIO/agora-agents-python/blob/main/RELEASING.md).

| Line | Branch | Tags | Changes allowed |
|---|---|---|---|
| v2 | `release/v2.x` | `v2.x.y` | Fixes and small compatible additions |
| v3 | `main` | `v3.x.y` | Current development |

Never merge one branch into the other. If a fix belongs in both, open a pull request for each. The two versions use different APIs, so adapt the fix instead of copying it.

## Before you tag

**Pushing a `v*` tag starts the release, and a published version can't be replaced.** Coding agents must get a maintainer's approval before creating or pushing a tag.

1. Merge the fix into `release/v2.x` through a pull request.
2. In a release pull request, add a dated `## [v2.21.1]` section to `changelog.md` and update the version in:

- `pyproject.toml`
- `compat/agora-agent-server-sdk/pyproject.toml`: the version and the `agora-agents` range, for example `>=2.21.1,<3.0.0`
- `src/agora_agent/core/client_wrapper.py`: both version headers

3. Run the checks:

```sh
poetry run python scripts/check_release_workflow.py
poetry run mypy .
poetry run pytest tests/custom
```

4. Merge the release pull request and wait for CI to pass on `release/v2.x`.

## Tag the release

Replace `v2.21.1` with your version. Check that the first command's output is the release commit before you go on.

```sh
git fetch origin && git log -1 --oneline origin/release/v2.x
git tag -s v2.21.1 origin/release/v2.x -m "v2.21.1"
git push origin v2.21.1
```

## What gets published

- The tag publishes to PyPI. People on `agora-agents<3` get the patch.
- While v3 is only a beta, a plain `pip install agora-agents` also gets it. Once v3 is stable, that command installs v3.
- Once a stable v3 exists, the GitHub release isn't marked "Latest".

## After the release

Check that the release workflow passed, the GitHub release has the right notes, and a fresh install gets the version you expect.
