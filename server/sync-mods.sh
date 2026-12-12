#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_DIR="${1:-$HOME/dundercraft-server}"
MANIFEST="$REPO_DIR/mods-manifest.json"

mkdir -p "$SERVER_DIR/mods" "$SERVER_DIR/config" "$SERVER_DIR/defaultconfigs"

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "ERROR: python3 is required to parse mods-manifest.json" >&2
  exit 1
fi

"$PY" - "$MANIFEST" "$SERVER_DIR/mods" <<'PYEOF'
import hashlib, json, os, sys, urllib.request
from pathlib import Path

manifest_path, mods_dir = sys.argv[1], sys.argv[2]
with open(manifest_path, "r", encoding="utf-8") as f:
    data = json.load(f)

wanted = {}
for m in data["mods"]:
    if m["side"] in ("both", "server-only"):
        wanted[m["file"]] = m

for existing in os.listdir(mods_dir):
    if existing.endswith(".jar") and existing not in wanted:
        print(f"Removing stale mod: {existing}")
        os.remove(os.path.join(mods_dir, existing))

for fname, m in wanted.items():
    dest = os.path.join(mods_dir, fname)
    expected_sha = m.get("sha512", "").lower()
    if os.path.exists(dest) and expected_sha:
        h = hashlib.sha512()
        with open(dest, "rb") as df:
            for chunk in iter(lambda: df.read(65536), b""):
                h.update(chunk)
        if h.hexdigest().lower() == expected_sha:
            continue
    url = m.get("url")
    if m.get("source") == "local" and not url:
        url = (Path(manifest_path).resolve().parent / "mods-local" / fname).as_uri()
    print(f"Syncing [{m['side']}]: {fname}")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; dundercraft-modpack-sync/1.0)",
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as out:
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            out.write(chunk)
    if expected_sha:
        h = hashlib.sha512()
        with open(dest, "rb") as df:
            for chunk in iter(lambda: df.read(65536), b""):
                h.update(chunk)
        if h.hexdigest().lower() != expected_sha:
            raise RuntimeError(f"SHA-512 mismatch for {fname}")

print(f"Synced {len(wanted)} server mods into {mods_dir}")
PYEOF

"$PY" - "$REPO_DIR" "$SERVER_DIR" <<'PYEOF'
import os, shutil, sys
from pathlib import Path

repo_dir = Path(sys.argv[1])
server_dir = Path(sys.argv[2])
state_file = server_dir / ".dundercraft-synced-files"
dp_dest = server_dir / ("world/datapacks" if (server_dir / "world").is_dir() else "datapacks-pending")
groups = {
    "config": server_dir / "config",
    "defaultconfigs": server_dir / "defaultconfigs",
    "datapacks": dp_dest,
}

# Remove pre-tracking stale files/dirs that were deleted before manifest tracking existed.
for legacy in (
    server_dir / "config/decursio_stages",
    server_dir / "config/firstaid-common.toml",
    server_dir / "defaultconfigs/firstaid-server.toml",
):
    if legacy.is_dir():
        shutil.rmtree(legacy)
    elif legacy.exists():
        legacy.unlink()

wanted = {}
for name, dest_root in groups.items():
    src_root = repo_dir / name
    if not src_root.is_dir():
        continue
    for p in src_root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(src_root).as_posix()
            wanted[f"{name}/{rel}"] = (p, dest_root / rel, dest_root)

if state_file.is_file():
    for line in state_file.read_text(encoding="utf-8").splitlines():
        key = line.strip()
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

for src, dest, _ in wanted.values():
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)

state_file.write_text("\n".join(sorted(wanted)) + "\n", encoding="utf-8")
PYEOF

if [ -f "$SERVER_DIR/config/sem-common.toml" ]; then
  # Only dedicated servers ship the PMC garrison rule.
  sed -i 's/^\([[:space:]]*enableVillageGarrison = \)false/\1true/' "$SERVER_DIR/config/sem-common.toml"
fi

# AssetSync forced resource packs (hash-check + enable on client; skip when current)
AS_PACKS="$SERVER_DIR/server/assetsync/upload/packs"
mkdir -p "$AS_PACKS"
if [ -f "$REPO_DIR/resourcepacks/Dundercraft-Required-Resources.zip" ]; then
  cp -f "$REPO_DIR/resourcepacks/Dundercraft-Required-Resources.zip" "$AS_PACKS/"
  echo "AssetSync pack staged in $AS_PACKS (run: assetsync apply)"
fi
