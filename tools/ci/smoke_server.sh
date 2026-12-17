#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
bash -n "$REPO_DIR/server/install-oracle.sh" "$REPO_DIR/server/sync-mods.sh"
exec python3 "$REPO_DIR/tools/ci/smoke_server.py" --repo "$REPO_DIR" "$@"
