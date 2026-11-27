#!/usr/bin/env bash
set -Eeuo pipefail

# Enterprise AI Workforce bootstrapper.
# Safe to run repeatedly. It only creates/updates local .env and local services.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env"
PAPERCLIP_DIR="${PAPERCLIP_DIR:-${ROOT_DIR}/paperclip}"
OLLAMA_MODEL="${OLLAMA_MODEL:-qwen3:8b}"
SKIP_DOCKER_INSTALL="${SKIP_DOCKER_INSTALL:-0}"
SKIP_PAPERCLIP="${SKIP_PAPERCLIP:-0}"
SKIP_MODEL_PULL="${SKIP_MODEL_PULL:-0}"
DOCKER=(docker)

log() { printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
warn() { printf '\nWARNING: %s\n' "$*" >&2; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

as_root() {
  if [[ "${EUID}" -eq 0 ]]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    fail "This step requires root or sudo: $*"
  fi
}

install_base_packages() {
  local missing=()
  command -v curl >/dev/null 2>&1 || missing+=(curl)
  command -v git >/dev/null 2>&1 || missing+=(git)
  command -v openssl >/dev/null 2>&1 || missing+=(openssl)
  [[ "${#missing[@]}" -eq 0 ]] && return

  log "Installing base packages"
  case "$(uname -s)" in
    Darwin)
      if ! command -v brew >/dev/null 2>&1; then
        log "Homebrew not found; installing Homebrew"
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
        eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"
      fi
      brew install "${missing[@]}"
      ;;
    Linux)
      if command -v apt-get >/dev/null 2>&1; then
        as_root apt-get update
        as_root apt-get install -y ca-certificates "${missing[@]}"
      elif command -v dnf >/dev/null 2>&1; then
        as_root dnf install -y ca-certificates "${missing[@]}"
      elif command -v yum >/dev/null 2>&1; then
        as_root yum install -y ca-certificates "${missing[@]}"
      elif command -v pacman >/dev/null 2>&1; then
        as_root pacman -Sy --noconfirm ca-certificates "${missing[@]}"
      elif command -v apk >/dev/null 2>&1; then
        as_root apk add ca-certificates "${missing[@]}"
      else
        fail "No supported Linux package manager found. Install Git, curl, and OpenSSL manually."
      fi
      ;;
    *)
      fail "Unsupported shell OS. Use scripts/bootstrap.ps1 on Windows, or install Git, curl, and OpenSSL manually."
      ;;
  esac
}

install_docker() {
  if [[ "${SKIP_DOCKER_INSTALL}" == "1" ]]; then
    command -v docker >/dev/null 2>&1 || fail "Docker is missing and SKIP_DOCKER_INSTALL=1 was set."
    return
  fi

  if ! command -v docker >/dev/null 2>&1; then
    case "$(uname -s)" in
      Darwin)
        log "Docker not found; installing Docker Desktop with Homebrew"
        command -v brew >/dev/null 2>&1 || fail "Homebrew is required on macOS."
        brew install --cask docker
        open -a Docker
        ;;
      Linux)
        log "Docker not found; installing Docker Engine and Compose plugin"
        curl -fsSL https://get.docker.com | as_root sh
        ;;
      *)
        fail "Unsupported shell OS for Docker installation. Use scripts/bootstrap.ps1 on Windows."
        ;;
    esac
  fi

  command -v docker >/dev/null 2>&1 || fail "Docker installation did not complete."

  if ! docker compose version >/dev/null 2>&1; then
    case "$(uname -s)" in
      Darwin)
        warn "Docker Desktop is still starting; waiting for Docker Compose."
        for _ in $(seq 1 60); do
          docker compose version >/dev/null 2>&1 && break
          sleep 2
        done
        ;;
      Linux)
        warn "Docker Compose plugin is missing; installing Docker packages again."
        curl -fsSL https://get.docker.com | as_root sh
        ;;
    esac
  fi

  docker compose version >/dev/null 2>&1 || fail "Docker Compose is not available."

  if ! docker info >/dev/null 2>&1; then
    if command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
      DOCKER=(sudo docker)
    else
      fail "Docker is installed but the daemon is unavailable or the current user has no access. Start Docker and retry."
    fi
  fi
}

prepare_env() {
  if [[ ! -f "${ENV_FILE}" ]]; then
    log "Creating local .env from .env.example"
    cp "${ROOT_DIR}/.env.example" "${ENV_FILE}"
  else
    log "Using existing local .env"
  fi

  chmod 600 "${ENV_FILE}"

  # Replace only the example placeholder; never overwrite a real local secret.
  if grep -q '^APP_DB_PASSWORD=CHANGE_TO_LONG_RANDOM_SECRET$' "${ENV_FILE}"; then
    local password
    password="$(openssl rand -hex 32)"
    sed -i "s/^APP_DB_PASSWORD=.*/APP_DB_PASSWORD=${password}/" "${ENV_FILE}"
    log "Generated a local random database password"
  fi

  if grep -q '^OPENAI_API_KEY=$' "${ENV_FILE}" || grep -q '^ANTHROPIC_API_KEY=$' "${ENV_FILE}"; then
    warn "Cloud API keys are empty. Local Ollama mode will still work; add keys to .env only if required."
  fi
}

prepare_paperclip() {
  [[ "${SKIP_PAPERCLIP}" == "1" ]] && { log "Skipping Paperclip clone"; return; }
  command -v git >/dev/null 2>&1 || fail "Git is required."

  if [[ -d "${PAPERCLIP_DIR}/.git" ]]; then
    log "Paperclip already exists; pulling latest changes"
    git -C "${PAPERCLIP_DIR}" pull --ff-only
  elif [[ -e "${PAPERCLIP_DIR}" ]]; then
    warn "${PAPERCLIP_DIR} exists but is not a Git clone; leaving it unchanged."
  else
    log "Cloning Paperclip"
    git clone https://github.com/paperclipai/paperclip.git "${PAPERCLIP_DIR}"
  fi
}

start_services() {
  cd "${ROOT_DIR}"
  log "Validating Docker Compose configuration"
  "${DOCKER[@]}" compose --env-file "${ENV_FILE}" config >/dev/null

  log "Starting Enterprise AI Workforce services"
  "${DOCKER[@]}" compose --env-file "${ENV_FILE}" up -d
  "${DOCKER[@]}" compose --env-file "${ENV_FILE}" ps
}

load_ollama_model() {
  [[ "${SKIP_MODEL_PULL}" == "1" ]] && { log "Skipping Ollama model download"; return; }

  log "Waiting for Ollama container"
  for _ in $(seq 1 30); do
    if "${DOCKER[@]}" inspect -f '{{.State.Running}}' eaw-ollama 2>/dev/null | grep -q true; then
      break
    fi
    sleep 2
  done

  "${DOCKER[@]}" inspect -f '{{.State.Running}}' eaw-ollama 2>/dev/null | grep -q true || fail "eaw-ollama did not become ready."
  log "Pulling Ollama model: ${OLLAMA_MODEL}"
  "${DOCKER[@]}" exec eaw-ollama ollama pull "${OLLAMA_MODEL}"
  "${DOCKER[@]}" exec eaw-ollama ollama list
}

main() {
  cd "${ROOT_DIR}"
  log "Enterprise AI Workforce bootstrap started"
  install_base_packages
  install_docker
  prepare_env
  prepare_paperclip
  start_services
  load_ollama_model
  log "Bootstrap completed successfully"
  log "Run an interactive model session with: docker exec -it eaw-ollama ollama run ${OLLAMA_MODEL}"
}

main "$@"
