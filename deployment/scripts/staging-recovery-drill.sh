#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-${DEPLOYMENT_DIR}/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-${DEPLOYMENT_DIR}/docker-compose.yml}"
COMPOSE=(docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
BACKUP_SCRIPT="${DEPLOYMENT_DIR}/scripts/backup.sh"
RESTORE_SCRIPT="${DEPLOYMENT_DIR}/scripts/restore.sh"
STARTED_AT="$(date +%s)"

[[ "${STAGING_RECOVERY_DRILL:-false}" == "true" ]] || {
  echo "Refusing destructive recovery drill. Set STAGING_RECOVERY_DRILL=true explicitly." >&2
  exit 2
}
[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}." >&2; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "Docker CLI is required." >&2; exit 1; }
"${COMPOSE[@]}" version >/dev/null 2>&1 || { echo "Docker Compose plugin is required." >&2; exit 1; }

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a
[[ "${EAW_DEMO_MODE:-false}" != "true" ]] || { echo "Recovery drill refuses EAW_DEMO_MODE=true." >&2; exit 1; }

"${COMPOSE[@]}" config >/dev/null
"${COMPOSE[@]}" up -d app-db redis qdrant >/dev/null

SENTINEL_ID="recovery-$(date -u +%Y%m%dT%H%M%SZ)-$$"
SENTINEL_VALUE="before-restore-${SENTINEL_ID}"
"${COMPOSE[@]}" exec -T app-db psql -v ON_ERROR_STOP=1 -U "${APP_DB_USER}" -d "${APP_DB}" \
  -v sentinel_id="${SENTINEL_ID}" -v sentinel_value="${SENTINEL_VALUE}" \
  -c 'CREATE TABLE IF NOT EXISTS eaw_recovery_drill (id text PRIMARY KEY, value text NOT NULL); INSERT INTO eaw_recovery_drill(id, value) VALUES (:'"'"'sentinel_id'"'"', :'"'"'sentinel_value'"'"') ON CONFLICT (id) DO UPDATE SET value = EXCLUDED.value;'

"${BACKUP_SCRIPT}"
BACKUP_DIR="$(find "${DEPLOYMENT_DIR}/backups" -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' | sort -nr | head -n1 | cut -d' ' -f2-)"
[[ -n "${BACKUP_DIR}" && -f "${BACKUP_DIR}/SHA256SUMS" ]] || { echo "Backup directory was not created." >&2; exit 1; }

MUTATED_VALUE="after-backup-mutation-${SENTINEL_ID}"
"${COMPOSE[@]}" exec -T app-db psql -v ON_ERROR_STOP=1 -U "${APP_DB_USER}" -d "${APP_DB}" \
  -v sentinel_id="${SENTINEL_ID}" -v sentinel_value="${MUTATED_VALUE}" \
  -c 'UPDATE eaw_recovery_drill SET value = :'"'"'sentinel_value'"'"' WHERE id = :'"'"'sentinel_id'"'"';'

"${RESTORE_SCRIPT}" "${BACKUP_DIR}" --confirm
RESTORED_VALUE="$(${COMPOSE[@]} exec -T app-db psql -At -U "${APP_DB_USER}" -d "${APP_DB}" \
  -v sentinel_id="${SENTINEL_ID}" -c 'SELECT value FROM eaw_recovery_drill WHERE id = :'"'"'sentinel_id'"'"';' | tr -d '\r\n')"
[[ "${RESTORED_VALUE}" == "${SENTINEL_VALUE}" ]] || {
  echo "Recovery verification failed: expected sentinel to be restored." >&2
  exit 1
}

FINISHED_AT="$(date +%s)"
RTO_SECONDS=$((FINISHED_AT - STARTED_AT))
printf 'Recovery drill passed. backup=%s rto_seconds=%s sentinel_restored=true\n' "${BACKUP_DIR}" "${RTO_SECONDS}"
