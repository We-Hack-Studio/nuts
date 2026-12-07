#!/usr/bin/env bash
# Start the 坚果量化 local stack for verification and seed it.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
RUN_DIR="$SKILL/.run"
MARKER="$RUN_DIR/owned"
CONFIG_JS="$ROOT/frontend/public/config.js"
CONFIG_EXAMPLE="$ROOT/frontend/public/config.example.js"

if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  echo "docker compose is not installed" >&2
  exit 1
fi

cd "$ROOT"
export COMPOSE_PROJECT_NAME=verify-nuts

owned_by_us() {
  [[ -f "$MARKER" ]]
}

container_running() {
  local name="$1"
  docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null || echo false
}

for name in yufuquant_local_django yufuquant_local_node yufuquant_local_postgres yufuquant_local_redis yufuquant_local_celeryworker yufuquant_local_celerybeat; do
  if [[ "$(container_running "$name")" == "true" ]] && ! owned_by_us; then
    echo "refusing to start: $name is already running and was not started by verify-nuts" >&2
    exit 1
  fi
done

for port in 8000 8080; do
  if ss -ltn | awk '{print $4}' | grep -Eq "(^|:)${port}$"; then
    if ! owned_by_us; then
      echo "refusing to start: port $port is already in use" >&2
      exit 1
    fi
  fi
done

mkdir -p "$RUN_DIR"
if [[ ! -f "$CONFIG_JS" ]]; then
  cp "$CONFIG_EXAMPLE" "$CONFIG_JS"
  printf 'created-by-verify-nuts\n' > "$RUN_DIR/config-js-created"
  echo "created frontend/public/config.js from config.example.js"
fi

if owned_by_us && [[ "$(container_running yufuquant_local_django)" == "true" ]] && [[ "$(container_running yufuquant_local_node)" == "true" ]]; then
  echo "verify-nuts stack is already up"
else
  "${COMPOSE[@]}" -f local.yml build
  "${COMPOSE[@]}" -f local.yml up -d
fi

printf 'verify-nuts\n' > "$MARKER"

ready=0
for _ in $(seq 1 90); do
  django_log="$(docker logs yufuquant_local_django 2>&1 || true)"
  node_log="$(docker logs yufuquant_local_node 2>&1 || true)"
  if grep -q "Application startup complete" <<<"$django_log" && grep -q "App running at" <<<"$node_log"; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" != "1" ]]; then
  echo "stack did not become ready; django and node logs follow" >&2
  docker logs yufuquant_local_django 2>&1 | tail -40 >&2 || true
  docker logs yufuquant_local_node 2>&1 | tail -40 >&2 || true
  exit 1
fi

admin_exists="$("${COMPOSE[@]}" -f local.yml exec -T django python -c 'import os,django; os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings.local"); django.setup(); from users.models import User; print("yes" if User.objects.filter(username="admin").exists() else "no")' | tr -d '\r')"
if [[ "$admin_exists" != "yes" ]]; then
  "${COMPOSE[@]}" -f local.yml exec -T django python manage.py runscript yufuquant.scripts.db.init_db
fi

echo "ready: console http://127.0.0.1:8080/  api http://127.0.0.1:8000/api/v1/"
