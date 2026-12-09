# Phase 6 · Workspace MCP tools

## Try it locally

Start the same API, web app and document worker as in Phase 3. Apply the new migration before restarting the API:

```powershell
uv sync --directory apps/api --locked --extra rerank
uv run --directory apps/api --extra rerank alembic upgrade head
uv run --directory apps/api --extra rerank uvicorn nexus.main:app --port 8001 --env-file ../../.env.runtime --no-access-log
```

Open [Workspaces](http://127.0.0.1:3000/workspaces), select Meridian Commerce and expand **MCP tools**. The catalog reflects the current workspace role. Administrators can refresh it to see the most recent audit outcomes. Run a Phase 5 investigation, or test the business tool directly:

```powershell
$t = uv run --directory apps/api --extra rerank python -m nexus.local token meridian-admin
$h = @{Authorization = "Bearer $t"}
$base = 'http://127.0.0.1:3000/api/v1/workspaces'
$spaces = Invoke-RestMethod $base -Headers $h
$url = "$base/$($spaces[0].id)/tools"
Invoke-RestMethod $url -Headers $h
$receipt = Invoke-RestMethod "$url/business/inventory_summary" -Headers $h -Method Post -ContentType application/json -Body '{}'
$receipt
$audit = Invoke-RestMethod "$url/audit" -Headers $h
$audit | Where-Object id -eq $receipt.call_id
```

| MCP server | Tool | Workspace capability |
|---|---|---|
| Database | monthly_sales | tools:execute_read |
| Knowledge | search_documents | knowledge:read |
| Business | inventory_summary | tools:execute_read |

## How discovery and policy work

The official Python MCP SDK initializes a client session and exchanges tools/list and tools/call with one of three logical servers over in-process memory streams. The application binds the verified identity and workspace to the local session. Tool arguments cannot supply identity or workspace overrides. The client filters discovery through the local allowlist, the server validates input and checks current capabilities again, and both validate successful result rows against typed contracts.

Contracts publish input and output schemas, required capability, read-only status, timeout, retry and approval settings. This phase exposes fixed views and existing document retrieval. The agent continues to enforce its run budgets, and direct tool calls are limited to 30 starts per actor and workspace per rolling minute. Database statements have a 2.5-second deadline and MCP requests have a 6-second timeout. External MCP hosting, arbitrary SQL, arbitrary server URLs and writes remain outside this phase. [Official Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk)

## Audit and scope

Revision 005 creates a workspace-scoped audit table. The service inserts a pending receipt before a tool executes. It then records a terminal status and row count. A crash can leave a pending receipt for later investigation. The runtime role can settle only a pending receipt owned by that actor. Admins can read recent workspace receipts through the audit endpoint. Receipts contain IDs, tool or server names, timestamps, status and row count. They omit arguments, results and credentials. Requests rejected at the workspace HTTP boundary or rate gate do not start a tool call.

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

The integration test creates a disposable workspace, discovers all three tool groups, calls their tools, checks viewer scoping, rejects unauthorized and malformed calls, and matches terminal receipts by call ID. It also checks wrong-server dispatch, unknown tools and revocation. The local web origin returned East and West inventory summaries from the seeded business view. Hosted CI was not run here.

[Implementation](../apps/api/nexus/mcp_tools) · [Learning notes](learning/phase-6.md)

A live Gemini investigation used the business inventory and knowledge MCP servers in sequence. It reported one West warehouse stockout and cited the seven-day replenishment delay from the warehouse report. Both calls returned audit receipt IDs.

All 20 backend tests passed. Python lint, format and type checks and the Next.js checks and production build passed. The live audit endpoint matched both investigation receipt IDs to successful calls.
