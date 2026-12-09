# Phase 9 research and verification

Open **Workspaces → Research reports** with analyst, operator or administrator access. Enter an objective, inspect claim citations, and reopen saved reports from the selector. Analysts in the same workspace can inspect the same immutable evidence snapshots. Reports persist independently of later edits to the source collection.

The engine searches indexed workspace documents and checks monthly gross sales through the Phase 8 reader when the objective mentions sales, revenue or receipts. The first document search can run alongside the database query. Follow-up searches address a detected conflict, the latest returned month, missing passages or related search terms. Each report uses at most three document searches with four passages per search and one monthly analysis. Database connection retries and row limits follow Phase 8. Research runs locally without Gemini or external web access.

Documents retain exact indexed text, document ID and passage location. Content hashes, retrieval times and source-quality notes accompany citations. The evidence registry deduplicates identical source snapshots inside each workspace. Reports store individual retrieval timestamps. Unknown publication dates stay unknown. The database verifies its grouped totals and the report records the integer-cent inputs and subtraction for its latest-period comparison.

Conflict detection covers explicit monthly gross sales in USD with ISO months, and simple same-subject policy statements with opposing values such as required versus optional. Other prose is attributed to its source. The engine does not adjudicate unrestricted prose, shared assumptions or causality. Sales results cover the recorded series. The engine does not interpret arbitrary date or product filters. Markdown, PDF and JSON carry the evidence text. CSV exports the claim mapping with evidence IDs that resolve through the workspace registry.

The API root is `/api/v1/workspaces/{space}/research`. POST creates a report. GET lists the latest 30. Append a report UUID to read its snapshot, `/{report_id}/export/{md|pdf|csv|json}` for a download, or `/evidence/{evidence_id}` for a registry record. Access checks apply on every read. Migration 009 adds the research schema to PostgreSQL.

## Verification

The test suite passed 24 tests. The conflict integration test ingested two deliberately inconsistent documents, checked both citations and denied an outsider access to the saved report and its exports. A seeded enterprise integration test checked monthly amounts against the generated fixture and recomputed the difference. Ruff lint and format, strict mypy, web checks and the Next.js production build passed.

A live Meridian report through the Next.js proxy produced three claims after three searches. The database returned March gross sales of $48,453.10 and April gross sales of $41,164.86. The saved report and its PDF both returned HTTP 200. The browser UI was production-built; manual browser interaction and visual PDF layout were not checked.
