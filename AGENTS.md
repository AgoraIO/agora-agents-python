# SDK maintenance

## Working on v3

Start with the [repository card](docs/ai/L0_repo_card.md). Follow the relevant links for your change. Read the [AgentKit design decisions](docs/ai/L2/agentkit-design-decisions.md) before changing AgentKit behavior. Keep the public guides, request tests and this record aligned.

## Release branches

- Keep `main` stable. Open the consolidated `release/v3-platform` PR directly against `main`. Use a dedicated worktree for release work.
- Maintain v2 fixes on `release/v2.x`, which starts at the published `v2.21.0` tag. Target maintenance PRs there. Review relevant provider fixes against the Platform contract before porting them to v3.
- Check package versions, publishing workflows and distribution channels before creating a tag. Pushing a version tag can publish packages.
- Before retiring a branch, verify its changes are preserved and check open PR bases, installation instructions, GitHub Actions and Fern targets.

Match the Git tag to the package version, such as `v3.0.0` for `3.0.0` or `v3.0.0-beta.1` for `3.0.0b1`. Keep the hyphen in beta tags, because the release workflow uses it to mark a prerelease. Run `python scripts/check_release_workflow.py --tag v3.0.0` first.
