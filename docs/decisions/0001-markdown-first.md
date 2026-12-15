# ADR-0001: Markdown-first storage

Status: Accepted design decision (2026-12-15); implementation pending.

Context: personal technical research needs inspectability, portability and low cost.

Decision: use Markdown as canonical compiled knowledge, preserve raw sources separately. No vector database in V0.

Alternatives: PostgreSQL/pgvector, graph database, managed vector search.

Trade-offs: easy Git/Obsidian integration, limited structured querying and potential context pressure. Revisit when measured retrieval quality, consistency, latency or cost becomes a bottleneck. Compare against the unchanged baseline.
