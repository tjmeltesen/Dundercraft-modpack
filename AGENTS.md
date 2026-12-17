# Agent Instructions

Read [CONTRIBUTING.md](CONTRIBUTING.md) before making changes to this repository.

Key rules:
- Treat `mods-manifest.json`, `config/`, `defaultconfigs/`, `datapacks/`, `mods-local/`, `resourcepacks/`, `server/`, `client/`, and `tools/` as the source of truth.
- Never commit local server runtime files, worlds, backups, or generated `.mrpack` archives (local server runs live in `.local-server/`).
- Use `python server/local.py` (Windows) or `python3 server/local.py` (Linux) for local Forge server setup, startup, console commands, backup, reset, and clean shutdown.
- Keep pull requests self-contained and report exact verification commands run and any OS/environment limitations.
