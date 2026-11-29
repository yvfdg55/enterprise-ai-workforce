#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${DEPLOYMENT_DIR}"
ENV_FILE="${DEPLOYMENT_DIR}/.env"

fail() { echo "Preflight failed: $*" >&2; exit 1; }
[[ -f "${ENV_FILE}" ]] || fail "deployment/.env is missing; run ./scripts/prepare-env.sh first."

mode="$(stat -c '%a' "${ENV_FILE}" 2>/dev/null || stat -f '%Lp' "${ENV_FILE}")"
[[ "${mode}" == "600" ]] || fail "deployment/.env permissions must be 600 (currently ${mode})."

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a

[[ -n "${DOMAIN:-}" && "${DOMAIN}" != "eaw.example.com" ]] || fail "Set DOMAIN to the actual private EAW Console hostname."
[[ -n "${PAPERCLIP_DOMAIN:-}" && "${PAPERCLIP_DOMAIN}" != "paperclip.example.com" ]] || fail "Set PAPERCLIP_DOMAIN to the actual private Paperclip hostname."
[[ "${DOMAIN}" != "${PAPERCLIP_DOMAIN}" ]] || fail "DOMAIN and PAPERCLIP_DOMAIN must be different hostnames."
[[ -n "${PAPERCLIP_PUBLIC_URL:-}" && "${PAPERCLIP_PUBLIC_URL}" != "https://paperclip.example.com" ]] || fail "Set PAPERCLIP_PUBLIC_URL to the Paperclip hostname URL."
[[ "${PAPERCLIP_PUBLIC_URL}" == https://* || "${PAPERCLIP_PUBLIC_URL}" == http://localhost* ]] || fail "Use HTTPS except for a localhost-only test."
[[ "${PAPERCLIP_PUBLIC_URL}" == "https://${PAPERCLIP_DOMAIN}" || "${PAPERCLIP_PUBLIC_URL}" == http://localhost* ]] || fail "PAPERCLIP_PUBLIC_URL must match PAPERCLIP_DOMAIN."
[[ "${EAW_DEMO_MODE:-false}" == "false" ]] || fail "EAW_DEMO_MODE must remain false for production deployment."
[[ "${EAW_REQUIRE_AUTH:-false}" == "true" ]] || fail "EAW_REQUIRE_AUTH must be true for production deployment."
[[ -n "${EAW_OIDC_ISSUER_URL:-}" && "${EAW_OIDC_ISSUER_URL}" != *example.com* ]] || fail "Set EAW_OIDC_ISSUER_URL to the real OIDC issuer."
[[ -n "${EAW_OIDC_AUDIENCE:-}" && "${EAW_OIDC_AUDIENCE}" != "eaw-api" ]] || fail "Set EAW_OIDC_AUDIENCE to the registered API audience."
[[ -n "${EAW_OIDC_JWKS_URL:-}" && "${EAW_OIDC_JWKS_URL}" != *example.com* ]] || fail "Set EAW_OIDC_JWKS_URL to the real OIDC JWKS endpoint."

for image_var in PAPERCLIP_IMAGE PGVECTOR_IMAGE REDIS_IMAGE QDRANT_IMAGE OLLAMA_IMAGE CADDY_IMAGE BACKUP_HELPER_IMAGE PYTHON_BASE_IMAGE NODE_BASE_IMAGE NGINX_BASE_IMAGE; do
  image="${!image_var:-}"
  [[ -n "${image}" ]] || fail "${image_var} is not set."
  [[ "${image}" =~ @sha256:[0-9a-fA-F]{64}$ ]] || fail "${image_var} must use a tested immutable @sha256 image digest."
done

for secret_var in BETTER_AUTH_SECRET PAPERCLIP_TOOL_ACTION_SIGNING_SECRET APP_DB_PASSWORD; do
  secret="${!secret_var:-}"
  [[ "${secret}" =~ ^[0-9a-fA-F]{64}$ ]] || fail "${secret_var} must be a generated 64-character hexadecimal secret. Run ./scripts/prepare-env.sh for placeholders."
done
[[ "${BETTER_AUTH_SECRET}" != "${PAPERCLIP_TOOL_ACTION_SIGNING_SECRET}" ]] || fail "Paperclip auth and tool-action signing secrets must be independent."

command -v docker >/dev/null 2>&1 || fail "Docker CLI is unavailable."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
docker compose --env-file "${ENV_FILE}" -f docker-compose.yml config >/dev/null

echo "Preflight passed. Compose configuration is valid and placeholders are cleared."
