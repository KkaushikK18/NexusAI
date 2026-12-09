# Phase 2 · Model gateway

## Run the demo

Follow the [development setup](../README.md) for PostgreSQL, the API and the web app. For an existing Phase 1 installation, run `uv run --directory apps/api alembic upgrade head` and restart the API. Revision 002 adds the usage ledger and grants model generation to analysts, operators and administrators. Administrators also gain workspace usage reporting.

Open [Workspaces](http://127.0.0.1:3000/workspaces), sign in with your Phase 1 token and select Meridian Commerce. In **Model gateway**, classify “Compare March and April revenue”. The expected local result is `analysis`. Choose **Draft investigation brief** to see text arrive incrementally. The mock uses fixed rules and templates. Both tasks take only the objective you enter. Neither task retrieves sales records.

## PowerShell example

```powershell
$token = uv run --directory apps/api python -m nexus.local token meridian-admin
$headers = @{Authorization = "Bearer $token"}
$base = 'http://127.0.0.1:8001/api/v1/workspaces'
$space = (Invoke-RestMethod $base -Headers $headers | Where-Object name -eq 'Meridian Commerce' | Select-Object -First 1).id
$gateway = "$base/$space/llm"
Invoke-RestMethod "$gateway/generate" -Method Post -Headers $headers -ContentType application/json -Body '{"prompt":"classify","objective":"Compare March and April revenue"}'
(Invoke-WebRequest "$gateway/stream" -Method Post -Headers $headers -ContentType application/json -Body '{"prompt":"brief","objective":"Investigate delayed shipments"}').Content
Invoke-RestMethod "$gateway/usage" -Headers $headers
```

The JSON endpoint returns the final result, provider, model, prompt version, run ID and usage for the successful attempt. The streaming endpoint returns SSE delta frames for free text and a done frame on completion. Structured results appear after schema validation. Errors before streaming use HTTP status codes. An error after streaming starts uses an error frame. Clients should require a done frame before treating output as complete.

## Provider configuration

Add your Google AI Studio key to the repository root .env using `GEMINI_API_KEY=your-key`. The API reads it on each generation. A populated key selects Gemini automatically. An empty key keeps the local mock active. The default model is `gemini-3.1-flash-lite`. Override it with `NEXUS_LLM_MODEL`. Set `NEXUS_LLM_PROVIDER=mock` to force offline operation or `gemini` to require a key. Process environment settings take precedence over the file. The API sends requests to the [Google Gemini endpoint](https://ai.google.dev/gemini-api/docs/openai).

For estimated dollar amounts, set both `NEXUS_INPUT_USD_PER_MILLION` and `NEXUS_OUTPUT_USD_PER_MILLION` to the chosen model's prices. Without both rates, live costs remain unknown. These estimates use ordinary input and output rates. Provider discounts, caching and billing adjustments can change invoiced amounts.

## Budgets and failure handling

The default workspace budget is 100,000 units per UTC day. Set NEXUS_DAILY_TOKEN_LIMIT to adjust it. Each request accepts 32–1,024 output tokens. The workspace permits two concurrent attempts and twenty starts per rolling minute.

Each attempt first reserves the UTF-8 lengths of prompt, objective and schema, plus a framing allowance and the maximum output. PostgreSQL serializes reservations per workspace and commits before inference. Successful settlement replaces the estimate with provider-reported usage or the mock's byte-based simulation. An unknown outcome retains the reservation. A crashed attempt stops occupying a concurrency slot after two minutes. Its conservative charge remains for the UTC day. The token budget is an admission control based on an estimate, not a provider billing cap.

Each attempt has a 30-second deadline. Eligible transient failures and invalid structured output can trigger one delayed retry before any free-text delta has been exposed. Each retry must reserve its own budget. The API records provider, model, version, attempt status and token metadata. Prompt bodies, generated content and credentials are excluded from the ledger. Daily usage includes failed attempts, so its totals can exceed those of the final successful attempt.

## Verification

```powershell
uv run --directory apps/api alembic upgrade head
uv run --directory apps/api alembic current
uv run --directory apps/api ruff check .
uv run --directory apps/api ruff format --check .
uv run --directory apps/api mypy nexus tests
uv run --directory apps/api pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

Provider replay exercises the actual SDK's request serialization and SSE decoding using an in-memory transport. PostgreSQL integration tests cover schema rejection, retry accounting, workspace isolation, budget exhaustion and concurrent claims. The local web-origin smoke test exercises JSON, streaming and usage with the seeded workspace. The Gemini adapter was also verified with a live classification request.

See the [gateway implementation](../apps/api/nexus/llm), [workspace UI](../apps/web/app/workspaces/model-panel.tsx), [migration](../apps/api/migrations/versions/v002.py) and [learning notes](learning/phase-2.md).
