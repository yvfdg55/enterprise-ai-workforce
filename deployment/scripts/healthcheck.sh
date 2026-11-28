#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${DEPLOYMENT_DIR}"

ENV_FILE="${DEPLOYMENT_DIR}/.env"
[[ -f "${ENV_FILE}" ]] || { echo "Missing ${ENV_FILE}; copy .env.example first." >&2; exit 1; }

set -a
# shellcheck disable=SC1091
source "${ENV_FILE}"
set +a

docker compose --env-file "${ENV_FILE}" -f docker-compose.yml ps

curl --fail --silent --show-error --max-time 20 \
  "${PAPERCLIP_PUBLIC_URL}/api/health" >/dev/null
printf 'Paperclip API health: OK\n'

curl --fail --silent --show-error --max-time 20 \
  "https://${DOMAIN}/" >/dev/null
printf 'EAW Console HTTP: OK\n'

curl --fail --silent --show-error --max-time 20 \
  "https://${DOMAIN}/api/v1/health" >/dev/null
printf 'EAW API Gateway HTTP: OK\n'

docker compose --env-file "${ENV_FILE}" -f docker-compose.yml exec -T langgraph \
  python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)' \
  >/dev/null
printf 'LangGraph health: OK\n'

docker compose --env-file "${ENV_FILE}" -f docker-compose.yml exec -T paperclip \
  sh -c 'test -d "$PAPERCLIP_HOME"' >/dev/null
printf 'Paperclip data directory: OK\n'
