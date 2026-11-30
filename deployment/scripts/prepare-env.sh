#!/usr/bin/env bash
set -Eeuo pipefail

DEPLOYMENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${DEPLOYMENT_DIR}/.env"
TEMPLATE="${DEPLOYMENT_DIR}/.env.example"

if [[ ! -f "${ENV_FILE}" ]]; then
  cp "${TEMPLATE}" "${ENV_FILE}"
  echo "Created deployment/.env from the example template."
fi

python3 - "${ENV_FILE}" <<'PY'
from pathlib import Path
import secrets
import sys

path = Path(sys.argv[1])
template = path.parent / ".env.example"
current_text = path.read_text(encoding="utf-8")
template_lines = template.read_text(encoding="utf-8").splitlines()
existing_keys = {
    line.split("=", 1)[0]
    for line in current_text.splitlines()
    if "=" in line and not line.lstrip().startswith("#")
}
missing_lines = [
    line for line in template_lines
    if "=" in line
    and not line.lstrip().startswith("#")
    and line.split("=", 1)[0] not in existing_keys
]
if missing_lines:
    current_text = current_text.rstrip("\n") + "\n" + "\n".join(missing_lines) + "\n"
    path.write_text(current_text, encoding="utf-8")

placeholders = {
    "BETTER_AUTH_SECRET": "GENERATE_RANDOM_SECRET",
    "PAPERCLIP_TOOL_ACTION_SIGNING_SECRET": "GENERATE_ANOTHER_SECRET",
    "APP_DB_PASSWORD": "GENERATE_DATABASE_PASSWORD",
    "KEYCLOAK_DB_PASSWORD": "GENERATE_KEYCLOAK_DATABASE_PASSWORD",
    "KEYCLOAK_ADMIN_PASSWORD": "GENERATE_KEYCLOAK_ADMIN_PASSWORD",
}
lines = path.read_text(encoding="utf-8").splitlines()
updated = []
generated = []
for line in lines:
    if "=" not in line or line.lstrip().startswith("#"):
        updated.append(line)
        continue
    key, value = line.split("=", 1)
    if key in placeholders and value == placeholders[key]:
        updated.append(f"{key}={secrets.token_hex(32)}")
        generated.append(key)
    else:
        updated.append(line)
path.write_text("\n".join(updated) + "\n", encoding="utf-8")
path.chmod(0o600)
for key in generated:
    print(f"Generated a 256-bit value for {key}.")
if not generated:
    print("No example secrets needed generation; existing values were preserved.")
PY

chmod 600 "${ENV_FILE}"
echo "Set DOMAIN, PAPERCLIP_DOMAIN, PAPERCLIP_PUBLIC_URL, and all runtime/build image values to real hostnames and tested @sha256 digests before deployment."
