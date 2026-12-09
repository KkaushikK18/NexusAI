# Engineering foundation

The browser requests the Next.js status page. Its server component calls FastAPI over HTTP with a deadline. The API owns dependency credentials and fans out two independent checks. PostgreSQL answers SELECT 1, and Redis answers PING. The response contains one availability flag per dependency. The page fetches again on refresh.

The API and web application run on the Windows host. Compose runs the stateful services on loopback ports. PostgreSQL uses a named volume. Redis is disposable at this stage. Structured request events contain a generated identifier, HTTP method, duration and outcome. The identifier also travels back in the response header.

Future domain modules will share one application deployment. Workers will call the same application services from a separate process. Workspace authorization belongs at service and persistence boundaries. The authenticated workspace API now enforces capabilities and PostgreSQL row policies. See [workspace boundaries](adr/0003-workspace-boundaries.md) for the identity, business schema and read-only view design.

The workspace model gateway shares one asynchronous provider interface across JSON and streaming responses. PostgreSQL reservations bound workspace usage across workers. See [the gateway decision](adr/0004-model-gateway.md).

Phase 3 adds a PostgreSQL-backed ingestion worker and exact pgvector search. See [the ingestion decision](adr/0005-document-ingestion.md).

Phase 5 adds a bounded investigation loop over the shared model gateway. The tool registry exposes approved read-only services, and each call validates typed arguments and workspace capabilities before executing. The API streams tool outcomes and returns source-linked observations. See [Phase 5 investigations](PHASE_5.md).

Phase 6 connects the read-only registry to three logical MCP servers using the official SDK over in-process memory streams. Workspace-bound client sessions, policy checks and PostgreSQL audit receipts protect invocation. See [Phase 6 MCP tools](PHASE_6.md).

Phase 7 uses LangGraph to dispatch one dependency-ready batch at a time. PostgreSQL stores leased, revisioned workflow checkpoints scoped to the investigation owner and workspace. See [Phase 7 saved investigations](PHASE_7.md).
