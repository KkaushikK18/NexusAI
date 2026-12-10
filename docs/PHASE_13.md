# Phase 13 security consolidation

## Trust boundaries

The browser and every submitted argument are untrusted. Workspace documents, OCR text, tool outputs and saved notes are data. A model can recommend a tool call, but the API decides whether the caller and workspace may use it. The API, ingestion worker and analytics reader use different database identities. PostgreSQL is the durable boundary for tenants, queues, approvals and receipts. The provider receives only context selected for the request. Vision transmits one selected page after explicit opt-in.

| Threat | Control and release evidence |
| --- | --- |
| Direct or indirect prompt instructions, goal changes and fabricated citations | Model output goes through tool allowlists, typed schemas, per-call capability checks, and citation reconciliation. Mock-agent tests verify that a denied model tool request produces no observation and that a fabricated citation cannot finish a report. This verifies enforcement independently of model refusal behavior. |
| Tenant leakage and shared caches | API authorization and row-level security scope data to the workspace. Identical search questions in two workspaces returned different authorized results. API responses carry private, no-store and the Next.js proxy applies the same cache policy. In-process caches hold infrastructure and model objects rather than result rows. |
| Tool permissions and approval bypass | Agent and tool capabilities now recheck inside the same executor transaction. Writes continue to use exact approval bindings, a unique destination operation and a single durable receipt. The recovery test checks concurrent retry and expiry behavior. |
| SQL abuse | The reader constructs SQL from its catalog inside the execution boundary and validates an approved AST before connection. The database role can read only approved views. Transactions are read-only, workspace-scoped, time-bounded and row-bounded. |
| Memory poisoning and stale permissions | Notes remain untrusted background, never citation evidence. Semantic entries require a supported research claim. Database read policy now requires current source permissions for research-derived memory in every read path. Owner and workspace policies, expiry and invalidation still apply. |
| File ingestion and credential exposure | Uploads have size and queue limits. A separate worker login can read queued documents, update index data for those documents, and finish jobs through a narrow procedure. It has no identity, commerce or execution schema access. The API hides validation inputs, SQL bind parameters and unhandled exception details. |
| Excessive work and spend | The API caps ordinary non-upload bodies at 64 KiB and upload envelopes at 2 MiB plus 64 KiB for multipart overhead. It counts streamed bytes, rejects compressed bodies, limits body acquisition to ten seconds and caps concurrent ordinary and streaming requests separately. Each workspace can hold 20 queued documents. Database connection, lock and statement waits are bounded. Model outputs have a byte cap alongside existing token, cost, rate, tool and turn budgets. |
| Arbitrary execution and server-side requests | User-facing tools expose no arbitrary code or retrieval URL. Gemini uses a fixed endpoint, and OIDC discovery uses administrator-configured HTTPS URLs. The deployment must enforce destination allowlists at the network boundary. |

## Deployment review

The checked-in Compose profile binds PostgreSQL and Redis to loopback. The local run commands bind FastAPI and Next.js to loopback. Upgrade the database to migration 017 and rerun the local credential bootstrap before restarting the API and ingestion worker.

The production profile requires explicit OIDC configuration, HTTPS issuer and JWKS settings, runtime and analytics connections, and Redis. It disables local identity handling and the API schema endpoints. Use TLS at ingress and validate OIDC with the deployment's identity provider. Set the API's trusted proxy configuration and restrict backend access to the web tier. Supply separate database credentials for API, analytics and ingestion processes. Keep the database owner credential in migration and disaster-recovery workflows.

Public rollout remains gated on deployment-specific verification of TLS, proxy cache and rate controls, upstream identity, backup recovery, and egress. Untrusted PDF and OCR parsing must run in an isolated worker with OS-enforced CPU, memory and execution deadlines before accepting public uploads. The local worker has input bounds and a scoped database role. It runs under the host account and has no per-file OS sandbox. Per-process API limits are local controls and do not replace distributed rate limits or durable storage quotas.

## Release evidence

The focused release tests check request caps and response redaction, OIDC profile enforcement, workspace and cache isolation, the ingestion credential, tool capabilities, and repeat-safe queue admission. Existing security coverage runs with the full suite in CI, including SQL catalog enforcement, memory lifecycle and visibility, visual evidence authorization, approvals and receipt reconciliation. All scenario data are synthetic.

All 33 backend tests passed. Ruff lint and formatting, strict mypy, the web check and the production Next.js build passed. Migration 017 is applied locally. The live Next.js proxy returned private, no-store on authenticated API output and frame protection on the workspace page. The restarted restricted worker indexed a temporary Meridian document and the fixture was removed.
