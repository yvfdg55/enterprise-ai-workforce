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

if command -v curl >/dev/null 2>&1; then
  curl --fail --silent --show-error http://127.0.0.1:18000/health >/dev/null
  printf 'LangGraph health: OK\n'
else
  docker compose --env-file "${ENV_FILE}" -f docker-compose.yml exec -T langgraph \
    python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)' \
    >/dev/null
  printf 'LangGraph health: OK (checked from container)\n'
fi
