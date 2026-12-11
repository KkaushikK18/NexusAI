# NexusAI

NexusAI is an enterprise investigation and execution platform under development. Phase 1 provides authenticated workspaces and a reproducible commerce dataset. The local status page reads the live API, PostgreSQL and Redis state.

## Run locally on Windows

Use Docker Desktop with Linux containers, uv, Python 3.14 and Node 22. From the repository root, run once:

```powershell
uv sync --directory apps/api --locked
uv run --directory apps/api python -m nexus.local init-env
npm.cmd --prefix apps/web ci
```

The setup generates a unique database credential in your ignored local `.env`. Existing configuration stays intact. Start Docker Desktop, then run:

```powershell
docker compose --profile core up -d --build --wait
uv run --directory apps/api alembic upgrade head
uv run --directory apps/api python -m nexus.local bootstrap
uv run --directory apps/api uvicorn nexus.main:app --port 8001 --env-file ../../.env.runtime --no-access-log
```

In a second terminal at the repository root:

```powershell
npm.cmd --prefix apps/web run dev
```

Open [System status](http://127.0.0.1:3000) or [API documentation](http://127.0.0.1:8001/docs). Set NEXUS_API_URL in apps/web/.env.local if the API address changes. Stop the host processes with Ctrl+C in their terminals. Run `docker compose --profile core down` to stop the dependencies and retain database data.

## Web interface

The landing page at `/` previews an example investigation and shows live service readiness. Sign in at `/login` with your workspace email and password. The browser session works across tabs and expires after eight hours. The console includes Overview, Workspace, Tasks, Knowledge, Sales data, Reports, Memory, Tools, Settings, Controlled actions and Evaluation. Available controls depend on the active workspace role. Press `Cmd/Ctrl+K` or `/` for the command palette. The interface uses a fixed black, white and silver theme across public pages and the console.

In password mode, workspace administrators can create a signup link under Settings → Invite a member. They select the email address and role, then share the link. It expires after 24 hours and can be redeemed once with that email. Apply the latest migration before issuing invitations. New members can also paste their invitation code at `/signup`.

Local redesign verification passed all 39 API tests, Ruff, mypy, Biome, TypeScript and the production build. Chromium checks covered the public pages and all 11 console sections at 1440 px and 390 px, theme persistence and system preference, mobile navigation, and sign-in and sign-out for all four roles. The API suite verified invitation redemption and role enforcement. Hosted OIDC and live Gemini requests were outside this local smoke check.

## Demonstrate a dependency outage

```powershell
curl.exe -i http://127.0.0.1:8001/ready
docker compose --profile core stop redis
curl.exe -i http://127.0.0.1:8001/ready
curl.exe -i http://127.0.0.1:8001/health
docker compose --profile core up -d --build --wait redis
curl.exe -i http://127.0.0.1:8001/ready
```

Refresh the status page between steps. Readiness returns 503 during the outage and reports the failed service. Liveness stays at 200. Each response includes a request ID that matches the API's JSON request log.

## Development checks

```powershell
uv run --directory apps/api ruff check .
uv run --directory apps/api ruff format --check .
uv run --directory apps/api mypy nexus tests
uv run --directory apps/api pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

The GitHub Actions workflow runs these checks on Linux. The dependency locks are apps/api/uv.lock and apps/web/package-lock.json.

## Project guide

- [Product specification](docs/PROJECT_SPEC.md) and [18-phase roadmap](docs/ROADMAP.md)
- [Current architecture](docs/ARCHITECTURE.md) and [decisions](docs/adr)
- [Health checks and concurrency](docs/learning/phase-0.md)
- [API implementation](apps/api/nexus), [API tests](apps/api/tests), [web application](apps/web/app) and [CI](.github/workflows/ci.yml)

See the [Phase 1 walkthrough](docs/PHASE_1.md) for local sign-in, workspace creation, role changes, data generation, and verification.


[Phase 2 model gateway](docs/PHASE_2.md) covers the workspace demo, versioned prompts, hosted-provider configuration, budgets, streaming and verification.

[Phase 3 workspace knowledge](docs/PHASE_3.md) covers the ingestion worker, test document, cited answers and retrieval baseline.

[Phase 4 advanced retrieval](docs/PHASE_4.md) covers the search controls, optional local reranker and benchmark.

[Phase 5 investigations](docs/PHASE_5.md) covers workspace tools, run limits, cancellation and the demo.

[Phase 6 MCP tools](docs/PHASE_6.md) covers discovery, authorization and the tool audit.

[Phase 7 saved investigations](docs/PHASE_7.md) covers plan dependencies, checkpoint recovery and the workflow demo.

[Phase 8 structured analytics, supported questions and verification](docs/PHASE_8.md)

[Phase 9 workspace research, evidence verification and report exports](docs/PHASE_9.md)

[Phase 10 memory, context budgeting and evaluation](docs/PHASE_10.md)

[Phase 11 approvals, execution receipts and recovery](docs/PHASE_11.md)

[Phase 12 multimodal retrieval, OCR and page previews](docs/PHASE_12.md)

[Phase 13 threat model, security tests and deployment review](docs/PHASE_13.md)

[Phase 14 evaluation datasets, replay commands and dashboard](docs/PHASE_14.md)

### Redesign verification

The merged console was verified locally with all 36 backend tests, Ruff lint and formatting, strict mypy, Biome, TypeScript and a production Next.js build. Chromium checks covered bearer sign-in, sales queries, command palette, document OCR preview and cited pages, memory recall, evaluation, theme persistence and mobile navigation. Hosted Gemini operations were not called in the browser smoke check.

### Browser sign-in

Local browser sign-in requires email and password, including for the Meridian administrator. Apply the migrations and bootstrap as above, then provision the four accounts against an existing seeded Meridian workspace.

```powershell
uv run --directory apps/api python -m nexus.local setup-passwords
```

The command creates `admin@meridian.example`, `operator@meridian.example`, `analyst@meridian.example` and `viewer@meridian.example` with separate random passwords and the corresponding workspace memberships. It preserves existing account passwords and workspace roles. The command prints the private local file path for the new passwords. Move those passwords to a password manager and remove the initial credentials file when you no longer need it. Provisioning requires database-owner access. There is no public registration or role selector.

Reset an existing password by running `uv run --directory apps/api python -m nexus.local set-password admin@meridian.example`. The prompt hides what you type. A password reset revokes prior browser sessions for that account. To provision a new email account, add `--workspace <workspace-uuid> --role <viewer|analyst|operator|administrator>`. Membership and role changes remain under existing workspace authorization.

For hosted password sign-in, set `NEXUS_AUTH_MODE=password`, configure `NEXUS_PUBLIC_ORIGIN` to the HTTPS console origin and run the provisioning command through an authorized database maintenance environment. Browser credentials use salted scrypt hashes, bounded verification concurrency, and Redis attempt limits and sessions. Sessions live for eight hours, work across tabs and revoke on sign-out. [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

For organization sign-in instead, use `NEXUS_AUTH_MODE=oidc` and configure the HTTPS public origin. Register a confidential OIDC web client with PKCE, RS256 ID tokens, and client_secret_basic. Set `OIDC_ISSUER`, `OIDC_JWKS_URL`, `OIDC_AUTHORIZATION_URL`, `OIDC_TOKEN_URL`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, and the separate API `OIDC_AUDIENCE`. Register the exact redirect URI `https://<console-host>/api/v1/session/callback`.

Local verification passed with 38 backend tests, Ruff, mypy, Biome, TypeScript and the production Next.js build. Chromium verified sign-in, role-specific visibility, session sharing and sign-out for all four Meridian accounts. Hosted password sign-in was not exercised.

Credential setup verification passed locally. Fresh setup generated matching database settings and preserved an existing .env on repeat. All 38 backend tests, static checks, and the production web build passed.
