# NexusAI implementation roadmap

Phases 0 and 1 are complete. Phase 2 is implemented and locally verified. Its hosted-provider smoke test awaits a configured API key. The next implementation phase is Phase 3 (baseline RAG).

## PHASE 0 — Engineering foundation

Acceptance gate: Launch both applications, pass static checks and tests, observe real readiness and an outage.

- Repository initialization
- Project specifications
- AGENTS.md
- FastAPI scaffold
- Next.js scaffold
- Dependency management
- Environment configuration
- Lightweight Docker setup
- Structured logging
- Health endpoints
- Initial CI
- Initial automated tests
## PHASE 1 — Backend and enterprise environment

Acceptance gate: Migrate an empty database, regenerate identical seeded records, reject cross-workspace access.

- PostgreSQL
- Alembic
- Core database models
- Authentication
- Workspace management
- Authorization
- Tenant isolation
- Meridian Commerce data generator
- Synthetic business database
- Ground-truth fixtures
## PHASE 2 — LLM foundations

Acceptance gate: Replay mock and live requests, validate schemas and enforce token limits.

- Provider-independent gateway
- Mock provider
- Real provider integration
- Structured outputs
- Prompt registry
- Streaming
- Token accounting
- Retry and budget policies
## PHASE 3 — Baseline RAG

Acceptance gate: Ingest a document and reproduce cited retrieval results against labeled questions.

- Document upload
- Asynchronous ingestion
- Parsing
- Chunking
- Embeddings
- Vector indexing
- Retrieval
- Cited answers
- Initial knowledge UI
- Retrieval baseline
## PHASE 4 — Advanced retrieval

Acceptance gate: Compare retrieval variants against the baseline on the same held-out set.

- Lexical retrieval
- Hybrid retrieval
- Reciprocal Rank Fusion
- Reranking
- Query transformation
- Hierarchical retrieval
- Corrective retrieval
- Retrieval experiments
## PHASE 5 — Custom agents

Acceptance gate: Exercise successful tool calls, denied calls and budget termination.

- Tool contracts
- Tool registry
- Trusted executor
- Custom agent loop
- ReAct-style execution
- Agent termination and budgets
- Baseline agent evaluation
## PHASE 6 — MCP infrastructure

Acceptance gate: Discover tools and verify policy enforcement and audit records for each call.

- MCP client
- Database MCP
- Knowledge MCP
- Business MCP
- Tool discovery
- Authorization policies
- Audit records
## PHASE 7 — Stateful orchestration

Acceptance gate: Resume a checkpointed plan and verify dependency ordering.

- LangGraph
- Router
- Planner
- Supervisor
- Specialized workers
- Dependency-aware execution
- Parallel execution
- Checkpointing
- Dynamic replanning
## PHASE 8 — Structured data and analytics

Acceptance gate: Run authorized read-only analyses and reproduce totals against ground truth.

- Schema retrieval
- Text-to-SQL
- AST validation
- Read-only execution
- Numerical analysis
- Chart generation
- Result verification
## PHASE 9 — Research and verification

Acceptance gate: Map claims to evidence and flag deliberately conflicting sources.

- Research tools
- Iterative research
- Evidence registry
- Claim-evidence mapping
- Contradiction detection
- Numerical verification
- Report generation
## PHASE 10 — Memory and context

Acceptance gate: Retrieve authorized memories within a measured token budget.

- Conversation memory
- Episodic memory
- Semantic memory
- Procedural memory
- Context budgeting
- Context compression
- Memory security
- Memory evaluation
## PHASE 11 — Controlled execution

Acceptance gate: Interrupt an approved write and reconcile a single receipt after retry.

- Action proposals
- Approval system
- Interrupt and resume
- External action execution
- Idempotency
- Reconciliation
- Execution receipts
- Live event streaming
## PHASE 12 — Multimodal intelligence

Acceptance gate: Locate cited visual evidence on held-out scans, charts and tables.

- Advanced document parsing
- OCR
- Tables
- Charts
- Images
- Vision model integration
- Multimodal retrieval
- Multimodal evaluation
## PHASE 13 — Security consolidation

Acceptance gate: Pass release tests for tenant isolation, tool permissions and resource limits.

- Threat model
- Prompt-injection testing
- Tenant isolation testing
- Tool authorization
- SQL security
- Memory security
- Cache isolation
- Resource exhaustion controls
- Safe deployment review
## PHASE 14 — Evaluation laboratory

Acceptance gate: Replay versioned evaluations and compare results with baseline runs.

- Golden datasets
- Evaluation runner
- Retrieval metrics
- Generation metrics
- Agent metrics
- Security metrics
- Architecture comparisons
- Evaluation dashboard
## PHASE 15 — Fine-tuning and inference

Acceptance gate: Compare held-out quality, latency and cost before adopting a trained model.

- Training dataset
- Model selection
- LoRA or QLoRA
- Training experiments
- Held-out evaluation
- Fine-tuned planner integration
- Optional vLLM deployment
- Inference benchmarks
## PHASE 16 — Production engineering

Acceptance gate: Load-test recovery, queue durability, rate limits and cost instrumentation.

- Durable queue infrastructure
- Transactional outbox
- Failure recovery
- Advanced caching
- Rate limiting
- LLMOps
- Observability
- Load testing
- Cost optimization
## PHASE 17 — Deployment and publication

Acceptance gate: Deploy a reproducible demo, pass release gates and publish reports and teardown steps.

- Docker production images
- Affordable public demo
- Terraform
- AWS reference deployment
- CI/CD
- Security release gate
- Public documentation
- Demonstration video
- Benchmark report
- Research report

