#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
SERVER_DIR="/home/ubuntu/minecraft-servers/servers/dundercraft/data"
WORLD_DIR="/home/ubuntu/minecraft-servers/worlds/dundercraft"
BACKUP_ROOT="/home/ubuntu/minecraft-servers/backups"
COMPOSE_FILE="/home/ubuntu/minecraft-servers/docker-compose.yml"
CONTAINER="mc-dundercraft"
BASELINE_REPO_DIR=""
TARGET_SHA=""
DRY_RUN=0
NO_DOCKER=0
SKIP_DOWNLOADS=0
HEALTH_TIMEOUT=300

while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo-dir) REPO_DIR="$2"; shift 2 ;;
    --server-dir) SERVER_DIR="$2"; shift 2 ;;
    --world-dir) WORLD_DIR="$2"; shift 2 ;;
    --backup-root) BACKUP_ROOT="$2"; shift 2 ;;
    --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
    --container) CONTAINER="$2"; shift 2 ;;
    --baseline-repo-dir) BASELINE_REPO_DIR="$2"; shift 2 ;;
    --sha) TARGET_SHA="$2"; shift 2 ;;
    --health-timeout) HEALTH_TIMEOUT="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --no-docker) NO_DOCKER=1; shift ;;
    --skip-downloads) SKIP_DOWNLOADS=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if python3 -c "import sys" >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi
HELPER="$SCRIPT_DIR/deploy_sync.py"

if [ -z "$TARGET_SHA" ] && git -C "$REPO_DIR" rev-parse HEAD >/dev/null 2>&1; then
  TARGET_SHA="$(git -C "$REPO_DIR" rev-parse HEAD)"
fi
SHORT_SHA="${TARGET_SHA:0:7}"
[ -n "$SHORT_SHA" ] || SHORT_SHA="manual"

STAGE_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$STAGE_DIR"
}
trap cleanup EXIT

"$PY" "$HELPER" validate-manifest --repo-dir "$REPO_DIR"

PLAN_ARGS=(
  plan-and-stage
  --repo-dir "$REPO_DIR"
  --server-dir "$SERVER_DIR"
  --stage-dir "$STAGE_DIR"
)
[ -n "$WORLD_DIR" ] && [ -d "$WORLD_DIR" ] && PLAN_ARGS+=(--world-dir "$WORLD_DIR")
[ -n "$BASELINE_REPO_DIR" ] && PLAN_ARGS+=(--baseline-repo-dir "$BASELINE_REPO_DIR")
[ "$SKIP_DOWNLOADS" -eq 1 ] && PLAN_ARGS+=(--skip-downloads)

"$PY" "$HELPER" "${PLAN_ARGS[@]}" > "$STAGE_DIR/plan.json"

CHANGED="$("$PY" -c "import json,sys; print('1' if json.load(open(sys.argv[1]))['changed'] else '0')" "$STAGE_DIR/plan.json")"
ASSETSYNC_CHANGED="$("$PY" -c "import json,sys; print('1' if json.load(open(sys.argv[1]))['assetsync_changed'] else '0')" "$STAGE_DIR/plan.json")"

container_state() {
  docker inspect -f '{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER" 2>/dev/null || echo "missing|none"
}

wait_for_healthy() {
  local deadline=$((SECONDS + HEALTH_TIMEOUT))
  while [ "$SECONDS" -lt "$deadline" ]; do
    local state status health
    state="$(container_state)"
    status="${state%%|*}"
    health="${state##*|}"
    if [ "$status" = "running" ] && { [ "$health" = "healthy" ] || [ "$health" = "none" ]; }; then
      return 0
    fi
    if [ "$status" = "exited" ] || [ "$status" = "dead" ] || [ "$status" = "missing" ]; then
      echo "Container $CONTAINER entered bad state: $state" >&2
      return 1
    fi
    sleep 5
  done
  echo "Timed out waiting for $CONTAINER health after ${HEALTH_TIMEOUT}s (state=$(container_state))" >&2
  return 1
}

verify_docker_health() {
  local state status health
  state="$(container_state)"
  status="${state%%|*}"
  health="${state##*|}"
  echo "Container $CONTAINER state: status=$status health=$health"
  if [ "$status" != "running" ]; then
    echo "ERROR: $CONTAINER is not running ($state)" >&2
    return 1
  fi
  if [ "$health" != "healthy" ] && [ "$health" != "none" ]; then
    wait_for_healthy
  fi
  docker exec "$CONTAINER" rcon-cli list
}

if [ "$CHANGED" -eq 0 ]; then
  echo "[NO-OP] Managed files match live server for ${TARGET_SHA}; skipping apply and restart."
  if [ "$DRY_RUN" -eq 0 ]; then
    "$PY" "$HELPER" record-noop --stage-dir "$STAGE_DIR" --server-dir "$SERVER_DIR" --sha "$TARGET_SHA"
    "$PY" "$HELPER" verify-live --repo-dir "$REPO_DIR" --server-dir "$SERVER_DIR" ${WORLD_DIR:+--world-dir "$WORLD_DIR"}
    if [ "$NO_DOCKER" -eq 0 ]; then
      verify_docker_health
    fi
  fi
  exit 0
fi

echo "[PLAN] Changes detected for ${TARGET_SHA}:"
"$PY" -c "
import json, sys
p = json.load(open(sys.argv[1]))
print('  mods sync:', len(p['mods']['sync']), 'remove:', len(p['mods']['remove']))
for g, a in p['groups'].items():
    print(f'  {g}: copy={len(a[\"copy\"])} remove={len(a[\"remove\"])}')
print('  legacy_removals:', p['legacy_removals'], 'assetsync_changed:', p['assetsync_changed'])
" "$STAGE_DIR/plan.json"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] Staging and validation passed; no production files or containers modified."
  exit 0
fi

TS="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${BACKUP_ROOT}/dundercraft-pre-${SHORT_SHA}-${TS}"
mkdir -p "$BACKUP_DIR"

WAS_RUNNING=0
if [ "$NO_DOCKER" -eq 0 ]; then
  STATE="$(container_state)"
  if [ "${STATE%%|*}" = "running" ]; then
    WAS_RUNNING=1
    docker exec "$CONTAINER" rcon-cli "say [Deploy] Applying modpack update ${SHORT_SHA}; restarting shortly." >/dev/null 2>&1 || true
    docker exec "$CONTAINER" rcon-cli "save-all" >/dev/null 2>&1 || true
    sleep 2
    docker compose -f "$COMPOSE_FILE" stop -t 120 "$CONTAINER"
  fi
fi

# Back up managed directories and server state (never duplicating full world regions).
"$PY" "$HELPER" backup --server-dir "$SERVER_DIR" ${WORLD_DIR:+--world-dir "$WORLD_DIR"} --backup-dir "$BACKUP_DIR"

restore_backup() {
  echo "[ROLLBACK] Restoring backup from $BACKUP_DIR..." >&2
  if [ "$NO_DOCKER" -eq 0 ]; then
    docker compose -f "$COMPOSE_FILE" stop -t 120 "$CONTAINER" >/dev/null 2>&1 || true
  fi
  if [ -f "$BACKUP_DIR/state.tar.gz" ]; then
    "$PY" "$HELPER" restore --server-dir "$SERVER_DIR" ${WORLD_DIR:+--world-dir "$WORLD_DIR"} --backup-dir "$BACKUP_DIR"
  fi
  if [ "$NO_DOCKER" -eq 0 ] && [ "$WAS_RUNNING" -eq 1 ]; then
    docker compose -f "$COMPOSE_FILE" up -d "$CONTAINER"
    wait_for_healthy || true
  fi
  echo "[ROLLBACK] Complete." >&2
}

APPLY_FAILED=0
if ! "$PY" "$HELPER" apply --stage-dir "$STAGE_DIR" --server-dir "$SERVER_DIR" ${WORLD_DIR:+--world-dir "$WORLD_DIR"} --sha "$TARGET_SHA"; then
  APPLY_FAILED=1
fi

if [ "$APPLY_FAILED" -eq 0 ] && ! "$PY" "$HELPER" verify-live --repo-dir "$REPO_DIR" --server-dir "$SERVER_DIR" ${WORLD_DIR:+--world-dir "$WORLD_DIR"}; then
  APPLY_FAILED=1
fi

if [ "$APPLY_FAILED" -eq 0 ] && [ "$NO_DOCKER" -eq 0 ]; then
  if ! docker compose -f "$COMPOSE_FILE" up -d "$CONTAINER" || ! wait_for_healthy; then
    docker logs --tail 80 "$CONTAINER" >&2 || true
    APPLY_FAILED=1
  else
    if ! docker exec "$CONTAINER" rcon-cli list; then
      APPLY_FAILED=1
    elif [ "$ASSETSYNC_CHANGED" -eq 1 ]; then
      docker exec "$CONTAINER" rcon-cli "assetsync apply" || true
    fi
  fi
fi

if [ "$APPLY_FAILED" -ne 0 ]; then
  restore_backup
  exit 1
fi

echo "[OK] Deployed ${TARGET_SHA} cleanly (backup: ${BACKUP_DIR})."
