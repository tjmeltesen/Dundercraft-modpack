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

if [ -d "$REPO_DIR/config" ]; then
  cp -r "$REPO_DIR/config/." "$SERVER_DIR/config/"
  if [ -f "$REPO_DIR/config/sem-common.toml" ]; then
    # Only dedicated servers ship the PMC garrison rule.
    sed -i 's/^\([[:space:]]*enableVillageGarrison = \)false/\1true/' "$SERVER_DIR/config/sem-common.toml"
  fi
fi

if [ -d "$REPO_DIR/defaultconfigs" ]; then
  cp -r "$REPO_DIR/defaultconfigs/." "$SERVER_DIR/defaultconfigs/"
fi

# Ship datapacks into world/datapacks when world exists (else stage for first boot)
if [ -d "$REPO_DIR/datapacks" ]; then
  if [ -d "$SERVER_DIR/world" ]; then
    mkdir -p "$SERVER_DIR/world/datapacks"
    cp -r "$REPO_DIR/datapacks/." "$SERVER_DIR/world/datapacks/"
  else
    mkdir -p "$SERVER_DIR/datapacks-pending"
    cp -r "$REPO_DIR/datapacks/." "$SERVER_DIR/datapacks-pending/"
  fi
fi

# AssetSync forced resource packs (hash-check + enable on client; skip when current)
AS_PACKS="$SERVER_DIR/server/assetsync/upload/packs"
mkdir -p "$AS_PACKS"
if [ -f "$REPO_DIR/resourcepacks/Dundercraft-Required-Resources.zip" ]; then
  cp -f "$REPO_DIR/resourcepacks/Dundercraft-Required-Resources.zip" "$AS_PACKS/"
  echo "AssetSync pack staged in $AS_PACKS (run: assetsync apply)"
fi
