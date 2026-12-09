# Phase 5 · Read-only investigations

## Try it

Open [Workspaces](http://127.0.0.1:3000/workspaces), sign in, and select **Meridian Commerce**. Under **Investigate**, enter:

> Read March and April sales and search the West warehouse report. Compare gross sales and summarize replenishment timing.

The panel shows tool outcomes as they arrive. Expand the cited observations to see monthly sales or document passages. **Cancel investigation** closes the browser stream. The server cancels an active model request when it detects the disconnect and stops scheduling turns. An already-running database read can finish under its statement timeout.

This demo requires the Phase 1 sales seed and the indexed Phase 3 warehouse report. Use the [Phase 3 walkthrough](PHASE_3.md) to load the document if it is absent. The existing Gemini key enables hosted synthesis. The offline mock follows a reproducible tool sequence and returns observations.

## Runtime

Use the API, web and worker commands in the [README](../README.md) and [Phase 3 walkthrough](PHASE_3.md). This phase uses the existing schema. The endpoint is POST /api/v1/workspaces/{space}/agents/investigate and returns server-sent events.

```powershell
$t = uv run --directory apps/api python -m nexus.local token meridian-admin
$h = @{Authorization = "Bearer $t"}
$base = 'http://127.0.0.1:8001/api/v1/workspaces'
$spaces = Invoke-RestMethod $base -Headers $h
$w = $spaces[0].id
(Invoke-WebRequest "$base/$w/agents/investigate" -Headers $h -Method Post -ContentType application/json -Body '{"objective":"Compare March and April sales and check the West warehouse report."}').Content
```

## Contract and budgets

Each turn proposes one call or a final answer. The registry exposes the fixed monthly business view and workspace document retrieval. Tool arguments are validated separately from the model decision. The executor binds workspace identity on each call and rechecks its capability. It returns a status for denied calls, bad arguments, repeated requests, missing evidence or execution failures. The model sees bounded observations as data. A cited final answer can refer only to successful observations.

The default run permits four decisions and at most three tool requests, with 45 seconds of wall time, 16,000 estimated token units and $0.01 in estimated cost. Request fields max_turns, token_budget and usd_budget can set run limits within the API bounds. Each turn reserves budget before inference. The agent gateway uses one provider attempt per decision. Workspace-wide rate and token controls still apply. Failed and cancelled requests can consume provider resources. Cost admission uses conservative estimates and configured rates. It is not a billing guarantee. The default Gemini model has a pricing reference, while custom model deployments must supply both prices. [Google Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)

Tool progress is streamed for the current run. Generation attempts remain in the usage ledger. Persistent tool-call audit records, MCP and workflow recovery are later phases. The agent reads a fixed monthly sales view. General Text-to-SQL remains in Phase 8.

## Checks

```powershell
uv run --directory apps/api --extra rerank ruff check . ../../demo_company/generator
uv run --directory apps/api --extra rerank ruff format --check . ../../demo_company/generator
uv run --directory apps/api --extra rerank mypy nexus tests
uv run --directory apps/api --extra rerank pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

The baseline agent test seeds a fresh workspace and evaluates the two-tool path, membership and argument rejection, a hallucinated tool call, rejection of an unsupported citation, budget termination and generator cancellation. [Implementation and tests](../apps/api/nexus/agents) · [Learning notes](learning/phase-5.md)

The live Gemini smoke test through the Next.js origin invoked monthly sales and document search in sequence. It cited gross sales of 48,453.10 USD for March and 41,164.86 USD for April, alongside the warehouse report documenting a seven-day replenishment delay. Hosted CI was not run in this session.

All 19 backend tests, Python linting, formatting and type checks, and the frontend checks and production build passed locally.
