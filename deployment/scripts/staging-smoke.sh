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
python3 "${DEPLOYMENT_DIR}/keycloak/render_realm.py" \
  --console-origin "${EAW_CONSOLE_ORIGIN:?Set EAW_CONSOLE_ORIGIN in the staging env file}" \
  --output "${DEPLOYMENT_DIR}/keycloak/eaw-realm.staging.json"
export KEYCLOAK_REALM_IMPORT_FILE="./keycloak/eaw-realm.staging.json"

cleanup() {
  if [[ "${KEEP_STAGING}" != "true" ]]; then
    "${COMPOSE[@]}" down --remove-orphans >/dev/null || true
  fi
}
trap cleanup EXIT

"${COMPOSE[@]}" config >/dev/null
"${COMPOSE[@]}" up -d app-db keycloak-db redis qdrant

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

wait_for_http() {
  local service="$1" url="$2" attempts="${3:-30}"
  local container_id network_name
  container_id="$("${COMPOSE[@]}" ps -q "${service}")"
  network_name="$(docker inspect -f '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}' "${container_id}")"
  for ((i=1; i<=attempts; i++)); do
    if docker run --rm --network "${network_name}" "${SMOKE_CURL_IMAGE:-curlimages/curl:8.12.1}" \
      --fail --silent --max-time 3 "${url}" >/dev/null 2>&1; then
      printf '%s: ready\n' "${service}"
      return 0
    fi
    sleep 2
  done
  echo "Timed out waiting for ${service}" >&2
  "${COMPOSE[@]}" logs --tail=80 "${service}" >&2 || true
  return 1
}

wait_for app-db 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
wait_for keycloak-db 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
wait_for redis 'redis-cli ping | grep -qx PONG'
wait_for_http qdrant 'http://qdrant:6333/readyz'

"${COMPOSE[@]}" up -d keycloak
wait_for_http keycloak 'http://keycloak:9000/health/ready' 60
wait_for_http keycloak 'http://keycloak:8080/realms/eaw/.well-known/openid-configuration' 60

"${COMPOSE[@]}" up -d --build langgraph api-gateway
wait_for langgraph 'python -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/health\", timeout=3)"'
wait_for api-gateway 'python -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/api/v1/health\", timeout=3)"'

printf 'Staging smoke test passed. PostgreSQL, Keycloak, Redis, Qdrant, LangGraph, and API are healthy.\n'
