# Phase 1 · Workspaces and Meridian Commerce

## Try the running demo

Open [Workspaces](http://127.0.0.1:3000/workspaces). From the repository root, copy a 30-minute local token to the Windows clipboard:

```powershell
uv run --directory apps/api python -m nexus.local token meridian-admin | Set-Clipboard
```

Paste the token, open workspaces and select Meridian Commerce. The browser keeps it in component memory. Refreshing or signing out clears it. The small, seed-42 fixture contains 1,344 March orders and 1,008 April orders. Gross receipts are $48,453.10 and $41,164.86 respectively. These months each contain 28 simulated trading days. The workspace role determines whether sales appear.

## Set up a fresh installation

Follow the [README](../README.md) to start PostgreSQL, migrate to head, bootstrap local access, and launch the API and web app. Alembic uses the migration owner in .env. The API loads .env.runtime with a restricted database login. Keep this ignored file private. The bootstrap command can be repeated with the existing file. A separate deployment needs its own credentials.

In another PowerShell terminal, create a workspace and seed it:

```powershell
$base = 'http://127.0.0.1:8001/api/v1'
$token = uv run --directory apps/api python -m nexus.local token meridian-admin
$headers = @{Authorization = "Bearer $token"}
$workspace = Invoke-RestMethod "$base/workspaces" -Method Post -Headers $headers -ContentType application/json -Body '{"name":"Meridian Commerce"}'
uv run --project apps/api python demo_company/generator/seed.py $workspace.id --size small --seed 42
Invoke-RestMethod "$base/workspaces/$($workspace.id)/sales" -Headers $headers
```

If the workspace already exists, get its ID with GET /api/v1/workspaces. Repeating the seed with that ID and the same inputs verifies the totals and regenerates evidence files. A different seed or size requires a fresh workspace. Supported sizes are tiny, small, medium and large. The latter two are intended for evaluation and performance experiments. Output goes to demo_company/generated/&lt;workspace-id&gt; by default. The nine scenario manifests, Markdown reports, CSV, PDF and Excel evidence are local evaluation fixtures. [The small reference manifest](../demo_company/ground_truth/small-42.json) records the expected results and row fingerprint.

## Demonstrate membership and revocation

Using the administrator headers and workspace from above, register a second local identity and grant analyst access:

```powershell
$analystToken = uv run --directory apps/api python -m nexus.local token demo-analyst
$analystHeaders = @{Authorization = "Bearer $analystToken"}
$user = Invoke-RestMethod "$base/me" -Headers $analystHeaders
$member = "$base/workspaces/$($workspace.id)/members/$($user.user_id)"
Invoke-RestMethod $member -Method Put -Headers $headers -ContentType application/json -Body '{"role":"analyst"}'
Invoke-RestMethod "$base/workspaces/$($workspace.id)/sales" -Headers $analystHeaders
Invoke-RestMethod $member -Method Delete -Headers $headers
Invoke-RestMethod "$base/workspaces" -Headers $analystHeaders
```

The final list excludes the revoked workspace. Viewers can list their workspaces. Analysts and operators can also read sales. Administrators can rename a workspace and manage membership. Only the implemented Phase 1 capabilities have grants. The original creator retains administrator access. Role changes use internal account IDs obtained from the authenticated account endpoint.

## Identity provider configuration

For an external issuer, use a restricted NEXUS_RUNTIME_URL, the same restricted DATABASE_URL for readiness, REDIS_URL, NEXUS_AUTH_MODE=oidc, OIDC_ISSUER, OIDC_AUDIENCE and OIDC_JWKS_URL. Supply an RS256 access token minted for that API audience. This phase implements bearer validation. The browser accepts an existing token. Hosted identity-provider enrollment and an interactive OAuth redirect flow remain deployment integrations. Local token generation assumes a trusted developer with filesystem access.

## Verification record

From the repository root:

```powershell
uv run --directory apps/api alembic upgrade head
uv run --directory apps/api python -m nexus.local bootstrap
uv run --directory apps/api ruff check . ../../demo_company/generator
uv run --directory apps/api ruff format --check . ../../demo_company/generator
uv run --directory apps/api mypy nexus tests
uv run --directory apps/api pytest -q
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

The API suite passed 9 tests. It created a disposable PostgreSQL database, migrated from empty, seeded two independent workspaces with identical tiny fixtures, retried an import, rejected a conflicting seed, exercised membership grants and revocation, and checked direct database visibility under the runtime role. The OIDC test used a generated RSA key and substituted the key lookup. The test client emitted a Starlette dependency deprecation warning.

Ruff, mypy, Biome, TypeScript and the Next.js production build passed locally. The running web origin returned 200 for the workspace page, 401 for anonymous workspace access, and the expected monthly sales for the demo admin. Medium and large loads, hosted OIDC, and hosted CI were not exercised in this run. The GitHub Actions API job now provisions PostgreSQL for the same integration suite.

## Implementation map

- [Identity and business schema migration](../apps/api/migrations/versions) · records, roles, composite foreign keys, policies and read-only reporting view
- [Token validation](../apps/api/nexus/auth.py), [HTTP routes](../apps/api/nexus/workspaces.py) and [workspace services](../apps/api/nexus/workspace_service.py)
- [Generator and evidence calculations](../demo_company/generator) and [workspace interface](../apps/web/app/workspaces/page.tsx)
- [Architecture decision](adr/0003-workspace-boundaries.md), [learning notes](learning/phase-1.md) and [roadmap](ROADMAP.md)

