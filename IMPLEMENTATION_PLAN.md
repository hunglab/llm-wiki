# Implementation plan

## Mission and constraints

Reproduce Karpathy's wiki in one day (360 minutes), dogfood during RAG study, then evolve into shared memory only when evidence warrants it. Local-first, no incremental hosting cost in V0; later total incremental budget $5–10/month. Use existing coding agent and Obsidian. No custom backend, vector DB, Docker, MCP, crawler or scheduling in V0. Private vault separate from public engine. Read AGENTS.md; propose plan and wait for approval before coding.

## V0 schedule

1. 30m: read original gist.
2. 45m: configure Obsidian, Web Clipper, coding agent and private Git vault.
3. 45m: define raw/wiki/outputs, source IDs, provenance, index and log.
4. 90m: ingest ten authorized sources; merge linked concepts and check duplicates.
5. 60m: five checked queries (single-source, multi-source, comparison, contradiction, unanswerable).
6. 45m: lint, review diff and backup.
7. 45m: document failures, costs where observable and integration ideas.

## Acceptance

Vault opens; raw unchanged; ten sources; duplicate ingest does not duplicate pages; one concept cites two sources; five answers checked against evidence; deliberate broken link or missing provenance detected; untrusted source instructions ignored; reproducible workflow and restore path documented. Stop at six hours and report unmet gates. No invented results. Publish sanitized demo separately after acceptance.

## Later milestones (not authorized for immediate implementation)

V1: Python CLI, content hashes, structured extraction, reviewed patches, deterministic checks, SQLite FTS5, recoverable writes, bounded retries and cost telemetry as justified by observed failures. V2: controlled retrieval evaluation, read-only MCP search/get and reviewed write proposals, wiki-first/raw fallback; pgvector only if evidence supports it. V3: Research Radar discovery and human-approved ingestion; no paid deployment or scheduling without approval.

## Agent handoff

First response: workspace findings, minimal file changes, test plan, risks, time estimate and questions. Wait for approval. During implementation report actual checks and stop at scope/timebox. Independent review should report PASS/FAIL for each gate without changing files.

See ROADMAP.md and docs/research/research-plan.md.
