# Paperclip deployment notes

This note records the upstream Paperclip behavior checked while preparing Enterprise AI Workforce V1. Verify it again against the exact Paperclip release or image digest selected for deployment.

## Deployment and security

Paperclip's current Docker Compose example runs Paperclip with PostgreSQL 17. The Paperclip service receives a `DATABASE_URL`, and persistent state is stored in a Paperclip data volume as well as the PostgreSQL volume. The Enterprise AI Workforce deployment must therefore pass the internal database URL to Paperclip; merely defining a PostgreSQL container is not sufficient [1].

For a remote deployment, Paperclip documents authenticated/private mode with one canonical `PAPERCLIP_PUBLIC_URL`. A newly initialized authenticated/private instance allows the first administrator to claim the instance through the browser after signing in. Paperclip also recommends retaining its data directory and signing/master-key material with backups [1] [2]. Application private mode is not a replacement for firewall/VPN controls on the host's published ports.

The local quickstart requires Node.js 24.11 or newer and defaults to loopback-only trusted mode. That is suitable for local testing, not a public deployment [3].

## Multi-company API and agent bootstrap

Paperclip exposes a JSON API under `/api`. Script clients authenticate with a board API token. Companies are created through `POST /api/companies`; agents are created through the company-scoped `POST /api/companies/{companyId}/agents` route. Company-scoped routes enforce the caller's access to that company [4] [5] [6].

The current agent-create schema accepts `adapterType`, `reportsTo`, `adapterConfig`, `runtimeConfig`, `instructionsBundle`, and `metadata`. The API role enum currently includes `ceo` and `researcher`, but not the project-specific label `analyst`; the bootstrap script maps `analyst` to Paperclip's `researcher` role while keeping the domain-specific title and capabilities [7].

The `opencode_local` adapter requires an explicit `provider/model` value and an installed OpenCode CLI in the same execution environment. It is unsuitable if that runtime does not contain the CLI [9]. The project bootstrap now requires the model value; the deployment image has not yet been extended or tested with OpenCode, so generated agent records would not by themselves prove the agents can run.

Paperclip has native approval endpoints for board review, and the creation flow may require board approval depending on the company's settings. The project's policy YAML is only a policy specification until Paperclip's approval settings and UI are configured and verified on the running instance [8].

## References

[1]: https://github.com/paperclipai/paperclip/blob/master/doc/DOCKER.md "Paperclip Docker guide"
[2]: https://github.com/paperclipai/paperclip/blob/master/docs/deploy/deployment-modes.md "Paperclip deployment modes"
[3]: https://github.com/paperclipai/paperclip "Paperclip official repository and quickstart"
[4]: https://paperclip.ing/docs/api "Paperclip API overview and authentication"
[5]: https://github.com/paperclipai/paperclip/blob/master/docs/api/companies.md "Paperclip companies API"
[6]: https://github.com/paperclipai/paperclip/blob/master/docs/api/agents.md "Paperclip agents API"
[7]: https://github.com/paperclipai/paperclip/blob/master/packages/shared/src/validators/agent.ts "Paperclip agent request schema"
[8]: https://github.com/paperclipai/paperclip/blob/master/docs/api/approvals.md "Paperclip approvals API"
[9]: https://paperclip.ing/docs/adapters/opencode-local "Paperclip OpenCode local adapter"
