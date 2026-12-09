# Phase 4 · Advanced retrieval

## Try it

Open the [workspace](http://127.0.0.1:3000/workspaces), select Meridian Commerce and open **Ask**. Under **Search in**, choose all ready documents or one document. Open **Retrieval settings** to compare the six search methods. Try “How late was replenishment at West warehouse?” and expand the citation. The result identifies the selected retrieval method, the reranker if used, and whether corrective search broadened the query.

| Method | How it selects evidence |
|---|---|
| Vector baseline | Phase 3 exact pgvector cosine distance over local word-hash embeddings |
| Full-text | Indexed PostgreSQL English text search with cover-density ranking |
| Hybrid | Reciprocal Rank Fusion of vector and full-text candidate lists |
| Hybrid with reranking | Scores each fused query–passage pair jointly with TinyBERT when installed |
| Expanded query | Adds bounded clauses and domain synonyms before reranking |
| Corrective search and context | Broadens an empty shortlist and, when there is space, adds adjacent passages from the same document and page |

The default is hybrid. It keeps inference out of retrieval and combines exact term signals with the existing vector baseline. All modes use the same workspace authorization and pass only the selected excerpts to Gemini. PostgreSQL backfills the full-text index for existing documents when revision 004 runs. Adjacent excerpts keep their own passage identifiers, and long excerpts are centered around matching terms. The local model does not send query or passage content to the model repository.

## Run locally

Follow the [README](../README.md), then upgrade PostgreSQL and optionally install the CPU reranker:

```powershell
uv run --directory apps/api alembic upgrade head
uv sync --directory apps/api --locked --extra rerank
uv run --directory apps/api --extra rerank python -m nexus.knowledge.rerank
uv run --directory apps/api --extra rerank uvicorn nexus.main:app --port 8001 --env-file ../../.env.runtime --no-access-log
```

The install command fetches a pinned quantized TinyBERT ONNX model and tokenizer and verifies their SHA-256 digests. The app uses a bounded term-overlap reranker when the optional files or libraries are absent. Start the web app and ingestion worker using the Phase 3 commands. [Model upstream and license](https://huggingface.co/Xenova/ms-marco-TinyBERT-L-2-v2)

## Reproduce the retrieval experiment

```powershell
uv run --directory apps/api --extra rerank pytest -q -s tests/test_retrieval.py
uv run --directory apps/api --extra rerank pytest -q
uv run --directory apps/api --extra rerank ruff check . ../../demo_company/generator
uv run --directory apps/api --extra rerank ruff format --check . ../../demo_company/generator
uv run --directory apps/api --extra rerank mypy nexus tests
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web run build
```

The experiment loads eight documents into a disposable workspace. All modes run on the same seven answerable questions and two distractor questions. Relevance is labeled at document level. The median includes retrieval and local reranking after warmup, excluding model generation and authentication.

| Mode | Recall@4 | Precision@4 | MRR | nDCG@4 | Empty distractors | Median ms |
|---|---:|---:|---:|---:|---:|---:|
| Vector | 1.000 | 0.286 | 0.929 | 0.947 | 2/2 | 11.10 |
| Full-text | 0.286 | 0.071 | 0.286 | 0.286 | 2/2 | 15.52 |
| Hybrid | 1.000 | 0.286 | 0.929 | 0.947 | 2/2 | 21.79 |
| Reranked | 1.000 | 0.286 | 1.000 | 1.000 | 2/2 | 43.58 |
| Expanded | 1.000 | 0.286 | 1.000 | 1.000 | 2/2 | 72.80 |
| Corrective | 1.000 | 0.286 | 1.000 | 1.000 | 2/2 | 82.77 |

TinyBERT improved rank ordering on this fixture. The extra expansion and corrective stages added latency without improving aggregate ranking here. A separate assertion tests recovery from an empty initial shortlist. These are small local retrieval measurements. Broad answer correctness, citation precision, model token cost, multilingual text and larger corpora require further evaluation. The benchmark keeps the Phase 3 embeddings for compatibility, so the vector leg still represents lexical features.

[Benchmark labels](../evaluation/datasets/retrieval_v1.json) · [Implementation](../apps/api/nexus/knowledge/retrieval.py) · [Learning notes](learning/phase-4.md)

Local verification passed all 18 backend tests, Ruff, mypy, frontend checks and the production build. A live web-origin request scoped to the West warehouse report used TinyBERT and Gemini and returned seven days late with the expected citation. Hosted CI was not run in this session.
