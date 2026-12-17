"""Sync pinned server mods, configs, datapacks, and AssetSync pack from the repo."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path


def _sha512(path: Path) -> str:
    h = hashlib.sha512()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _download(url: str, dest: Path, expected_sha: str) -> None:
    part = dest.with_name(f"{dest.name}.part")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; dundercraft-modpack-sync/1.0)",
            "Accept": "*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp, part.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
        if expected_sha and _sha512(part) != expected_sha:
            raise RuntimeError(f"SHA-512 mismatch for {dest.name}")
        os.replace(part, dest)
    finally:
        if part.exists():
            part.unlink()


def sync_mods(repo_dir: Path, mods_dir: Path) -> int:
    manifest_path = repo_dir / "mods-manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    wanted = {
        m["file"]: m
        for m in data["mods"]
        if m.get("side") in ("both", "server-only")
    }

    for existing in mods_dir.iterdir():
        if existing.is_file() and existing.suffix == ".jar" and existing.name not in wanted:
            print(f"Removing stale mod: {existing.name}")
            existing.unlink()

    for fname, mod in wanted.items():
        dest = mods_dir / fname
        expected_sha = mod.get("sha512", "").lower()
        if dest.is_file() and expected_sha and _sha512(dest) == expected_sha:
            continue

        local_jar = repo_dir / "mods-local" / fname
        if mod.get("source") == "local" and local_jar.is_file():
            print(f"Syncing [{mod['side']}]: {fname}")
            shutil.copy2(local_jar, dest)
            if expected_sha and _sha512(dest) != expected_sha:
                raise RuntimeError(f"SHA-512 mismatch for local mod {fname}")
            continue

        url = mod.get("url")
        if not url and local_jar.is_file():
            url = local_jar.as_uri()
        if not url:
            raise RuntimeError(f"Missing download URL and local file for {fname}")

        print(f"Syncing [{mod['side']}]: {fname}")
        _download(url, dest, expected_sha)

    print(f"Synced {len(wanted)} server mods into {mods_dir}")
    return len(wanted)


def sync_configs_and_datapacks(
    repo_dir: Path, server_dir: Path, *, level_name: str = "world"
) -> None:
    state_file = server_dir / ".dundercraft-synced-files"
    world_dir = server_dir / level_name
    dp_dest = world_dir / "datapacks" if world_dir.is_dir() else server_dir / "datapacks-pending"
    groups = {
        "config": server_dir / "config",
        "defaultconfigs": server_dir / "defaultconfigs",
        "datapacks": dp_dest,
    }

    for legacy in (
        server_dir / "config" / "betterquesting",
        server_dir / "config" / "decursio_stages",
        server_dir / "config" / "firstaid-common.toml",
        server_dir / "defaultconfigs" / "firstaid-server.toml",
    ):
        if legacy.is_dir():
            shutil.rmtree(legacy)
        elif legacy.exists():
            legacy.unlink()

    wanted: dict[str, tuple[Path, Path]] = {}
    for name, dest_root in groups.items():
        src_root = repo_dir / name
        if not src_root.is_dir():
            continue
        for path in src_root.rglob("*"):
            if path.is_file():
                rel = path.relative_to(src_root).as_posix()
                wanted[f"{name}/{rel}"] = (path, dest_root / rel)

    if state_file.is_file():
        for raw in state_file.read_text(encoding="utf-8").splitlines():
            key = raw.strip()
            if not key or key in wanted or "/" not in key:
                continue
            group, rel = key.split("/", 1)
            dest_root = groups.get(group)
            if not dest_root:
                continue
            stale = dest_root / rel
            if stale.is_file():
                print(f"Removing stale {group} file: {rel}")
                stale.unlink()
                parent = stale.parent
                while parent != dest_root and parent.exists() and not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent

    for src, dest in wanted.values():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)

    state_file.write_text("\n".join(sorted(wanted)) + "\n", encoding="utf-8")

    sem_toml = server_dir / "config" / "sem-common.toml"
    if sem_toml.is_file():
        # Only dedicated servers ship the PMC garrison rule.
        text = sem_toml.read_text(encoding="utf-8")
        updated = re.sub(
            r"^([ \t]*enableVillageGarrison\s*=\s*)false\b",
            r"\1true",
            text,
            flags=re.MULTILINE,
        )
        if updated != text:
            sem_toml.write_text(updated, encoding="utf-8")


def sync_assetsync_pack(repo_dir: Path, server_dir: Path) -> None:
    pack_src = repo_dir / "resourcepacks" / "Dundercraft-Required-Resources.zip"
    if not pack_src.is_file():
        return
    as_packs = server_dir / "server" / "assetsync" / "upload" / "packs"
    as_packs.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pack_src, as_packs / pack_src.name)
    print(f"AssetSync pack staged in {as_packs} (run: assetsync apply)")


def sync(repo_dir: Path, server_dir: Path, *, level_name: str = "world") -> int:
    mods_dir = server_dir / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    (server_dir / "config").mkdir(parents=True, exist_ok=True)
    (server_dir / "defaultconfigs").mkdir(parents=True, exist_ok=True)
    count = sync_mods(repo_dir, mods_dir)
    sync_configs_and_datapacks(repo_dir, server_dir, level_name=level_name)
    sync_assetsync_pack(repo_dir, server_dir)
    return count


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: sync_pack.py <repo_dir> <server_dir> [level_name]", file=sys.stderr)
        return 2
    repo_dir = Path(sys.argv[1]).resolve()
    server_dir = Path(sys.argv[2]).resolve()
    level_name = sys.argv[3] if len(sys.argv) > 3 else "world"
    sync(repo_dir, server_dir, level_name=level_name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
