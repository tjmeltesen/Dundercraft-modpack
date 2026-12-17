# Contributing to Dundercraft

Guide for human contributors and coding agents working on the Dundercraft modpack.

## Versions and Prerequisites

| Component | Value | Source of Truth |
| --- | --- | --- |
| Minecraft | `1.20.1` | `mods-manifest.json` (`minecraft`) |
| Mod Loader | Forge `47.4.28` | `mods-manifest.json` (`forge_version`) |
| Java Runtime | Java `17` (JDK 17 needed only when compiling tools/mods) | Auto-installed JRE via `server/local.py` and `client/install-prism.ps1` |
| Current `.mrpack` `versionId` | `1.0.18` (latest README release tag: `v1.0.13`) | `client/build-mrpack.ps1` |
| Client Launcher | Prism Launcher | `client/install-prism.ps1` |

Common prerequisites (no owner-only paths, production credentials, or Oracle access required):
- **Windows**: `git`, `python` (Python 3), and Windows PowerShell (`powershell.exe`, built in).
- **Linux**: `git`, `python3` (Python 3), `bash`, and `curl`.

> [!NOTE]
> `server/local.py` and `client/install-prism.ps1` automatically install a portable Eclipse Temurin 17 JRE if Java 17 is not already on your `PATH`.

## Fresh Clone and First Setup

Clone from `main` without a release `--branch` tag, then create a feature branch:

```bash
git clone https://github.com/tjmeltesen/Dundercraft-modpack.git
cd Dundercraft-modpack
git checkout -b my-feature-branch
```

### Local Forge Server (Windows & Linux)

All local server files live in `.local-server/` (gitignored) so worlds, logs, configs, and downloaded jars never pollute tracked repo files.

Run the fewest commands needed for setup, startup, connection, and shutdown:

**Windows (PowerShell):**
```powershell
python server/local.py start
# Connect in Minecraft Multiplayer to: localhost:25565
python server/local.py stop
```

**Linux (bash):**
```bash
python3 server/local.py start
# Connect in Minecraft Multiplayer to: localhost:25565
python3 server/local.py stop
```

On the first run, `start` automatically runs `setup`:
1. Finds Java 17 (`JAVA_HOME` / `PATH`) or downloads portable Eclipse Temurin 17 JRE into `.local-server/java-17/`.
2. Downloads and installs Forge `1.20.1-47.4.28` if missing.
3. Calls `server/sync_pack.py` to download and SHA-512-verify all `both` and `server-only` mods from `mods-manifest.json` (plus `mods-local/`), copy `config/`, `defaultconfigs/`, and `datapacks/`, enable `enableVillageGarrison = true` in `.local-server/config/sem-common.toml`, and stage `Dundercraft-Required-Resources.zip` for AssetSync.
4. Writes `eula=true` to `.local-server/eula.txt` (review the [Minecraft EULA](https://www.minecraft.net/en-us/eula) before running) and initializes `.local-server/server.properties` (`Dundercraft 1.20.1 (Local Server)`) and `.local-server/user_jvm_args.txt` if missing.
5. Starts Forge in the background and waits until `Done (...)!` and port `25565` are listening.

To run `setup` ahead of time without starting the JVM (idempotent):

```bash
python server/local.py setup   # use python3 on Linux
```

### Local Client Setup

**Windows (Prism Launcher):**
```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\client\install-prism.ps1
```
This creates or updates the `Dundercraft-1.20.1` instance under `$env:APPDATA\PrismLauncher` (override with `$env:PRISM_DATA_DIR`), installs Temurin 17 JRE, syncs `both` + `client-only` mods from `mods-manifest.json`, copies `config/` and `resourcepacks/`, and enables `Dundercraft-Required-Resources.zip` in `options.txt`. Refresh or restart Prism Launcher afterward.

**Linux (Prism Launcher):**
`client/install-prism.ps1` and `client/build-mrpack.ps1` are Windows PowerShell scripts (using `$env:APPDATA\PrismLauncher` and Windows Temurin 17 archives). On Linux, import a release or built `Dundercraft-1.20.1.mrpack` in Prism Launcher (**Add Instance → Import**) and manually copy any modified `config/` or `resourcepacks/` files into the instance's `minecraft/` folder when testing local branch edits.

## Local Server Commands

Replace `python` with `python3` on Linux. Override the server directory with `--dir <path>` or `DUNDERCRAFT_SERVER_DIR=<path>` (defaults to `.local-server/`).

| Command | Purpose |
| --- | --- |
| `python server/local.py setup` | Idempotent install/sync of Java 17, Forge, mods, configs, datapacks, and AssetSync pack. |
| `python server/local.py start` | Starts Forge in background (auto-runs `setup` on first run) and waits for readiness at `localhost:25565`. Flags: `--sync`, `--foreground`, `--no-wait`, `--timeout N`. |
| `python server/local.py status` | Prints `Ready`, `Starting`, or `Stopped` with PID, port, world name, and directory (`exit 0` when running, `1` when stopped). |
| `python server/local.py cmd "<command>"` | Sends a console command to the background server (for example `cmd "list"` or `cmd "assetsync apply"`) and prints new log output. |
| `python server/local.py stop` | Sends `stop` cleanly to server stdin and waits for world save and JVM exit (`--timeout N`). |
| `python server/local.py sync` | Re-syncs mods, configs, defaultconfigs, datapacks, and AssetSync pack when stopped without touching `world/`, `backups/`, `server.properties`, or `user_jvm_args.txt`. |
| `python server/local.py backup` | Zips `<level-name>/` into `.local-server/backups/manual-<timestamp>.zip` (server must be stopped). |
| `python server/local.py reset` | Creates a safety backup (`pre-reset-<timestamp>.zip`, skip with `--no-backup`), deletes `<level-name>/`, and re-stages datapacks for a fresh world while keeping downloaded `mods/`, `libraries/`, `java-17/`, `backups/`, `server.properties`, and `user_jvm_args.txt`. |
| `python server/local.py reset --full` | Deletes the entire `.local-server/` directory for a completely clean slate. |

### Connecting Locally
1. Ensure your client matches the branch (`client/install-prism.ps1` on Windows, or updated `.mrpack` / configs on Linux).
2. Confirm the server is `Ready`: `python server/local.py status`.
3. In Minecraft Multiplayer, connect to `localhost:25565`.
4. To test AssetSync forced resource pack delivery on the live server, run:
   ```bash
   python server/local.py cmd "assetsync apply"
   ```
   > [!NOTE]
   > `server/server.properties` enables `online-mode=true` by default. For offline local tests only, edit `.local-server/server.properties` (`online-mode=false`), which is preserved across `sync` and `reset`.

### Testing Troop Raids (`/sem summon_raid`)
`dundercraft-horde-rules` adds an operator-only (permission level `2`) command `/sem summon_raid` that triggers Undead Nights RU/US troop raids (`horde4`–`horde9`) using native spawn safety, day-gated loadouts, damage scaling, and server alerts without advancing natural horde rotation (`possibleHordesIndex`):

- **In-game (OP player)**:
  - `/sem summon_raid` — predictable default: spawns an **RU** raid matching the current Undead Nights difficulty tier (`horde4` Early Outbreak, `horde6` Mid Mutation, `horde8` Late Siege).
  - `/sem summon_raid ru` / `/sem summon_raid us` — spawns the RU (`horde4`/`6`/`8`) or US (`horde5`/`7`/`9`) troop raid for the executing player.
  - `/sem summon_raid <ru|us> <targets>` — spawns the RU or US raid for explicit player targets (e.g. `@a` or a player name).
- **Testing higher tiers & weapon days**:
  - Change raid tier via `/undeadnights difficulty set <1|2|3>` (`1` = Early Outbreak `horde4`/`5`, `2` = Mid Mutation `horde6`/`7`, `3` = Late Siege `horde8`/`9`), and advance day-gated weapon tiers (`TroopRules`) via `/time set 6d`, `12d`, or `24d`.
- **Server console (`python server/local.py cmd "..."`)**:
  - Target an online player directly: `sem summon_raid ru <player>` or `sem summon_raid us <player>`.
  - Or supply a vanilla player execution context when omitting `<targets>`:
    ```bash
    python server/local.py cmd "execute as <player> run sem summon_raid"
    python server/local.py cmd "execute as <player> run sem summon_raid us"
    python server/local.py cmd "execute as <player> run undeadnights difficulty set 2"
    ```
    (`undeadnights` built-in commands also require a player context via `execute as <player> run ...` from the console.)

## Isolation, Backups, and Reset Semantics

- **Tracked vs. local runtime**: Tracked directories (`config/`, `defaultconfigs/`, `datapacks/`, `mods-local/`, `resourcepacks/`, `server/`) are read-only inputs to `sync_pack.py`. All generated worlds, logs, player data, Forge libraries, and `eula.txt` stay inside `.local-server/` (or `DUNDERCRAFT_SERVER_DIR`).
- **Avoid `tmp/` for persistent state**: `client/build-mrpack.ps1` deletes `tmp/` at the end of a build; never store local server state under `tmp/`.
- **Offline vs. live backups**: `python server/local.py backup` requires the server to be stopped to avoid torn region saves. While running, FTB Backups 2 provides `/backup` in-game (`config/ftbbackups2.json`).
- **World resets vs. full resets**: `reset` keeps downloaded mods, Forge libraries, Temurin 17, backups, `server.properties`, and `user_jvm_args.txt` so generating a fresh world takes seconds. Use `reset --full` only when you want to wipe cached binaries and backups too.

## Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `python3` prints Microsoft Store error on Windows | Windows App Execution Alias intercepts `python3` | Use `python` on Windows (`server/sync-mods.sh` also skips the Store stub). |
| `Port 25565 is already in use` | Another Minecraft/Forge process is bound | Stop the other server or change `server-port` in `.local-server/server.properties`. |
| Out of memory / JVM fails to allocate `-Xms4G -Xmx8G` | Host has less free RAM than `server/user_jvm_args.txt` defaults | Lower `-Xms` / `-Xmx` in `.local-server/user_jvm_args.txt` (preserved across `sync`/`reset`). |
| `Stop the local server before syncing / resetting / backing up` | Modifying files under a live JVM risks corruption | Run `python server/local.py stop` first. |
| Client rejected on join (mod or config mismatch) | Client and server are on different pack revisions | Run `python server/local.py sync` and re-run `client/install-prism.ps1`. |
| `ExecutionPolicy` blocks `.ps1` script on Windows | Default restricted PowerShell policy | Run with `-ExecutionPolicy RemoteSigned` as shown above. |
| `SHA-512 mismatch` during `setup` or `sync` | Transient download corruption or outdated hash in `mods-manifest.json` | Re-run `setup`/`sync`; if persistent, verify the upstream download URL and SHA-512. |
| Fresh world lacks custom datapacks (if using `server/sync-mods.sh` directly) | `sync-mods.sh` stages into `datapacks-pending/` when `world/` does not exist yet | `server/local.py` handles this automatically; if using `sync-mods.sh`, copy `datapacks-pending/.` into `world/datapacks/` before first start. |

## Repository Layout and Manifest Organization

- `mods-manifest.json`: Pinned source of truth for `minecraft`, `forge_version`, `mods[]` (`slug`, `file`, `url`, `sha512`, `sha1`, `size`, `side` = `both` | `server-only` | `client-only`, `source` = `modrinth` | `curseforge` | `curseforge-cdn` | `local`), `resourcepacks`, and `required_resource_pack`.
- `mods-local/`: Checked-in local/custom JARs (`dundercraft-sem-rules-1.0.0.jar`, `dundercraft-boss-rules-1.0.0.jar`, `dundercraft-horde-rules-1.0.0.jar`, `assetsync1.0.0.jar`, `Necronomicon-Fabric-1.6.0+1.20.1-connector.jar`).
- `config/`: Mod configs synced to both client and server. Note: `server/sync_pack.py` automatically sets `enableVillageGarrison = true` in server `config/sem-common.toml` while keeping `false` in the repo template/client.
- `defaultconfigs/`: World-level server defaults (`tacz-server.toml`, `undeadnights-server.toml`).
- `datapacks/`: Bundled datapacks (`apocalypse-compat-fixes`, `apocalypse-military-rare`, `infectious-pack-safeguards`).
- `resourcepacks/`: Source packs and the merged `Dundercraft-Required-Resources.zip`.
- `server/`: Cross-platform local launcher (`local.py`), shared sync engine (`sync_pack.py`), bash sync wrapper (`sync-mods.sh`), Oracle host installer (`install-oracle.sh`), `server.properties`, `user_jvm_args.txt`, and `assetsync/`.
- `client/`: Windows Prism installer (`install-prism.ps1`), `.mrpack` builder (`build-mrpack.ps1`), and resource pack merger (`build-required-resourcepack.ps1`).
- `tools/`: Sources and build scripts for custom server-rule mods (`build_boss_rules.py`, `build_horde_rules.py`, `build_sem_rules.py`) and the Better Questing generator (`tools/gen/GenQuests.java`, `tools/gen/quests.json`, see [tools/gen/README.md](tools/gen/README.md)).

## Changing and Verifying Mods, Configs, and Pack Assets

1. **Mod additions, updates, or removals**:
   - Update `mods-manifest.json` with exact `file`, `url`, `sha512`, `sha1`, `size`, `side`, and `source`.
   - If removing a mod or tracked config, `sync_pack.py` (via `.dundercraft-synced-files` and `mods/` pruning) and `client/install-prism.ps1` automatically remove stale tracked files on the next sync.
   - If updating `mods-local/` JARs, rebuild from source using the matching script in `tools/` against your local Forge server (requires a JDK 17 `javac`):
     ```bash
     python tools/build_sem_rules.py
     python tools/build_boss_rules.py .local-server
     python tools/build_horde_rules.py .local-server
     ```
     Then update the JAR's `sha512` (and `sha1`/`size` if recorded) in `mods-manifest.json`.
2. **Configs and datapacks**:
   - Edit files in `config/`, `defaultconfigs/`, or `datapacks/`.
   - Stop the server if running, run `python server/local.py sync`, and boot the server to verify clean loading (`reset` first if testing fresh world generation or datapack defaults).
3. **Better Questing questbook**:
   - Edit `tools/gen/quests.json` and regenerate `config/betterquesting/data` using the JDK 17 instructions in [tools/gen/README.md](tools/gen/README.md). Commit both spec and generated files together, keep IDs stable, and keep `editmode` lowercase.
4. **Required resource pack**:
   - Run `client/build-required-resourcepack.ps1` on Windows (writes forward-slash zip entries required by Minecraft), then update `Dundercraft-Required-Resources.zip` hashes/sizes in `mods-manifest.json` and stage in `server/assetsync/upload/`.
5. **Client `.mrpack` packaging**:
   - Run `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\client\build-mrpack.ps1` (bump `versionId` when preparing a release).

## Client vs. Server Verification

Check both sides matching the `side` field in `mods-manifest.json`:

| Change Scope | Server Checks | Client Checks |
| --- | --- | --- |
| `server-only` mods, `defaultconfigs/`, `datapacks/`, server rules | `setup`, `start`, `status`, `cmd "datapack list"`, check `.local-server/logs/latest.log` for errors, clean `stop` | Optional join smoke check against `localhost:25565` |
| `client-only` mods, `resourcepacks/`, client visuals, questbook UI, shaders | Not loaded on server (verify `side: "client-only"` so server sync skips them) | Sync via `client/install-prism.ps1` (or import `.mrpack` on Linux), launch client, verify menus/rendering/audio/resources |
| `both` mods or shared `config/` | Full server `sync`, `start`, log check, and `stop` | Client sync + launch + multiplayer join to `localhost:25565` |

## Review-Ready Evidence and PR Flow

Planned pull-request CI (`Contributor CI Gate`) is being added in a separate PR to run pack/manifest validation, unit tests, and an isolated Forge smoke test. Until those workflow files land on `main`, run and report local verification directly in your PR description:

1. Run offline launcher unit tests:
   ```bash
   python -m unittest discover -s server -p "test_*.py"
   ```
2. Run local server verification (`setup` idempotency, `start`, `status`, relevant `cmd` checks, clean `stop`, and `reset`/`backup` if touched), and stop your test JVM afterward.
3. Verify `git status` is clean of `.local-server/`, `tmp/`, `__pycache__/`, `*.mrpack`, and untracked logs.
4. Open a pull request against `main` including:
   - What changed and why.
   - Exact verification commands run and observed results (server and/or client).
   - Any OS or environment limitations (for example, Linux-only or Windows-only coverage if client Prism testing was not run).
5. Address any CI check failures or review feedback until ready to merge. Leave merging to the repository owner.

## Maintainer Ownership: `main`-to-Oracle Deploy

Contributors never need Oracle Cloud access, SSH keys, or production credentials. Repository maintainers exclusively own:
- Merging reviewed pull requests into `main` and cutting release tags / `.mrpack` GitHub releases.
- Automated `main`-to-Oracle deployment workflows and the production Oracle operator runbook (building on `server/install-oracle.sh` and production host state).
- Live production server restarts, AssetSync rollouts, and production world backups.
