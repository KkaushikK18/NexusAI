# Phase 10 memory and context

Open **Workspaces → Workspace memory**. Save a private conversation note, a research outcome, a supported claim from a saved report, or a procedure from the approved catalog. A workspace administrator can share an approved procedure within the workspace. Preview the context for an objective with a budget, or opt into memory as background in **Agent investigation**. Existing investigations use their original default without memory.

Conversation notes are explicitly saved by the user and marked user supplied. Episodic memory records prior research outcomes. Semantic memory requires a supported and cited claim from an authorized saved report and records its provenance. Procedural memory is limited to the built-in approved catalog. Saved entries carry an owner, workspace, creation time, and expiration. Replace preserves the earlier entry as invalidated. Invalidate and expiry exclude the entry from recall. Delete removes the entry. Expired entries remain visible to the owner for management.

PostgreSQL row-level security controls private and shared entries. Every recall checks current workspace permissions. Research-derived memories also require current knowledge and database read access. Recall happens per agent turn after opt-in. Memory is labeled as untrusted background and cannot be cited as an observation or change the tool catalog or its permissions. Conversation text and model outputs never become verified facts automatically.

The context builder supports bounded full, recent, extractive summary, lexical retrieval and hybrid strategies. The hybrid uses relevant entries and recent conversation notes, deduplicates text and compresses longer passages. Tool observations are deduplicated and excerpted when needed to fit the prompt. Agents reserve output capacity and omit optional memory if it would exceed the turn's remaining estimated budget, cost limit or prompt limit. Token accounting uses the gateway's conservative UTF-8 estimate. Provider usage is accounted for separately. No tokenizer or generated conversation summary is required.

## Verification

A local selection benchmark used a six-entry fixture with one relevant sales fact, a budget of 360 estimated tokens and 500 selections per strategy. Full history used 300 units, recent 300 and summary 299, and all three missed the fact. Retrieval and hybrid used 80 units and both retained the figure. Mean selection latency was 0.14 to 0.22 ms over the five strategies. This measures retrieval and retention on the fixture. Live Gemini answer quality was not measured.

Through the local web proxy, a Meridian entry was saved, recalled within 114 of 400 estimated tokens, and deleted. The workspace page returned HTTP 200. Browser interaction was not manually checked.

All 26 backend tests passed. The integration suite checked permissions, provenance, expiration, replacement, invalidation, deletion, and agent opt-in with a mock provider. Ruff lint and formatting, strict mypy, web checks and the production Next.js build passed.
