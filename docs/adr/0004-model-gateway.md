# 0004 · Reserve model usage before inference

Use one asynchronous generation path for JSON and event-stream responses. A versioned registry owns instructions and schemas. The deployment chooses its provider. Each adapter normalizes provider output into fragments and usage records. A deterministic adapter makes end-to-end development and prompt regression tests reproducible without credentials.

Store attempts alongside workspace identity in PostgreSQL. Serialize admission per workspace, settle each attempt independently and retain estimates when final usage is unavailable. A process-local counter would lose state on restart and admit conflicting reservations on different workers. The database adds two short transactions per attempt.

The first release uses one configured model at a time and fails visibly when it cannot serve a request. This keeps model selection and spending inspectable. Cross-provider fallback, retrieval and tool execution belong to later capabilities.
