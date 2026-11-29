#!/usr/bin/env bash
set -euo pipefail

KUSTOMIZE_DIR="${1:-deployment/k8s/overlays/production}"
NAMESPACE="${NAMESPACE:-eaw}"
command -v kubectl >/dev/null || { echo "kubectl is required" >&2; exit 1; }

rendered="$(kubectl kustomize "$KUSTOMIZE_DIR")"
if grep -Eqi 'CHANGE_ME|REPLACE_WITH|PINNED_DIGEST_REQUIRED|EAW_DEMO_MODE: "true"' <<<"$rendered"; then
  echo "Kubernetes manifest contains an unresolved placeholder or demo mode" >&2
  exit 1
fi
if grep -E 'image: [^@[:space:]]+:[^@[:space:]]+' <<<"$rendered" >/dev/null; then
  echo "Every production image must use an immutable digest" >&2
  exit 1
fi
kubectl -n "$NAMESPACE" get secret eaw-runtime-secrets >/dev/null
kubectl apply --dry-run=server -k "$KUSTOMIZE_DIR" >/dev/null
echo "Kubernetes preflight passed"
