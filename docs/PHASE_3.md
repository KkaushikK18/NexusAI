# Phase 3 · Workspace knowledge

## Try the seeded demo

Open [Workspaces](http://127.0.0.1:3000/workspaces). Generate a fresh local token from the repository root:

```powershell
uv run --directory apps/api python -m nexus.local token meridian-admin | Set-Clipboard
```

Paste it into the workspace page and select **Meridian Commerce**. Open **Documents** to inspect the preloaded West warehouse report. In **Ask**, enter “How late was replenishment at West warehouse?” Gemini should answer seven days. Expand the numbered citation to read the excerpt. Ask “What is photosynthesis?” to see the insufficient-evidence response.

## Run after a restart or on a fresh checkout

Use the [README](../README.md) for dependency installation, local identities, and the API and web commands. Build the Phase 3 PostgreSQL image and migrate:

```powershell
docker compose --profile core up -d --build --wait
uv run --directory apps/api alembic upgrade head
```

Start the following in a separate PowerShell terminal alongside the API and web processes:

```powershell
uv run --directory apps/api python -m nexus.knowledge.worker
```

A queued upload needs the worker to become ready. To add the reference document to a new workspace, seed that workspace using the [Phase 1 guide](PHASE_1.md) and upload the generated warehouse.md through Documents. The worker processes UTF-8 Markdown, TXT, CSV and searchable PDFs. Each file is capped at 2 MiB. PDFs may have up to 40 pages. Document operators can remove files and their indexed passages.

## Design and evaluation

The database retains originals with a workspace-scoped content hash. The worker claims one job per transaction with row locks and skips jobs held by other workers. Indexing and publication commit together. If a process stops mid-job, PostgreSQL returns its uncommitted work to the queue. Row-level policies and application checks enforce access to documents and passages. The local worker uses the DB owner credential from .env. The API uses its separate restricted login.

The baseline hashes words into 384-dimensional normalized vectors and ranks them with exact pgvector cosine distance. This captures lexical overlap and has no embedding-provider dependency. It may miss paraphrases, and the current baseline threshold has only been checked on small fixtures. The chunker uses overlapping word windows and retains PDF page labels. The question plus up to four bounded excerpts goes to the existing workspace-budgeted model gateway. The server checks that cited IDs belong to those excerpts. This check establishes provenance. The model still judges whether the passages support its wording.

Only the question and selected excerpts are forwarded to Gemini. The mock displays a retrieved excerpt. Scanned PDFs, OCR, additional formats, learned embeddings, hybrid search, version history and fine-grained document ACLs remain outside this baseline. Workspace membership is the current document ACL. Exact search favors reproducibility at small scale. A future deployment should provision a dedicated worker role and isolate PDF parsing.

## Verification

The PostgreSQL integration suite measures top-1 retrieval on three labeled positive questions and checks an unrelated negative question. It also exercises deduplication, failed ingestion, deletion, and workspace authorization. The live web-origin smoke test queued and indexed the Meridian warehouse report, then returned the expected answer with its citation using Gemini.

```powershell
uv run --directory apps/api alembic current
uv run --directory apps/api ruff check . ../../demo_company/generator
uv run --directory apps/api ruff format --check . ../../demo_company/generator
uv run --directory apps/api mypy nexus tests
uv run --directory apps/api pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

Hosted CI has been updated to build the same PostgreSQL image. It was not run in this session. See [learning notes](learning/phase-3.md) and [architecture decision](adr/0005-document-ingestion.md).
