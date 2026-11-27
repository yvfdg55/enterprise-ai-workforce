#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${DEPLOYMENT_DIR}"

ENV_FILE="${DEPLOYMENT_DIR}/.env"
BACKUP_DIR="${DEPLOYMENT_DIR}/backups"
TIMESTAMP="$(date -u '+%Y%m%dT%H%M%SZ')"
OUTPUT="${BACKUP_DIR}/app-db-${TIMESTAMP}.sql.gz"

[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}; copy .env.example first." >&2; exit 1; }
mkdir -p "${BACKUP_DIR}"

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a

printf 'Creating database backup: %s\n' "${OUTPUT}"
docker compose --env-file "${ENV_FILE}" -f docker-compose.yml exec -T app-db \
  pg_dump -U "${APP_DB_USER}" -d "${APP_DB}" | gzip > "${OUTPUT}"

chmod 600 "${OUTPUT}"
printf 'Backup completed.\n'
