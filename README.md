# workflows

Shared GitHub Actions reusable workflows for mikejhill repositories.

| Workflow | Purpose |
| --- | --- |
| [`release-please.yml`](.github/workflows/release-please.yml) | Version and changelog: runs Release Please as the release identity, keeps the release PR current, optionally arms auto-merge |

## release-please.yml

The default-branch half of the release model: every push to the default branch opens or updates one release PR; merging it creates the `vX.Y.Z` tag and a draft GitHub Release as the release identity. The identity's tag push starts the caller's own tag run, which builds once from the tagged commit, attests, attaches files and publishes. This workflow never builds or publishes.

### Call it

```yaml
jobs:
  release-please:
    if: >-
      github.event_name == 'push' && github.ref_type == 'branch' &&
      github.ref_name == github.event.repository.default_branch
    uses: mikejhill/workflows/.github/workflows/release-please.yml@<sha> # vX.Y.Z
    permissions:
      contents: read
      pull-requests: read
    with:
      app-client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
      auto-merge: ${{ vars.RELEASE_AUTO_MERGE == 'true' }}
    secrets:
      RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
```

A caller skeleton, with placeholders for the tag-run jobs it keeps, is in [`examples/release.yml`](examples/release.yml). The caller must grant at least `contents: read` and `pull-requests: read`; every write uses the release identity's token, not `GITHUB_TOKEN`.

| Input | Default | Meaning |
| --- | --- | --- |
| `identity` | `app` | `app` (release App) or `pat` (`RELEASE_PLEASE_TOKEN`). A missing credential fails the run; there is no `GITHUB_TOKEN` fallback |
| `app-client-id` | `''` | The release App's client ID, from the repository variable `RELEASE_APP_CLIENT_ID` |
| `auto-merge` | `false` | Arm auto-merge on the release PR at the head this run validated |
| `tag-run` | `true` | The caller builds and publishes from the tag's own run: the config must set `"draft": true` and `"force-tag-creation": true`. `false` where the tag is the whole release |
| `environment` | `main` | Caller environment holding the credential |
| `config-file` | `release-please-config.json` | Release Please config |
| `manifest-file` | `.release-please-manifest.json` | Release Please manifest |

Secrets (pass by name, not `secrets: inherit`): `RELEASE_APP_PRIVATE_KEY` or `RELEASE_PLEASE_TOKEN`.
Outputs: `release_created`, `tag_name`, `version`, `pr_number`, `auto_merge_armed`.

The config must define exactly one package, `"."` (the run fails otherwise): Release Please prefixes outputs of other packages and names their branches differently.

The release PR is touched (updated, armed) only when the release identity opened it, from this repository's `release-please--branches--<default branch>`, into the default branch. Auto-merge is armed only for the head the run validated: the previous head merged with the pushed commit. A failed arming is retried on the next push.

### Caller repository setup

- **Release Please config** with one root package, `"draft": true` and `"force-tag-creation": true`, and a `.release-please-manifest.json` holding the current version (`{ ".": "0.1.0" }`).
- **Environment** `main`, deployment branches limited to the default branch, holding `RELEASE_APP_PRIVATE_KEY`. The called job declares the environment, so the caller's environment secret resolves there; a caller job cannot declare it.
- **Variables** `RELEASE_APP_CLIENT_ID`, and `RELEASE_AUTO_MERGE=true` where release PRs merge themselves.
- **Release App** installed on the repository (Contents, Pull requests, Issues: read and write).
- **Actions policy**: if the repository allows only selected actions, allow `mikejhill/workflows/.github/workflows/*`, `googleapis/release-please-action@*` and `actions/create-github-app-token@*`. If it limits which actors may run privileged workflows, allow the release App.
- **Rulesets**: tag creation on `refs/tags/v*` with only the release App as bypass actor; with auto-merge, a "Release branch writer" ruleset that lets only the App write `release-please--branches--*`.
- **Auto-merge** allowed on the repository, and the default branch requiring the aggregate CI check, when `RELEASE_AUTO_MERGE` is on.

### Not shared

- **Build, attest and publish** stay in each caller's tag run: they are per-ecosystem, and PyPI trusted publishing binds to the caller's own workflow file.
- **Dependabot auto-merge** stays a per-repository workflow by design.

## Versioning

Releases follow Conventional Commits through Release Please. Callers pin a release's full commit SHA with the version as a comment; Dependabot's `github-actions` updates bump the pin. A change to an input, secret or output that breaks callers is a major release.

## Development

```sh
pip install -r .github/ci/requirements.txt
actionlint && actionlint examples/*.yml && zizmor . && .github/ci/check-pins.sh
```

Every `uses:` is SHA-pinned with a version comment, because callers run these pins.
