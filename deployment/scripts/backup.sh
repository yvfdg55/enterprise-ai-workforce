#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${DEPLOYMENT_DIR}"

ENV_FILE="${DEPLOYMENT_DIR}/.env"
BACKUP_ROOT="${DEPLOYMENT_DIR}/backups"
TIMESTAMP="$(date -u '+%Y%m%dT%H%M%SZ')"
BACKUP_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
COMPOSE=(docker compose --env-file "${ENV_FILE}" -f docker-compose.yml)
VOLUMES=(eaw-paperclip-data eaw-qdrant-data eaw-redis-data)
RUNNING_SERVICES=()

[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}; copy .env.example first." >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI is required." >&2; exit 1; }
"${COMPOSE[@]}" version >/dev/null 2>&1 || { echo "Docker Compose plugin is required." >&2; exit 1; }
set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a
mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_ROOT}" "${BACKUP_DIR}"

while IFS= read -r service; do
  case "${service}" in
    paperclip|langgraph|api-gateway|console|caddy|qdrant|redis) RUNNING_SERVICES+=("${service}") ;;
  esac
done < <("${COMPOSE[@]}" ps --services --status running)

restart_services() {
  local exit_code=$?
  if ((${#RUNNING_SERVICES[@]})); then
    "${COMPOSE[@]}" start "${RUNNING_SERVICES[@]}" >/dev/null || \
      echo "WARNING: Could not restart all previously running services." >&2
  fi
  return "${exit_code}"
}
trap restart_services EXIT

# Quiesce writers so the Paperclip files, vector index, cache and DB dump align.
if ((${#RUNNING_SERVICES[@]})); then
  "${COMPOSE[@]}" stop "${RUNNING_SERVICES[@]}"
fi

printf 'Creating PostgreSQL backup in %s\n' "${BACKUP_DIR}"
"${COMPOSE[@]}" exec -T app-db \
  pg_dump --format=custom --no-owner --no-acl \
  -U "${APP_DB_USER}" -d "${APP_DB}" > "${BACKUP_DIR}/app-db.dump"

for volume in "${VOLUMES[@]}"; do
  docker volume inspect "${volume}" >/dev/null
  printf 'Archiving volume %s\n' "${volume}"
  docker run --rm \
    --volume "${volume}:/source:ro" \
    --volume "${BACKUP_DIR}:/backup" \
    "${BACKUP_HELPER_IMAGE}" \
    tar -czf "/backup/${volume}.tar.gz" -C /source .
done

{
  printf 'created_utc=%s\n' "${TIMESTAMP}"
  printf 'postgres_dump=app-db.dump\n'
  printf 'volume_archives=%s\n' "${VOLUMES[*]}"
  printf 'omitted_rebuildable_data=ollama-model-cache,caddy-certificates\n'
} > "${BACKUP_DIR}/MANIFEST.txt"

(
  cd "${BACKUP_DIR}"
  sha256sum app-db.dump eaw-paperclip-data.tar.gz eaw-qdrant-data.tar.gz eaw-redis-data.tar.gz > SHA256SUMS
)
find "${BACKUP_DIR}" -type f -exec chmod 600 {} +
printf 'Backup completed. Services that were running have been restarted.\n'
