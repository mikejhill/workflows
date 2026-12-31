# Agent instructions

Shared reusable GitHub Actions workflows. Every caller runs what is merged here, with its release credential.

- Run `actionlint && actionlint examples/*.yml && zizmor . && python .github/ci/check_pins.py && python .github/ci/test_require_ci.py` before every commit.
- Pin every `uses:` to a full commit SHA with a `# vX.Y.Z` comment.
- Keep inputs, secrets and outputs backward compatible; a breaking change is a `feat!:` major release and needs caller PRs.
- Keep the README tables in step with the workflow's interface.
- PR titles are Conventional Commits; they drive the changelog and version. Never edit `CHANGELOG.md` or tag by hand.
