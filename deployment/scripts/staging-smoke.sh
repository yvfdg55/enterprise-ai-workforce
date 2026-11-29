#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-${DEPLOYMENT_DIR}/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-${DEPLOYMENT_DIR}/docker-compose.yml}"
COMPOSE=(docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
KEEP_STAGING="${KEEP_STAGING:-false}"

[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}; create it from .env.example with staging values." >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI is required." >&2; exit 1; }
"${COMPOSE[@]}" version >/dev/null 2>&1 || { echo "Docker Compose plugin is required." >&2; exit 1; }

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a
[[ "${EAW_DEMO_MODE:-false}" != "true" ]] || { echo "Staging smoke test refuses EAW_DEMO_MODE=true." >&2; exit 1; }

cleanup() {
  if [[ "${KEEP_STAGING}" != "true" ]]; then
    "${COMPOSE[@]}" down --remove-orphans >/dev/null || true
  fi
}
trap cleanup EXIT

"${COMPOSE[@]}" config >/dev/null
"${COMPOSE[@]}" up -d app-db redis qdrant

wait_for() {
  local name="$1" command="$2" attempts="${3:-30}"
  for ((i=1; i<=attempts; i++)); do
    if "${COMPOSE[@]}" exec -T "${name}" sh -c "${command}" >/dev/null 2>&1; then
      printf '%s: ready\n' "${name}"
      return 0
    fi
    sleep 2
  done
  echo "Timed out waiting for ${name}" >&2
  "${COMPOSE[@]}" logs --tail=80 "${name}" >&2 || true
  return 1
}

wait_for app-db 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
wait_for redis 'redis-cli ping | grep -qx PONG'
wait_for qdrant 'command -v curl >/dev/null && curl --fail --silent http://127.0.0.1:6333/readyz'

"${COMPOSE[@]}" up -d --build langgraph api-gateway
wait_for langgraph 'python -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/health\", timeout=3)"'
wait_for api-gateway 'python -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/api/v1/health\", timeout=3)"'

printf 'Staging smoke test passed. PostgreSQL, Redis, Qdrant, LangGraph, and API are healthy.\n'
