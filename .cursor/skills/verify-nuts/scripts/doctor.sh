#!/usr/bin/env bash
# Read-only check: is this verify-nuts instance worth driving?
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
MARKER="$SKILL/.run/owned"
fail=0

say() { printf '%s\n' "$*"; }
bad() { printf 'FAIL %s\n' "$*" >&2; fail=1; }

if [[ ! -f "$MARKER" ]]; then
  bad "no verify-nuts ownership marker at .cursor/skills/verify-nuts/.run/owned"
else
  say "marker: verify-nuts"
fi

project="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' yufuquant_local_django 2>/dev/null || true)"
running="$(docker inspect -f '{{.State.Running}}' yufuquant_local_django 2>/dev/null || echo false)"
if [[ "$running" == "true" && "$project" == "verify-nuts" ]]; then
  say "django container: yufuquant_local_django project=verify-nuts running"
else
  bad "yufuquant_local_django is not a running verify-nuts container (project=${project:-missing} running=$running)"
fi

node_running="$(docker inspect -f '{{.State.Running}}' yufuquant_local_node 2>/dev/null || echo false)"
if [[ "$node_running" == "true" ]]; then
  say "node container: yufuquant_local_node running"
else
  bad "yufuquant_local_node is not running"
fi

if docker logs yufuquant_local_django 2>&1 | grep -q "Application startup complete"; then
  say "django log: Application startup complete"
else
  bad "django log is missing Application startup complete"
fi

if docker logs yufuquant_local_node 2>&1 | grep -q "App running at"; then
  say "node log: App running at"
else
  bad "node log is missing App running at"
fi

html="$(curl -fsS --max-time 10 http://127.0.0.1:8080/ || true)"
if grep -q "坚果数字货币量化交易系统" <<<"$html"; then
  say "console: http://127.0.0.1:8080/ title 坚果数字货币量化交易系统"
else
  bad "console at http://127.0.0.1:8080/ did not return the 坚果 title"
fi

if curl -fsS --max-time 10 http://127.0.0.1:8080/config.js | grep -q "restApiBaseUrl"; then
  say "console config.js is served"
else
  bad "http://127.0.0.1:8080/config.js is missing restApiBaseUrl"
fi

exchanges="$(curl -fsS --max-time 10 http://127.0.0.1:8000/api/v1/exchanges/ || true)"
if grep -q "币安" <<<"$exchanges"; then
  say "api: GET /api/v1/exchanges/ includes 币安"
else
  bad "GET /api/v1/exchanges/ did not include 币安 (init_db has not seeded exchanges)"
fi

cd "$ROOT"
export COMPOSE_PROJECT_NAME=verify-nuts
if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
else
  COMPOSE=(docker-compose)
fi
admin="$("${COMPOSE[@]}" -f local.yml exec -T django python -c 'import os,django; os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings.local"); django.setup(); from users.models import User; u=User.objects.filter(username="admin").first(); print("yes" if u and u.is_superuser else "no")' | tr -d '\r')"
if [[ "$admin" == "yes" ]]; then
  say "seed user admin exists and is a superuser"
else
  bad "seed user admin is missing"
fi

if [[ "$fail" != "0" ]]; then
  exit 1
fi
say "doctor: ok"
