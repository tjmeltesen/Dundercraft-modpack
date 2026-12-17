#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVER_DIR="${1:-$HOME/dundercraft-server}"

PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)' >/dev/null 2>&1; then
    PY="$cand"
    break
  fi
done

if [ -z "$PY" ]; then
  echo "ERROR: Python 3 is required to parse mods-manifest.json" >&2
  exit 1
fi

exec "$PY" "$REPO_DIR/server/sync_pack.py" "$REPO_DIR" "$SERVER_DIR"
