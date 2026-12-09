# Comparing retrieval stages

Run the experiment in tests/test_retrieval.py. Full-text search uses a stored tsvector and a GIN index to filter matching chunks. PostgreSQL's ts_rank_cd uses cover density. The AND behavior of an ordinary web-search query can drop a relevant document when the user's question contains words absent from the document.

Read search in nexus/knowledge/retrieval.py. It executes each ranking within the same workspace and optional document scope. Reciprocal Rank Fusion sums inverse rank contributions per passage. Rank positions have comparable meaning across the two lists even though cosine distance and full-text scores use different scales.

Follow the shortlist into the reranker. TinyBERT encodes each query and passage together. Attention can compare their tokens directly. The CPU cost grows with the candidate count and input length. Running it on a limited set bounds work. The current baseline uses a fixed shortlist of sixteen and sends at most four excerpts to the model.

Expanded search can recover vocabulary changes and multi-part questions. It can also add unrelated evidence. Corrective search relaxes the query only when the earlier lists are empty and requires multiple shared terms before returning a result. Compare an ambiguous query, an unfamiliar synonym and a multi-part question in the workspace. Discuss why a higher MRR on one fixture is insufficient justification to increase latency for every request.
