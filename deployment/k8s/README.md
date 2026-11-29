# Kubernetes deployment

This directory contains a restricted-by-default Kustomize baseline. It is not a substitute for a tested staging rollout.

## Required before deployment

1. Copy `overlays/production/kustomization.yaml` to a controlled deployment workspace and replace every `REPLACE_WITH_*` value with an image digest tested in staging. The repository intentionally contains no production image digests.
2. Create `eaw-runtime-secrets` through the cluster secret manager or an external-secrets controller. Never commit the resulting Secret:

```sh
kubectl -n eaw create secret generic eaw-runtime-secrets \
  --from-literal=APP_DB_PASSWORD='...' \
  --from-literal=PAPERCLIP_TOKEN='...' \
  --from-literal=BETTER_AUTH_SECRET='...' \
  --from-literal=PAPERCLIP_TOOL_ACTION_SIGNING_SECRET='...' \
  --from-literal=PAPERCLIP_DATABASE_URL='postgresql://eaw_user:...@eaw-postgres:5432/eaw' \
  --from-literal=EAW_DATABASE_URL='postgresql://eaw_user:...@eaw-postgres:5432/eaw' \
  --from-literal=EAW_REDIS_URL='redis://eaw-redis:6379/0' \
  --dry-run=client -o yaml | kubectl apply -f -
```

3. Replace the OIDC issuer and JWKS placeholders in the production ConfigMap with the approved identity provider endpoints.
4. Run `deployment/scripts/k8s-preflight.sh overlays/production` from a workstation with cluster access. It rejects placeholders, demo mode, mutable images, missing secrets, and a failed server-side dry run.
5. Apply only after staging integration tests and backup/restore tests pass:

```sh
kubectl apply -k overlays/production
kubectl -n eaw rollout status deployment/eaw-api
kubectl -n eaw rollout status deployment/eaw-langgraph
kubectl -n eaw rollout status deployment/eaw-paperclip
```

The baseline includes default-deny ingress/egress, restricted Pod Security labels, non-root containers, read-only application filesystems where supported, probes, PVCs, and disruption budgets. Network policies assume an `ingress-nginx` namespace; adapt that selector to the approved ingress controller before rollout.

## Compose staging smoke test

For a Docker-based staging host, run the integration smoke test with a staging `.env` file. It refuses `EAW_DEMO_MODE=true`, validates Compose interpolation, waits for PostgreSQL, Redis, and Qdrant readiness, then builds and checks LangGraph and the API gateway. Services are removed automatically unless `KEEP_STAGING=true`:

```sh
ENV_FILE=/path/to/staging.env deployment/scripts/staging-smoke.sh
```

This test requires Docker/Compose and real staging images or build access; it is intentionally not reported as executed from environments without Docker.

For the complete environment validation entry point, use:

```sh
deployment/scripts/staging-validate.sh --env-file /path/to/staging.env
```

It validates required production variables, immutable image digests, authentication and non-Demo mode, Compose rendering, core service readiness, Paperclip, Console, and container status. Add `--with-recovery` only when the target is an isolated Staging environment and you explicitly want the destructive backup/restore drill. Add `--keep` for post-test inspection.

## Backup and restore drill

The recovery drill creates a database sentinel, runs the encrypted/controlled backup path configured for the environment, mutates the sentinel, performs the destructive restore, and verifies that the original value returns. It requires an explicit confirmation variable and must only be run against an isolated Staging environment:

```sh
STAGING_RECOVERY_DRILL=true \
ENV_FILE=/path/to/staging.env \
deployment/scripts/staging-recovery-drill.sh
```

The script prints the backup path and measured restore duration (`rto_seconds`). The repository does not claim an RPO/RTO result until this drill is run against the real Staging services and the result is recorded by the release operator.
