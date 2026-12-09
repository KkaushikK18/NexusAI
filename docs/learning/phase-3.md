# Following a citation

In nexus/knowledge/routes.py, follow an upload through the tenant check, content hash and queued row. Then read worker.py. Imagine two workers see the same queue. FOR UPDATE SKIP LOCKED gives one worker the row while the other continues. The original, publishing state and chunks share a database transaction boundary. A crash before commit does not expose partial chunks.

Follow the question through index.py and the pgvector distance operator. The local embedding hashes terms into a fixed-length vector. Normalization makes the angle about term composition rather than total passage length. Collisions and synonyms limit its accuracy. Compare ranking a question with matching terms, one with paraphrases, and one with no overlap. The integration fixture measures top-1 performance on three known cases. A larger held-out suite should track recall@k and abstention separately.

Finally follow the evidence into the Phase 2 gateway. Citation numbers refer to the retrieved set. The response endpoint resolves those numbers back to excerpts from the same workspace. Consider the interview question of whether a valid citation guarantees a correct answer. Source identity can be checked deterministically, while claim support needs additional evaluation or verification.
