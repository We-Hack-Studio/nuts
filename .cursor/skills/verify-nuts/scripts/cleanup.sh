#!/usr/bin/env bash
# Remove the verify-nuts instance and its scratch state. Keep proof artifacts.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
RUN_DIR="$SKILL/.run"
MARKER="$RUN_DIR/owned"

if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  COMPOSE=()
fi

if [[ -f "$MARKER" ]]; then
  if [[ ${#COMPOSE[@]} -eq 0 ]]; then
    echo "docker compose is not installed; cannot stop the owned stack" >&2
    exit 1
  fi
  project="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' yufuquant_local_django 2>/dev/null || true)"
  if [[ -n "$project" && "$project" != "verify-nuts" ]]; then
    echo "refusing to stop yufuquant_local_django: compose project is $project, not verify-nuts" >&2
    exit 1
  fi
  cd "$ROOT"
  COMPOSE_PROJECT_NAME=verify-nuts "${COMPOSE[@]}" -f local.yml down -v
else
  echo "no verify-nuts ownership marker; not stopping containers"
fi

if [[ -f "$RUN_DIR/browser.pid" ]]; then
  kill "$(cat "$RUN_DIR/browser.pid")" 2>/dev/null || true
fi

if [[ -f "$RUN_DIR/config-js-created" ]]; then
  rm -f "$ROOT/frontend/public/config.js"
fi

rm -rf "$RUN_DIR"
echo "cleanup done; artifacts under .cursor/skills/verify-nuts/artifacts were left in place"
