# ADR-0001: Markdown-first storage

Status: Accepted (2026-12-15). A public Markdown demo was added on 2026-12-16. No vector database is part of that demo.

Context: personal technical research needs inspectability, portability and low cost.

Decision: use Markdown as canonical compiled knowledge, preserve raw sources separately. No vector database in V0.

Alternatives: PostgreSQL/pgvector, graph database, managed vector search.

Trade-offs: easy Git/Obsidian integration, limited structured querying and potential context pressure. Revisit when measured retrieval quality, consistency, latency or cost becomes a bottleneck. Compare against the unchanged baseline.
