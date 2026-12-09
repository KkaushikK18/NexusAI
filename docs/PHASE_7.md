# Phase 7 · Saved investigations

Open [Workspaces](http://127.0.0.1:3000/workspaces), select **Meridian Commerce** and find **Saved investigations**. Create a plan for “Compare gross sales and check the West warehouse report.” Select **Run next steps** once to collect sales and document evidence concurrently. Refresh the page or restart the API, select the saved investigation, then run the next steps to build the report. The seeded workspace needs its Phase 1 sales data and the indexed West warehouse report from Phase 3.

The live smoke test saved the evidence at checkpoint 1. After an API restart, it resumed at checkpoint 2 and kept the original sales audit receipt. The verified comparison reports March gross sales of $48,453.10 and April gross sales of $41,164.86, a decrease of **$7,288.24**. It preserves the warehouse report as a separate source of evidence.

## Run locally

```powershell
uv sync --directory apps/api --locked --extra rerank
uv run --directory apps/api --extra rerank alembic upgrade head
uv run --directory apps/api --extra rerank uvicorn nexus.main:app --port 8001 --env-file ../../.env.runtime --no-access-log
```

Start the web app and document worker as described in the [README](../README.md) and [Phase 3 guide](PHASE_3.md). The saved-investigation API is under /api/v1/workspaces/{workspace}/workflows. Create takes a client-generated run_id. Advance takes the persisted revision. Checkpoints lists the saved revision history. Cancel makes the current checkpoint terminal and fences off in-flight results.

## Execution and recovery

The rule-based router selects document evidence, a single evidence tool, or parallel evidence tools. A typed planner builds a bounded DAG from the approved Phase 6 capabilities. The validator rejects invalid IDs, duplicate steps, cycles, missing dependencies, unsupported workers and report plans that omit a required predecessor.

Each advance invokes one LangGraph batch. The supervisor uses Send to dispatch ready steps. Independent steps run concurrently and publish observations keyed by step ID. The report runs after its dependencies and computes changes from integer cents. If a document search has a recoverable failure or produces no evidence, the graph adds one focused corrective search, updates the report dependency and persists the revised plan. Missing evidence yields a partial report or a failed outcome if there is no usable evidence.

PostgreSQL stores the application-level graph snapshots between batches. Each commit updates the run and appends the same revision to its checkpoint history within a transaction. The owner's workspace authorization is checked at each advance, and every worker uses the scoped MCP gateway. A lease prevents competing advances. A stale lease can expire, and the lease token fences results from an older request. A revision check makes retries for an already saved batch return the current state.

This phase intentionally uses explicit, request-driven advancement. A lost worker can repeat uncommitted read-only calls after lease expiry. Committed steps are skipped. The saved workflow does not start background jobs or perform external writes. The planner and report use deterministic rules without an LLM. Phase 5's Gemini-powered Investigate panel remains available for free-form synthesis. [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

## Verification

```powershell
uv run --directory apps/api --extra rerank alembic current
uv run --directory apps/api --extra rerank ruff check . ../../demo_company/generator
uv run --directory apps/api --extra rerank ruff format --check . ../../demo_company/generator
uv run --directory apps/api --extra rerank mypy nexus tests
uv run --directory apps/api --extra rerank pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

The workflow tests cover native parallel dispatch, DAG validation, corrective replanning, report dependencies, lease collision and recovery, stale-worker fencing, revision retries, owner isolation, checkpoint history, cancellation and verified comparison arithmetic. Hosted CI was not run in this session.

[Workflow implementation](../apps/api/nexus/orchestration) · [Learning notes](learning/phase-7.md)

All 22 backend tests passed, along with Ruff, mypy, frontend lint and type checks, and the Next.js production build.
