#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${DEPLOYMENT_DIR}"

ENV_FILE="${DEPLOYMENT_DIR}/.env"
BACKUP_ROOT="${DEPLOYMENT_DIR}/backups"
COMPOSE=(docker compose --env-file "${ENV_FILE}" -f docker-compose.yml)
VOLUMES=(eaw-paperclip-data eaw-qdrant-data eaw-redis-data)
RUNNING_SERVICES=()
RESTORE_SUCCEEDED=0

usage() {
  echo "Usage: $0 <backup-directory> --confirm" >&2
  echo "WARNING: This replaces the current app database and persistent data volumes." >&2
  exit 2
}

[[ $# -eq 2 && "$2" == "--confirm" ]] || usage
[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}." >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI is required." >&2; exit 1; }
"${COMPOSE[@]}" version >/dev/null 2>&1 || { echo "Docker Compose plugin is required." >&2; exit 1; }

BACKUP_ROOT_REAL="$(realpath -e "${BACKUP_ROOT}")"
BACKUP_DIR="$(realpath -e "$1")"
[[ "${BACKUP_DIR}" == "${BACKUP_ROOT_REAL}/"* ]] || {
  echo "Backup directory must be inside ${BACKUP_ROOT_REAL}." >&2
  exit 1
}
[[ -f "${BACKUP_DIR}/MANIFEST.txt" && -f "${BACKUP_DIR}/SHA256SUMS" ]] || {
  echo "Backup manifest or checksum file is missing." >&2
  exit 1
}
[[ -f "${BACKUP_DIR}/app-db.dump" ]] || { echo "Database dump is missing." >&2; exit 1; }
for volume in "${VOLUMES[@]}"; do
  [[ -f "${BACKUP_DIR}/${volume}.tar.gz" ]] || {
    echo "Volume archive is missing: ${volume}.tar.gz" >&2
    exit 1
  }
done

(
  cd "${BACKUP_DIR}"
  sha256sum --check SHA256SUMS
)

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a

while IFS= read -r service; do
  case "${service}" in
    paperclip|langgraph|api-gateway|console|caddy|qdrant|redis) RUNNING_SERVICES+=("${service}") ;;
  esac
done < <("${COMPOSE[@]}" ps --services --status running)

finish_restore() {
  if ((RESTORE_SUCCEEDED)) && ((${#RUNNING_SERVICES[@]})); then
    "${COMPOSE[@]}" start "${RUNNING_SERVICES[@]}"
    echo "Previously running services restarted. Run ./scripts/healthcheck.sh to verify recovery."
  elif ((!RESTORE_SUCCEEDED)); then
    echo "Restore did not complete; affected services were left stopped for inspection." >&2
  fi
}
trap finish_restore EXIT

printf 'Stopping services before destructive restore.\n'
if ((${#RUNNING_SERVICES[@]})); then
  "${COMPOSE[@]}" stop "${RUNNING_SERVICES[@]}"
fi

printf 'Restoring PostgreSQL database from %s\n' "${BACKUP_DIR}/app-db.dump"
"${COMPOSE[@]}" exec -T app-db \
  pg_restore --clean --if-exists --no-owner --no-acl \
  --exit-on-error --single-transaction \
  -U "${APP_DB_USER}" -d "${APP_DB}" < "${BACKUP_DIR}/app-db.dump"

for volume in "${VOLUMES[@]}"; do
  printf 'Restoring volume %s\n' "${volume}"
  docker run --rm \
    --volume "${volume}:/target" \
    --volume "${BACKUP_DIR}:/backup:ro" \
    "${BACKUP_HELPER_IMAGE}" sh -c \
    'find /target -mindepth 1 -maxdepth 1 -exec rm -rf {} + && tar -xzf "/backup/$1.tar.gz" -C /target' \
    sh "${volume}"
done

RESTORE_SUCCEEDED=1
printf 'Restore completed from %s\n' "${BACKUP_DIR}"
