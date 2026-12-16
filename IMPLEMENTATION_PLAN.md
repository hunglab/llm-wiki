# Implementation plan

Release-candidate status, 2026-12-16: `release/v0.1.0` holds the public synthetic demo. The schedule and acceptance criteria below are unchanged. This banner does not mark that schedule passed. The private vault was not read or copied for this candidate.

Four stages stay distinct. A later stage does not close an earlier one.

- Private research baseline acceptance. The project owner accepted this stage outside this repository, subject to the process exceptions in [docs/releases/v0.1.0.md](docs/releases/v0.1.0.md). This repository does not re-verify that vault. The six-hour clock in the schedule below was not measured and is UNVERIFIED.
- Public synthetic demo acceptance. The fictional vault in `examples/demo-vault`. Human verdicts for q-001 through q-005 are `pass`. Historical per-source reviewable diffs were not retained. That gap is a documented process exception, not a passed gate. This stage does not stand in for the private baseline.
- Release candidate preparation. This branch holds the demo for review.
- Final release publication. An annotated tag and a public release. Not done.

## Mission and constraints

Reproduce Karpathy's wiki in one day (360 minutes), dogfood during RAG study, then evolve into shared memory only when evidence warrants it. Local-first, no incremental hosting cost in V0; later total incremental budget $5–10/month. Use existing coding agent and Obsidian. No custom backend, vector DB, Docker, MCP, crawler or scheduling in V0. Private vault separate from public engine. Read AGENTS.md; propose plan and wait for approval before coding.

## V0 schedule

Approved 2026-12-15. The clock starts at implementation. Hard stop at six hours. Dogfood waits until authorized Markdown or text files are already in the private vault `raw/` tree. Page budget per source: one source page and at most three concept or entity updates, one review per source. Conventions live in docs/schema.md.

1. Schema, templates, empty demo directories, and synthetic fixtures in this repository.
2. Point the private vault `AGENTS.md` at `../llm-wiki/docs/schema.md`. Do not ingest yet.
3. Ingest ten text sources, one at a time. Re-ingest the first and expect no second page.
4. Five checked queries in the private `outputs/queries/`: single-source, multi-source, comparison, contradiction, unanswerable. If the corpus has no real contradiction, mark that query unmet. Do not invent a disagreement.
5. Lint the private wiki and `examples/fixtures/`. Write failures, observable costs, and unmet gates. No release tag. Sanitized demo only after the content gates pass.

Text and Markdown only. No PDF parser, Web Clipper, crawler, CLI, or vector index in this pass.

## Acceptance

Vault opens; raw unchanged; ten sources; duplicate ingest does not duplicate pages; one concept cites two sources; five answers checked against evidence; deliberate broken link or missing provenance detected; untrusted source instructions ignored; reproducible workflow and restore path documented. Safety and lint proofs use `examples/fixtures/` only. Stop at six hours and report unmet gates. No invented results. Publish sanitized demo separately after acceptance.

## Later milestones (not authorized for immediate implementation)

V1: Python CLI, content hashes, structured extraction, reviewed patches, deterministic checks, SQLite FTS5, recoverable writes, bounded retries and cost telemetry as justified by observed failures. V2: controlled retrieval evaluation, read-only MCP search/get and reviewed write proposals, wiki-first/raw fallback; pgvector only if evidence supports it. V3: Research Radar discovery and human-approved ingestion; no paid deployment or scheduling without approval.

## Agent handoff

First response: workspace findings, minimal file changes, test plan, risks, time estimate and questions. Wait for approval. During implementation report actual checks and stop at scope/timebox. Independent review should report PASS/FAIL for each gate without changing files.

See ROADMAP.md and docs/research/research-plan.md.
