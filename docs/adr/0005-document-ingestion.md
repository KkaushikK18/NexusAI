# 0005 · Publish complete document indexes from a PostgreSQL queue

Use PostgreSQL for bounded development uploads and ingestion jobs. This keeps deduplication, worker ownership and index publication transactional without introducing another service. Store page and chunk provenance with exact pgvector vectors. Build the extension into the existing PostgreSQL 17 Alpine image and retain the named volume.

Use a deterministic local embedding first. It permits offline evaluation and avoids disclosing whole documents to an embedding provider. Forward only retrieved excerpts to the hosted generation adapter. The trade-off is weaker synonym recall. Measure learned embeddings and retrieval variants on labeled questions before choosing a production configuration.
