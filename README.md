# Apocalypse Survival 1.20.1 Modpack (Forge 47.4.28)

Common GitHub source of truth for the Minecraft **1.20.1 Forge (47.4.28)** modpack — designed to sync automatically to an **Oracle server** and install cleanly in **PrismLauncher**.

## 1. Oracle Server Setup (Auto-Download from GitHub)

Run on your Oracle Linux / Ubuntu VM:

```bash
git clone https://github.com/tjmeltesen/apocalypse-1.20.1-modpack.git ~/apocalypse-mc-repo
cd ~/apocalypse-mc-repo
bash server/install-oracle.sh ~/apocalypse-server
```

This automatically:
- Ensures **Java 17** (installs Eclipse Temurin 17 JRE locally if missing)
- Installs **Minecraft Forge 1.20.1-47.4.28** dedicated server
- Downloads & SHA-512 verifies all `server-only` and `both` mods from `mods-manifest.json`
- Applies `config/`, `eula.txt`, `user_jvm_args.txt`, and `server.properties`
- Creates `~/apocalypse-server/start.sh` and `~/apocalypse-server/update.sh` (`git pull` + mod sync)

To update mods later after editing `mods-manifest.json` on GitHub:

```bash
~/apocalypse-server/update.sh
```

## Shaders (Iris → Oculus on Forge)

Iris is Fabric-only. This pack ships **Oculus** (Iris Forge port) + **Embeddium** as **client-only** mods. Install any Iris-compatible shader pack in Prism (esourcepacks / shaderpacks UI).

## 2. PrismLauncher Client Install

### Option A: One-Command PowerShell Auto-Sync (Recommended)
Creates or updates the `Apocalypse-1.20.1` instance in PrismLauncher (`%APPDATA%\PrismLauncher\instances\Apocalypse-1.20.1`) and installs Temurin 17 + all client mods + `config/`:

```powershell
irm https://raw.githubusercontent.com/tjmeltesen/apocalypse-1.20.1-modpack/main/client/install-prism.ps1 | iex
```

### Option B: Import `.mrpack` in PrismLauncher
Download `Apocalypse-Survival-1.20.1.mrpack` from the [Releases](../../releases) page and drag-and-drop it into PrismLauncher (**Add Instance → Import**).

## Combat balance (v1.0.2+)

- TaCZ: defaultconfigs/tacz-server.toml — DamageBaseMultiplier = 0.60, HeadShotBaseMultiplier = 1.35
- Cataclysm: config/cataclysm-common.toml — all boss health_multiplier = 2.0 (AttributeFix lifts vanilla 1024 HP cap)

## Faction structures & server perf (v1.0.3+)

- TaCZ faction structures (CurseForge): Russian / US / PMC Army Structures via Berezka library + The Lost City + TaCZ plugin
- Armor: Marbled's Arsenal (+ Miscellaneous Metals)
- Horde visuals: More Zombie Variants + ETF (client)
- Server perf adds: ServerCore, Noisium, Clumps, Alternate Current, Placebo+FastFurnace+FastSuite, Smooth Boot Reloaded

## Biomes (v1.0.4+)

Vanilla-block overhauls (Stardust Labs Forge jars): **Terralith** (Overworld), **Incendium** (Nether), **Nullscape** (End). Best on a **new world**; already-generated chunks keep old biomes.
