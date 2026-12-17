# Dundercraft Contributor CI and Staging Testing

Contributor CI validates modpack integrity on every PR and executes a pre-merge staging deployment on an ephemeral GitHub-hosted Linux runner (`staging` environment) with a disposable server/world directory, without production credentials, SSH, `.local-server`, or touching the live Oracle server.

## Local Test Commands

Run from the repository root with Python 3.11+ (`tomllib` stdlib, zero third-party packages):

```sh
# 1. Fast offline manifest, hash, side/packaging, config, datapack, and resourcepack check
python tools/ci/validate_pack.py --log-dir artifacts/validation

# 2. Validation, staging-deploy, and smoke-harness unit tests (includes intentional failure cases)
python -m unittest discover -s tools/ci -p "test_*.py" -v
python -m unittest discover -s server/tests -p "test_*.py" -v

# 3. Bash syntax check + disposable staging deploy verification + Forge boot/status/shutdown smoke (Linux/macOS; needs Java 17 + network)
bash tools/ci/smoke_server.sh --log-dir artifacts/smoke --timeout 360
```

Failure logs are written under the `--log-dir` directory (`validate-pack.log`, `install.log`, `deploy-verify.log`, `deployed-manifest.json`, `server-console.log`, `latest.log`, `status.json`, `crash-reports/`) and uploaded in GitHub Actions with `if: always()` (`retention-days: 14`).

## Gate Matrix and Triggers

Workflow: [`.github/workflows/contributor-ci.yml`](../.github/workflows/contributor-ci.yml) (`permissions: contents: read`, pinned action SHAs, `ubuntu-latest`, no `paths:` filter so PRs targeting `main` including resyncs never strand the gate).

| Job / Check Name | Triggers | What Runs | Failure Mode |
| --- | --- | --- | --- |
| `Pack Validation` | `pull_request`, `workflow_call`, `workflow_dispatch` | `bash -n`, `validate_pack.py`, `unittest` (`tools/ci` and `server/tests`) | Fails fast (<15s) on manifest, hash, side/orphan jar, TOML/JSON/XBT, backslash zip, version drift, rollback regression, or secret/path leaks |
| `Staging Deployment` | After `Pack Validation` (`environment: staging`) | Reuses `server/install-oracle.sh` + `server/sync-mods.sh` + `server/deploy-oracle.sh --no-docker` (`server/deploy_sync.py`) into `$RUNNER_TEMP/dundercraft-staging`, verifies installed manifest/hashes and `.dundercraft-deployed-sha`, boots headless Forge (`nogui`), verifies `Done`, TCP SLP status ping, console `list`, and clean `stop` exit `0` | Fails on mod download/hash mismatch, `deploy_sync.py verify-live` failure, fatal Forge load error, missing `Done` within 360s, failed SLP/`list`, or unclean shutdown |
| `Contributor CI Gate` | `if: always()`, needs both jobs | Aggregates `Pack Validation` and `Staging Deployment` into one stable PR check | Blocks merge if either job fails or is cancelled |

## Fork PRs, Staging Environment Identity, and Approvals

- **Fork PRs and approvals:** `pull_request` executes with a read-only `GITHUB_TOKEN`, zero repository/environment secrets, and no production runner access (never `pull_request_target`). First-time or outside-contributor fork PR runs wait in `action_required` until a maintainer clicks **Approve and run**. Keep the `staging` GitHub Environment secretless with no required reviewers so approved fork PRs do not need a second manual environment approval, and never add a privileged public-fork workflow. Fork PRs can read caches seeded on `main`, while new caches written during a fork PR stay isolated to that PR branch.
- **Verified PR ref/SHA identity and `required_deployments`:** Under `pull_request`, `actions/checkout` checks out the ephemeral test-merge commit (`github.sha`), while GitHub Actions' native `environment: staging` creates the `staging` Deployment tied to **`pull_request.head.sha`** and **`pull_request.head.ref`** (`performed_via_github_app: github-actions`, transitioning `in_progress` -> `success` after readiness tests pass). Because `deployment.sha == pull_request.head.sha`, `required_deployments` (`staging`) can be satisfied natively without `deployments: write` or `pull_request_target`. Note that `required_deployments` validates `head.sha` alone; keep **`Contributor CI Gate`** enabled with `strict_required_status_checks_policy` ("Require branches to be up to date before merging") as the primary required check so stale PRs must still re-test against current `main`.
- **Trustworthy dependency caching:** Only Forge `libraries/` (keyed on `server/install-oracle.sh`) and downloaded server `mods/` (keyed on `mods-manifest.json`) are cached. `world/`, `logs/`, `server.properties`, and `config/` are never cached, and `server/sync-mods.sh` re-verifies every jar's SHA-512 against `mods-manifest.json` before launch.
- **Download and license constraints:** `mods-manifest.json` pulls server jars from Modrinth CDN, ForgeCDN (`edge.forgecdn.net`), CurseForge API download redirects (`www.curseforge.com/api/v1/.../download`), and tracked repo jars (`mods-local/`). On GitHub-hosted runner IPs, CurseForge third-party opt-out or Cloudflare rate/bot gates can return HTTP 403 (`smoke_server.py` surfaces this explicitly in `install.log`). Use supported Modrinth or ForgeCDN links in `mods-manifest.json` when available; never bypass anti-bot gates. Client-only mods (including `Necronomicon-Fabric` in `mods-local/` and CurseForge client-only entries) are hash/schema-checked offline and excluded from the headless server smoke test.

## Tradeoffs

- **Headless server smoke vs. client/auth join:** Hosted CI proves Forge 47.4.28 + all `both`/`server-only` mods, datapacks, and configs boot cleanly with `online-mode=false`, respond to SLP + `list`, and save/stop cleanly. It does not test client rendering (Oculus/Embeddium/audio) or authenticated Mojang player joins.
- **8 GB heap on 16 GB runner:** `smoke_server.sh` uses `server/user_jvm_args.txt` (`-Xms4G -Xmx8G`) directly on `ubuntu-latest` (16 GB RAM) to stay faithful to production flags.
- **PowerShell client pack build:** `client/build-mrpack.ps1` and `client/install-prism.ps1` target Windows PowerShell and are validated statically (`validate_pack.py`) on `ubuntu-latest` rather than adding a separate Windows runner job.

## Recommended GitHub Ruleset (`main`)

Configure in **Repository Settings -> Rules -> Rulesets** (owned by repository owner; left unconfigured by this PR):

- Target branch: `main` (default branch).
- Enable **Restrict deletions** and **Block force pushes**.
- Enable **Require a pull request before merging** (require 1 approval, dismiss stale approvals when new commits are pushed).
- Enable **Require status checks to pass before merging**:
  - Require status check: **`Contributor CI Gate`** (and optionally `Pack Validation`).
  - Enable **Require branches to be up to date before merging** (or merge queue if volume grows).
- Do not allow bypasses for contributors; keep production environment deploy approvals separate.

## Predeploy Gate on `main` (for Item 17)

`.github/workflows/deploy-oracle.yml` already reserves a predeploy hook for this workflow. Item 17 or the owner can gate production Oracle deployments on `main` using `workflow_call` without ever exposing deploy secrets to PRs:

```yaml
# Inside .github/workflows/deploy-oracle.yml (owned by item 17 / owner):
jobs:
  ci:
    uses: ./.github/workflows/contributor-ci.yml
    permissions:
      contents: read

  deploy:
    needs: ci
    environment: production
    # Production SSH/deploy secrets exist only in the `production` environment
    # and run only on push to main after ci succeeds.
```

Because `contributor-ci.yml` declares `permissions: contents: read` and accepts no secrets, `pull_request` builds remain isolated from `production` credentials while `main` reuses the exact same validation and smoke suite before deploy.

## Rollback and Handoff

- **Rollback:** Revert the PR merge commit on `main` (or temporarily remove `Contributor CI Gate` from the `main` ruleset if an upstream CurseForge outage blocks runner downloads while `Pack Validation` remains green).
- **Handoff and Item 18 Launcher Reuse:** CI remains independently runnable against files already on `main` (`server/install-oracle.sh` and `server/sync-mods.sh`). Once item 18 merges `server/local.py` and `server/sync_pack.py` (`.local-server` directory with `setup`, `start`, `status`, `stop`, `sync`, `cmd`, `backup`, `reset`), `tools/ci/smoke_server.py` (`_install_server` and the boot/status/stop driver) can optionally delegate setup/lifecycle to `python3 server/local.py` while keeping `--cache-dir` and `--log-dir` artifact retention. Leave `CONTRIBUTING.md` links to item 18, `.github/workflows/deploy-oracle.yml` `workflow_call` wiring to item 17 / owner, and GitHub Ruleset activation + PR merge to the repository owner.

## Verification Evidence

- Local `validate_pack.py`, `tools/ci/test_ci.py` (8/8 tests including intentional validation, smoke-failure, and staging-deploy hash-mismatch tests), and `server/tests/test_deploy_oracle.py` pass.
- Live GitHub Actions PR #16 run (`49978776469`) on `50b5966a00d0f88d16e6b5bb610ff153f4dddfe5` (test-merge `fab17f55ac64cc1b4d54d6471ea5b93d778d8244`): `Pack Validation` (10s, 8/8 `test_ci.py` + 5/5 `test_deploy_oracle.py`), `Staging Deployment` (3m10s, `deploy_ok=true`, `deployed_mods=126`, `boot_seconds=85.27`, `list_ok=true`, `exit_code=0`), and `Contributor CI Gate` (4s) all passed; GitHub recorded `staging` deployment `8622359651` (`sha=50b5966a00d0f88d16e6b5bb610ff153f4dddfe5`, `ref=tjmeltesen/required-staging-deploy`, status `success`).
