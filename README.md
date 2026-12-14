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
| `auto-merge` | `false` | Arm auto-merge on the release PR at the head this run validated; `false` turns off auto-merge left on it |
| `tag-run` | `true` | The caller builds and publishes from the tag's own run, so the root package's effective config (package keys override top-level ones) must set `"draft": true`, `"force-tag-creation": true` and `"include-component-in-tag": false`, and must not set `"include-v-in-tag": false` or `"skip-github-release": true`. `false` where the tag is the whole release |
| `environment` | `main` | Caller environment holding the credential |
| `config-file` | `release-please-config.json` | Release Please config |
| `manifest-file` | `.release-please-manifest.json` | Release Please manifest |

| Secret | When |
| --- | --- |
| `RELEASE_APP_PRIVATE_KEY` | `identity: app`; stored in the caller's environment, passed by name (not `secrets: inherit`) |
| `RELEASE_PLEASE_TOKEN` | `identity: pat`; a fine-grained PAT scoped to the repository (Contents, Pull requests, Issues: read and write), stored and passed the same way. The PAT acts as its user, so the tag and release-branch rulesets must let that user's repository role through instead of an App |

| Output | Value |
| --- | --- |
| `release_created` | `'true'` when this run created the release; empty otherwise |
| `tag_name`, `version` | The created tag (`vX.Y.Z`) and version; empty when nothing was released |
| `pr_number` | The validated open release PR; empty when there is none or it failed validation |
| `auto_merge_armed` | `'true'` when the release PR has auto-merge enabled or merged at once after this run, else `'false'` |

With a PAT:

```yaml
    with:
      identity: pat
      auto-merge: ${{ vars.RELEASE_AUTO_MERGE == 'true' }}
    secrets:
      RELEASE_PLEASE_TOKEN: ${{ secrets.RELEASE_PLEASE_TOKEN }}
```

The config must define exactly one package, `"."` (the run fails otherwise): Release Please prefixes outputs of other packages and names their branches differently.

**Trust boundary.** Release Please force-pushes its branch, edits the open PR from it, and tags merged PRs still labeled `autorelease: pending`. So before it runs with write access, every open PR from a `release-please--*` branch or labeled pending, and every merged PR still labeled pending, must be the release identity's, from this repository's release branch (`release-please--branches--<default branch>`, or with `--components--<package-name>` when the root package sets `package-name`), into the default branch. Otherwise the run fails until a person closes (open) or relabels (merged) that PR. Custom `label`/`release-label`/`snapshot-label` settings are refused.

Only the PR Release Please reports in this run is touched: it is checked again, brought up to date as the release identity (auto-merge is turned off first, so it never carries over to an unvalidated head), and armed only at the head the run validated, the previous head merged with the pushed commit. A push that leaves the release PR unchanged does not re-arm it; a failed arming is retried by the next push that changes the release PR. With `auto-merge: false`, auto-merge left on the release PR is turned off. Every write happens only while the pushed commit is the default branch's tip.

### Caller repository setup

- **Release Please config** with one root package and the `tag-run` settings above, and a `.release-please-manifest.json` holding the current version (`{ ".": "0.1.0" }`):

  ```json
  {
    "release-type": "python",
    "include-component-in-tag": false,
    "include-v-in-tag": true,
    "pull-request-title-pattern": "chore: release ${version}",
    "draft": true,
    "force-tag-creation": true,
    "packages": { ".": { "package-name": "example", "changelog-path": "CHANGELOG.md" } }
  }
  ```

- **Environment** `main`, deployment branches limited to the default branch, holding `RELEASE_APP_PRIVATE_KEY`. The called job declares the environment, so the caller's environment secret resolves there; a caller job cannot declare it.
- **Default branch and package name** without `/`: ruleset patterns' `*` does not match it.
- **Variables** `RELEASE_APP_CLIENT_ID`, and `RELEASE_AUTO_MERGE=true` where release PRs merge themselves.
- **Release App** installed on the repository (Contents, Pull requests, Issues: read and write).
- **Actions policy**: if the repository allows only selected actions, allow `mikejhill/workflows/.github/workflows/*`, `googleapis/release-please-action@*` and `actions/create-github-app-token@*`. If it limits which actors may run privileged workflows, allow the release App.
- **Rulesets**: on `refs/tags/v*`, creation with only the release App as bypass actor, and update and deletion with no bypass, so a tag run and its recovery dispatch only ever see a tag the App created and nobody moved; with auto-merge, a "Release branch writer" ruleset that lets only the App create and update `release-please--branches--*`.
- **Tag-run jobs** (caller-owned): build with `contents: read`; attest and attach with `contents: write`, `id-token: write` and `attestations: write`; each registry publish in its own job with its registry environment (deployment policy `tag:v*`) and `id-token: write` for trusted publishing. The recovery dispatch must accept only a `vX.Y.Z` tag on the default branch, as in the skeleton.
- **Auto-merge** allowed on the repository, and the default branch requiring the aggregate CI check, when `RELEASE_AUTO_MERGE` is on.

### Not shared

- **Build, attest and publish** stay in each caller's tag run: they are per-ecosystem, and PyPI trusted publishing binds to the caller's own workflow file.
- **Dependabot auto-merge** stays a per-repository workflow by design.

## Versioning

Releases follow Conventional Commits through Release Please. Callers pin a release's full commit SHA with the version as a comment; Dependabot's `github-actions` updates bump the pin. A change to an input, secret or output that breaks callers is a major release.

## Development

```sh
pip install -r .github/ci/requirements.txt
actionlint && actionlint examples/*.yml && zizmor . && python .github/ci/check_pins.py
```

Every `uses:` is SHA-pinned with a version comment, because callers run these pins.
