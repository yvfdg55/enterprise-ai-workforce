# Keycloak for EAW Staging

This configuration adds Keycloak as the OIDC identity provider for the EAW Console and API. It is a **Staging setup**, not a production approval. The application must remain on synthetic/test data until the remaining Paperclip, persistent audit, authorization, backup, and security gates in `docs/production-readiness.md` have been satisfied.

## What the realm enforces

The `eaw` realm defines a public `eaw-console` client using Authorization Code flow with PKCE/S256. Implicit flow and direct password grants are disabled. The browser client receives an access token with the `eaw-api` audience, a `roles` claim, and a `company_ids` claim. The API verifies issuer, audience, expiry, signature, and tenant scope; a user must be assigned both an EAW realm role and a `company_ids` user attribute in Keycloak. No test user or password is pre-seeded.

The Console keeps the OIDC state and tokens in `sessionStorage` and sends the access token only to same-origin API requests. In `VITE_EAW_MODE=live`, missing OIDC configuration blocks the Console rather than falling back to Demo. Demo remains an explicit synthetic-only mode.

## Prepare a staging host

Use a host with Docker Engine and the Compose plugin. Configure DNS for the Console (`DOMAIN`), Paperclip (`PAPERCLIP_DOMAIN`), and Keycloak (`KEYCLOAK_DOMAIN`) to that host. Permit inbound HTTPS through Caddy. Keep PostgreSQL, Keycloak's health port, the API, and the Console's container ports private; Compose exposes Keycloak only on the internal proxy/backend networks. Set `KEYCLOAK_ADMIN_ALLOWED_CIDR` to a trusted administrator IP or VPN CIDR; Caddy blocks `/admin` for all other sources. Do not use a catch-all CIDR.

Create a private staging env file and set restrictive permissions:

```bash
cp deployment/.env.example deployment/.env.staging
chmod 600 deployment/.env.staging
```

Replace all placeholders. Use independently generated long random values for `KEYCLOAK_DB_PASSWORD` and `KEYCLOAK_ADMIN_PASSWORD`. Set `EAW_CONSOLE_ORIGIN` to exactly `https://${DOMAIN}`. Set `EAW_OIDC_ISSUER_URL` and `VITE_OIDC_AUTHORITY` to exactly `https://${KEYCLOAK_DOMAIN}/realms/eaw`. The API's JWKS URL is internal to Compose: `http://keycloak:8080/realms/eaw/protocol/openid-connect/certs`. Set `VITE_OIDC_REDIRECT_URI` to `${EAW_CONSOLE_ORIGIN}/auth/callback` and `VITE_OIDC_POST_LOGOUT_REDIRECT_URI` to `${EAW_CONSOLE_ORIGIN}/auth/logout-callback`. Keep `EAW_DEMO_MODE=false`, `EAW_REQUIRE_AUTH=true`, and `VITE_EAW_MODE=live`.

The Keycloak image is pinned to the official 26.8.2 manifest digest. Pin every other deployment image to a tested immutable digest before running the validator; the example deliberately contains placeholders for those images.

## Render and validate

The validator renders the exact Console origin into a Git-ignored realm file, checks issuer/redirect consistency, rejects Demo mode, and requires immutable image digests before it starts Compose services:

```bash
./deployment/scripts/staging-validate.sh --env-file deployment/.env.staging --keep
```

It starts Keycloak with PostgreSQL, waits for Keycloak readiness, then builds and checks EAW services and the Console. `--keep` leaves the Staging containers running. Without `--keep`, the script tears them down after validation. To only render the realm file:

```bash
python3 deployment/keycloak/render_realm.py \
  --console-origin 'https://eaw-staging.your-domain.com' \
  --output deployment/keycloak/eaw-realm.staging.json
```

Keycloak's realm import runs only when the realm does not already exist. Treat later realm changes as controlled migrations; do not assume restarting Keycloak overwrites users or realm state.

After startup, create a dedicated test user in the `eaw` realm. Assign only the roles needed for the test, then add the authorized company identifier to the user's `company_ids` attribute. Verify that an unauthenticated tenant API request returns 401, an authenticated request with an unauthorized company returns 403, and the authorized scope returns only its own data. Do not test against production accounts or data.

## Limits

A successful Keycloak login proves identity flow only. It does **not** mean all EAW features are live: most business endpoints deliberately remain unavailable until the trusted Paperclip adapter and durable audit path are implemented and contract-tested. Do not switch real business data on based only on the staging smoke test.
