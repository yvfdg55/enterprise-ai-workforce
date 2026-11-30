#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat >&2 <<'EOF'
Usage: staging-validate.sh --env-file <staging.env> [options]

Options:
  --compose-file <file>  Compose file (default: deployment/docker-compose.yml)
  --with-recovery        Run the destructive backup/restore drill after health checks
  --keep                 Keep staging containers running after validation
  --help                 Show this help
EOF
  exit 2
}

ENV_FILE=""
COMPOSE_FILE="deployment/docker-compose.yml"
WITH_RECOVERY=false
KEEP=false
while (($#)); do
  case "$1" in
    --env-file) [[ $# -ge 2 ]] || usage; ENV_FILE="$2"; shift 2 ;;
    --compose-file) [[ $# -ge 2 ]] || usage; COMPOSE_FILE="$2"; shift 2 ;;
    --with-recovery) WITH_RECOVERY=true; shift ;;
    --keep) KEEP=true; shift ;;
    --help) usage ;;
    *) echo "Unknown option: $1" >&2; usage ;;
  esac
done

[[ -n "${ENV_FILE}" ]] || { echo "--env-file is required." >&2; usage; }
[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}." >&2; exit 1; }
[[ -f "${COMPOSE_FILE}" ]] || { echo "Missing ${COMPOSE_FILE}." >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI is required." >&2; exit 1; }

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPLOYMENT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
required_vars=(APP_DB APP_DB_USER APP_DB_PASSWORD KEYCLOAK_DB KEYCLOAK_DB_USER KEYCLOAK_DB_PASSWORD KEYCLOAK_ADMIN_USER KEYCLOAK_ADMIN_PASSWORD KEYCLOAK_ADMIN_ALLOWED_CIDR KEYCLOAK_DOMAIN DOMAIN EAW_CONSOLE_ORIGIN EAW_OIDC_ISSUER_URL EAW_OIDC_AUDIENCE EAW_OIDC_JWKS_URL VITE_OIDC_AUTHORITY VITE_OIDC_CLIENT_ID VITE_OIDC_REDIRECT_URI VITE_OIDC_POST_LOGOUT_REDIRECT_URI)
for name in "${required_vars[@]}"; do
  [[ -n "${!name:-}" ]] || { echo "Missing required staging variable: ${name}" >&2; exit 1; }
done
[[ "${EAW_DEMO_MODE:-false}" != "true" ]] || { echo "Refusing Demo mode." >&2; exit 1; }
[[ "${EAW_REQUIRE_AUTH:-true}" == "true" ]] || { echo "EAW_REQUIRE_AUTH must be true in Staging." >&2; exit 1; }
[[ "${EAW_CONSOLE_ORIGIN}" == "https://${DOMAIN}" ]] || { echo "EAW_CONSOLE_ORIGIN must exactly match https://${DOMAIN}." >&2; exit 1; }
[[ "${EAW_OIDC_ISSUER_URL}" == "https://${KEYCLOAK_DOMAIN}/realms/eaw" ]] || { echo "EAW_OIDC_ISSUER_URL does not match the configured Keycloak hostname." >&2; exit 1; }
[[ "${EAW_OIDC_JWKS_URL}" == "http://keycloak:8080/realms/eaw/protocol/openid-connect/certs" ]] || { echo "EAW_OIDC_JWKS_URL must use the private Compose Keycloak endpoint." >&2; exit 1; }
[[ "${EAW_OIDC_AUDIENCE}" == "eaw-api" ]] || { echo "EAW_OIDC_AUDIENCE must match the Keycloak eaw-api audience mapper." >&2; exit 1; }
[[ "${VITE_EAW_MODE:-live}" == "live" ]] || { echo "VITE_EAW_MODE must be live in Staging." >&2; exit 1; }
[[ "${KEYCLOAK_ADMIN_ALLOWED_CIDR}" != *REPLACE_WITH* ]] || { echo "Set KEYCLOAK_ADMIN_ALLOWED_CIDR to a trusted VPN or administrator CIDR." >&2; exit 1; }
python3 - "${KEYCLOAK_ADMIN_ALLOWED_CIDR}" <<'PY'
import ipaddress, sys
try:
    network = ipaddress.ip_network(sys.argv[1], strict=False)
except ValueError:
    raise SystemExit("KEYCLOAK_ADMIN_ALLOWED_CIDR must be a valid IP address or CIDR.")
if network.prefixlen == 0:
    raise SystemExit("KEYCLOAK_ADMIN_ALLOWED_CIDR cannot allow the entire Internet.")
PY
[[ "${VITE_OIDC_AUTHORITY}" == "${EAW_OIDC_ISSUER_URL}" ]] || { echo "VITE_OIDC_AUTHORITY must match EAW_OIDC_ISSUER_URL." >&2; exit 1; }
[[ "${VITE_OIDC_REDIRECT_URI}" == "${EAW_CONSOLE_ORIGIN}/auth/callback" ]] || { echo "VITE_OIDC_REDIRECT_URI is inconsistent with the Console origin." >&2; exit 1; }
[[ "${VITE_OIDC_POST_LOGOUT_REDIRECT_URI}" == "${EAW_CONSOLE_ORIGIN}/auth/logout-callback" ]] || { echo "VITE_OIDC_POST_LOGOUT_REDIRECT_URI is inconsistent with the Console origin." >&2; exit 1; }
python3 "${DEPLOYMENT_DIR}/keycloak/render_realm.py" \
  --console-origin "${EAW_CONSOLE_ORIGIN}" \
  --output "${DEPLOYMENT_DIR}/keycloak/eaw-realm.staging.json"
export KEYCLOAK_REALM_IMPORT_FILE="./keycloak/eaw-realm.staging.json"

if [[ "${COMPOSE_FILE}" == *deployment/docker-compose.yml ]]; then
  image_vars=(PAPERCLIP_IMAGE PGVECTOR_IMAGE REDIS_IMAGE QDRANT_IMAGE CADDY_IMAGE PYTHON_BASE_IMAGE NODE_BASE_IMAGE NGINX_BASE_IMAGE KEYCLOAK_IMAGE)
  for name in "${image_vars[@]}"; do
    value="${!name:-}"
    [[ "${value}" == *@sha256:* ]] || { echo "${name} must use an immutable sha256 image digest." >&2; exit 1; }
    [[ "${value}" != *REPLACE_WITH* ]] || { echo "${name} still contains a placeholder." >&2; exit 1; }
  done
fi

COMPOSE=(docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
"${COMPOSE[@]}" version >/dev/null 2>&1 || { echo "Docker Compose plugin is required." >&2; exit 1; }
"${COMPOSE[@]}" config >/dev/null

cleanup() {
  local exit_code=$?
  if [[ "${KEEP}" != "true" ]]; then
    "${COMPOSE[@]}" down --remove-orphans >/dev/null 2>&1 || true
  fi
  return "${exit_code}"
}
trap cleanup EXIT

KEEP_STAGING=true ENV_FILE="${ENV_FILE}" COMPOSE_FILE="${COMPOSE_FILE}" \
  "${SCRIPT_DIR}/staging-smoke.sh"

# Validate the remaining externally-facing application services after core health checks.
"${COMPOSE[@]}" up -d paperclip console caddy >/dev/null

wait_for_exec() {
  local service="$1" command="$2" attempts="${3:-30}"
  for ((i=1; i<=attempts; i++)); do
    if "${COMPOSE[@]}" exec -T "${service}" sh -c "${command}" >/dev/null 2>&1; then
      printf '%s: ready\n' "${service}"
      return 0
    fi
    sleep 2
  done
  echo "Timed out waiting for ${service}" >&2
  "${COMPOSE[@]}" logs --tail=100 "${service}" >&2 || true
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
  "${COMPOSE[@]}" logs --tail=100 "${service}" >&2 || true
  return 1
}

wait_for_http paperclip 'http://paperclip:3100/api/health'
wait_for_http console 'http://console:8080/'
"${COMPOSE[@]}" ps

if [[ "${WITH_RECOVERY}" == "true" ]]; then
  STAGING_RECOVERY_DRILL=true ENV_FILE="${ENV_FILE}" COMPOSE_FILE="${COMPOSE_FILE}" \
    "${SCRIPT_DIR}/staging-recovery-drill.sh"
fi

printf 'Staging validation passed. core=healthy paperclip=healthy console=healthy compose=valid recovery=%s\n' "${WITH_RECOVERY}"
