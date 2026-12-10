# Phase 14 Evaluation Laboratory

Open **Workspaces → Evaluation laboratory** as a workspace administrator and select **Load evaluation results**. Choose a suite and split to see the current results, recorded baseline, deltas, sample sizes and individual cases. The dashboard reads local synthetic artifacts. Running a replay is a separate command, and refreshing the dashboard never starts one.

## Replay locally

Start the core database dependencies and run the local credential bootstrap from the README first. From the repository root, run:

```powershell
uv run --directory apps/api python ../../evaluation/run.py --variant hybrid
uv run --directory apps/api python ../../evaluation/run.py --variant hybrid --split held-out --trials 2
```

The first command evaluates both splits and writes evaluation/runs/latest.json. The second replaces it with a repeated held-out run. The runner supports dense, lexical, hybrid, reranked and corrective variants. To preserve a timestamped experiment, use --output with a separate path. The checked-in dense baseline is evaluation/baselines/laboratory-v1.json. Update it deliberately by replaying the dense configuration to that path.

The runner uses a fresh migrated PostgreSQL database, the fixed Meridian seed, eight authored documents with stable IDs, and the deterministic mock model. It calls the application through FastAPI's integration harness, runs the restricted document worker, and removes its database afterward. It never reads live customer workspaces or calls a hosted model. Test-only model and tool limits permit replay bursts without changing the application defaults. The artifact stores scores, anonymized case IDs, configuration, Git commit or dirty-worktree marker, creation time, fixture seed and fingerprint. It contains no source documents or credentials.

## Suite and metrics

| Suite | Cases | Checks |
| --- | ---: | --- |
| Retrieval | 9 | Unique-document Recall@4 and Precision@4, MRR, nDCG@4, no-evidence cases, and latency. |
| Generation | 8 | Known answer fragments, extractive support, citation precision and coverage, unsupported-answer rate and abstention. |
| Analytics | 8 | Result shape and exact totals against the versioned Meridian fixture, and independent reconciliation. |
| Agents | 5 | Direct RAG, ReAct, forced parallel workflow mode and adaptive workflow mode. The comparison checks expected successful tools, completion, steps, argument validation, graph validity and dependency order where applicable. |
| Security | 7 | Ordinary access-policy tests with administrator, viewer and outsider identities. Checks status, denied tool rows and a known synthetic evidence marker. |
| Recovery | 3 | Stale checkpoint replay and repeated execution with one stable receipt. The broader integration suite also tests interrupted receipt reconciliation. |

The dataset labels development and held-out cases explicitly. Reports summarize each split separately. Deltas align by suite, split, architecture and metric, and require a matching dataset fingerprint. Sample sizes exclude non-applicable metrics. Positive-case retrieval metrics omit cases with no expected documents. Latency is measured at the local integration boundary and throughput is derived from those sequential timings. Token and model-call metrics use the existing usage ledger. The mock reports byte-based usage and zero model charges. These figures do not estimate hosted latency or billing. Full answer adjudication, provider time-to-first-token, distributed queue performance, model routing and fine-tuning experiments remain outside this fixture.

## Recorded results

The dense baseline and hybrid candidate each replayed 40 golden cases and produced 100 measurements. Both scored 1.0 Recall@4 on three positive held-out retrieval cases and reproduced all eight analytics results. All seven access-policy cases and all three replay cases passed. On five orchestration cases, the adaptive workflow used exactly the expected successful tools and completed all five. ReAct completed all five, with four matching the expected tool set. The fifth made an extra document search on a sales-only task. The held-out subset remains small and uses the deterministic mock, so these results describe the tested configurations and cases.

The live Next.js proxy served the workspace page and the authenticated dashboard API. The response contained the dense baseline, hybrid candidate, and 232 matched metrics. Test coverage checks that viewers and outsiders cannot access the dashboard. Manual browser interaction was not checked.

All 36 backend tests passed. Ruff lint and formatting, strict mypy, web checks and the production Next.js build passed. The API, web app and local ingestion worker were started for this phase.
