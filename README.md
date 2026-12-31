# workflows

Shared GitHub Actions reusable workflows for mikejhill repositories.

| Workflow | Purpose |
| --- | --- |
| [`release-please.yml`](.github/workflows/release-please.yml) | Version and changelog: runs Release Please as the release identity, keeps the release PR current, optionally arms auto-merge |
| [`require-ci.yml`](.github/workflows/require-ci.yml) | Release gate: a tag run continues only when CI has passed on exactly the tagged commit |
| [`security.yml`](.github/workflows/security.yml) | Security checks on every pull request: dependency review and a workflow scan (zizmor), behind one required check |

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
| `auto-merge` | `false` | Arm auto-merge on the release PR at the head this run validated. Needs top-level `"always-update": true` (Release Please reads it only there), so Release Please reports (and the run re-validates and re-arms) the PR on every push. `false` turns off auto-merge left on it |
| `tag-run` | `true` | Every release must create its tag (no `skip-github-release`; `draft` only with `force-tag-creation`). With `tag-run`, the caller builds and publishes from the tag's own run, so the root package's effective config (package keys override top-level ones) must set `"draft": true`, `"force-tag-creation": true` and `"include-component-in-tag": false`, and must not set `"include-v-in-tag": false` or `"skip-github-release": true`. `false` where the tag is the whole release |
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
| `pr_number` | The release PR Release Please reported and this run validated; empty otherwise |
| `auto_merge_armed` | `'true'` when the open release PR (reported or not) has auto-merge enabled, or merged, at the end of the run; else `'false'` |

With a PAT:

```yaml
    with:
      identity: pat
      auto-merge: ${{ vars.RELEASE_AUTO_MERGE == 'true' }}
    secrets:
      RELEASE_PLEASE_TOKEN: ${{ secrets.RELEASE_PLEASE_TOKEN }}
```

The config must define exactly one package, `"."` (the run fails otherwise): Release Please prefixes outputs of other packages and names their branches differently.

**Release branch.** One release PR per repository from one branch, so `separate-pull-requests` must not be `false`, `plugins` are refused, `java-yoshi-mono-repo` is refused, and other Java release types need `"skip-snapshot": true`. The root package must set `package-name` (or `component`): the release branch is `release-please--branches--<default branch>--components--<component>`, where the component is `component`, else `package-name` (for `node`, without its npm scope). Branch and component may use only letters, digits, `.`, `_` and `-`. Custom `label`, `release-label` and `snapshot-label` settings are refused.

**Trust boundary.** Release Please force-pushes its branch, edits and reopens PRs from it, and tags merged PRs still labeled `autorelease: pending`. So before it runs with write access, every PR it could act on (open from this repository's `release-please--*` branches, or labeled `autorelease: pending`, `autorelease: snooze` or `autorelease: snapshot`) must be the release identity's, from the release branch, into the default branch, and an open one must still carry `autorelease: pending`; otherwise the run fails until a person closes or relabels that PR. Fork PRs count only when labeled, which needs triage access. Auto-merge on the open release PR is turned off at this point, before Release Please writes, so it never carries over to a head nobody validated; with `auto-merge: false` the run also fails if it is armed again by the end.

Only the PR Release Please reports in this run is updated and armed: it is checked again, brought up to date as the release identity (auto-merge turned off first, so it never carries over to an unvalidated head), and armed only at the head the run validated, the previous head merged with the pushed commit. A push that leaves the release PR unchanged does not re-arm it; a failed arming is retried by the next push that changes the release PR. Every write happens only while the pushed commit is the default branch's tip.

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
    "always-update": true,
    "packages": { ".": { "package-name": "example", "changelog-path": "CHANGELOG.md" } }
  }
  ```

- **Environment** `main`, deployment branches limited to the default branch, holding `RELEASE_APP_PRIVATE_KEY`. The called job declares the environment, so the caller's environment secret resolves there; a caller job cannot declare it.
- **Variables** `RELEASE_APP_CLIENT_ID`, and `RELEASE_AUTO_MERGE=true` where release PRs merge themselves.
- **Release App** installed on the repository (Contents, Pull requests, Issues: read and write).
- **Actions policy**: if the repository allows only selected actions, allow `mikejhill/workflows/.github/workflows/*`, `googleapis/release-please-action@*` and `actions/create-github-app-token@*`. If it limits which actors may run privileged workflows, allow the release App.
- **Rulesets**: on `refs/tags/v*`, creation with only the release App as bypass actor, and update and deletion with no bypass, so a tag run and its recovery dispatch only ever see a tag the App created and nobody moved; with auto-merge, a "Release branch writer" ruleset that lets only the App create and update `release-please--branches--*`.
- **Tag-run jobs** (caller-owned): build with `contents: read`; attest and attach with `contents: write`, `id-token: write` and `attestations: write`; each registry publish in its own job with its registry environment (deployment policy `tag:v*`) and `id-token: write` for trusted publishing. A `contents: write` job without checkout first checks the tag (a `vX.Y.Z` tag on the default branch) and that its release exists and was made by the tag's pusher, as in the skeleton; draft releases are invisible to read-only tokens.
- **Auto-merge** allowed on the repository, and the default branch requiring the aggregate CI check and the PR-title check (titles drive the changelog), when `RELEASE_AUTO_MERGE` is on.

### Not shared

- **Build, attest and publish** stay in each caller's tag run: they are per-ecosystem, and PyPI trusted publishing binds to the caller's own workflow file.
- **Dependabot auto-merge** stays a per-repository workflow by design.

## require-ci.yml

The gate between a release tag and its build. Merging the release PR pushes the release commit to the default branch, which runs the whole CI there, and the tag names that same commit. So the tag run waits for that run instead of testing the commit a second time.

```yaml
  require-ci:
    needs: release-ready
    uses: mikejhill/workflows/.github/workflows/require-ci.yml@<sha> # vX.Y.Z
    permissions:
      actions: read
```

Every job that builds or publishes needs `require-ci`, directly or through another job. A job whose `if:` uses `always()` or `!cancelled()` must list `require-ci` in its own `needs` and check `needs.require-ci.result == 'success'`: the `needs` context holds only direct dependencies.

| Input | Default | Meaning |
| --- | --- | --- |
| `workflow` | `ci.yml` | File name of the caller's CI workflow |
| `timeout-minutes` | `60` | How long to wait for a run in progress, at most 170 |

| CI on the tagged commit | Result |
| --- | --- |
| The default branch's push run passed, or a `workflow_dispatch` run on the tag or the default branch | Passes |
| Still running | Waits |
| Every run failed, was cancelled or was skipped | Fails |
| No run within 5 minutes, or the run list cannot be read | Fails |

Runs from pull requests, other branches and tag pushes never count, even on the same commit: they may skip jobs.

**Caller's CI workflow** must:

- run on every default-branch push, with no `paths` filter that could leave out a release commit;
- run every test job on a default-branch push and on `workflow_dispatch`, whatever the ref: a `changes` filter, or a job limited by event or branch, may leave out only pull request checks. The gate reads the run's conclusion, so it cannot see a skipped job;
- never cancel or replace a default-branch run, so use `group: ci-${{ github.event.pull_request.number || github.run_id }}`;
- not run on tag pushes, and accept `workflow_dispatch` for recovery.

**Recovery.** After a flaky failure, rerun the failed CI jobs, then the failed release job. When the commit has no run to rerun, start one on the tag with `gh workflow run ci.yml --ref vX.Y.Z`. A real defect needs a new patch release.

## security.yml

Blocks a pull request that adds a dependency with a known vulnerability, and any pull request while the repository has unsafe workflow code. Dependency review looks only at what the PR changes, so existing Dependabot alerts never block it. zizmor scans every workflow file: fix or accept its findings before you require the check. A new advisory against an action in use can also turn it red. It takes no secret and only reads, so PRs from forks and from Dependabot run it in full.

Copy [`examples/security.yml`](examples/security.yml) to `.github/workflows/security.yml`, keep the job name `security`, and require the check `security / pass`.

| Job | Fails when | Skipped |
| --- | --- | --- |
| Dependency review | The PR adds a runtime or development dependency with a vulnerability at or above `fail-on-severity`, or with a license outside `allow-licenses` | Outside pull requests and merge queues, and in private repositories (needs a paid plan) |
| Workflow scan (zizmor) | A finding at or above `workflow-severity` in the workflows, composite actions, `dependabot.yml`, or pre-commit files, or a file it cannot parse | Never |
| `pass` | Either job failed, was cancelled, or was skipped where it should run | Never |

| Input | Default | Meaning |
| --- | --- | --- |
| `fail-on-severity` | `moderate` | Lowest severity that blocks: `low`, `moderate`, `high`, `critical` |
| `allow-ghsas` | `''` | Advisory IDs to accept, comma-separated. Write the reason and an expiry date beside them |
| `workflow-severity` | `medium` | Lowest zizmor severity that blocks: `informational`, `low`, `medium`, `high`. Lower findings are often style |
| `allow-licenses` | `''` | SPDX licenses a new dependency may have, comma-separated. A dependency whose license GitHub cannot detect is listed but does not fail. Empty turns the license check off |

Accept a zizmor finding with an inline `# zizmor: ignore[rule]` comment and its reason. The dependency graph must be on, which it is by default in public repositories. A repository that submits its own dependency snapshots needs its own review job that runs after the submission: this one does not wait for them. If the repository allows only selected actions, allow `mikejhill/workflows/.github/workflows/*`, `zizmorcore/zizmor-action@*`, and the actions GitHub owns (`actions/checkout`, `actions/dependency-review-action`, and `github/codeql-action/upload-sarif`, which the zizmor action references).

## Versioning

Releases follow Conventional Commits through Release Please. Callers pin a release's full commit SHA with the version as a comment; Dependabot's `github-actions` updates bump the pin. A change to an input, secret or output that breaks callers is a major release.

## Development

```sh
pip install -r .github/ci/requirements.txt
actionlint && actionlint examples/*.yml && zizmor . && python .github/ci/check_pins.py && python .github/ci/test_require_ci.py
```

Every `uses:` is SHA-pinned with a version comment, because callers run these pins.
