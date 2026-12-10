# NexusAI

NexusAI is an enterprise investigation and execution platform under development. Phase 1 provides authenticated workspaces and a reproducible commerce dataset. The local status page reads the live API, PostgreSQL and Redis state.

## Run locally on Windows

Use Docker Desktop with Linux containers, uv, Python 3.14 and Node 22. From the repository root, run once:

```powershell
Copy-Item .env.example .env
uv sync --directory apps/api --locked
npm.cmd --prefix apps/web ci
```

The example database credential is for this loopback-only development profile. If you customize it before first launch, update both PostgreSQL variables in .env. Start Docker Desktop, then run:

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

The landing page at `/` describes the product and reads the API readiness probe. The console at `/console` is where work happens: paste an access token issued by `python -m nexus.local token <subject>`, and the shell keeps it for the browser tab only. Console sections are Overview, Workspace (investigations and document questions), Tasks (saved plans), Knowledge, Sales data, Reports, Memory, Tools, Settings, Controlled actions and Evaluation. Available controls depend on the active workspace role. Press `Cmd/Ctrl+K` or `/` for the command palette. Theme preference is stored in a cookie and rendered by the server, so there is no flash on load.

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
