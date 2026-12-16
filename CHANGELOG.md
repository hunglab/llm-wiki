# Changelog

## [Unreleased]

### Added

- Study Workflow v0.2: concept and paper scope resolution, shared teaching and assessment rules, a generic learner-profile template, and deterministic checks in `checks/`. This is not the V1 reliability milestone.
- English and Vietnamese root usage guides (`README.md`, `README.vi.md`) and Research Reading guides (`RESEARCH_READING.md`, `RESEARCH_READING.vi.md`), merged in [#3](https://github.com/hunglab/llm-wiki/pull/3) at `eb28600`. These files are on `main` after annotated tag `v0.1.0` (`d28e1c2`).

### Changed

- Study notes may include optional corrected-misconception and engineering-insight sections. Required fields, `outputs/study/`, and the save-then-accept flow are unchanged.

## [0.1.0] - 2026-12-16

Published on 2026-12-16 as annotated tag [`v0.1.0`](https://github.com/hunglab/llm-wiki/releases/tag/v0.1.0) at `d28e1c2`, with a public GitHub release. The public five-query demo has human acceptance. The private baseline was accepted separately by the project owner, subject to the process exceptions in [docs/releases/v0.1.0.md](docs/releases/v0.1.0.md). [docs/baseline/v0-2026-12-16.md](docs/baseline/v0-2026-12-16.md) separates the recovered pre-acceptance measurement (62 of 62) from the later 64 of 64 check. The release notes and baseline file keep that evidence, including the wording written before the tag.

### Added

- Synthetic public demo in `examples/demo-vault`: four fictional sources, one byte-identical duplicate, concept pages that keep an unresolved handling disagreement, five accepted queries (including abstention), and a demo lint report with no findings.
- Reproduction guide (`docs/demo.md`), public baseline (`docs/baseline/v0-2026-12-16.md`), fixture lint record, and v0.1.0 release notes.
- Project documentation, agent contract, schema, page templates, and planted lint fixtures.

### Not in this version

- No Python wiki engine, vector database, MCP server, Docker setup, or paid service.
- No RAG comparison. Latency, tokens, and cost are N/A.
- Quote-span checks are not citation-accuracy scores.
- Private vault text is not included. The private baseline status above is the owner's report. This repository does not re-verify that vault.
- Historical per-source reviewable diffs were not retained. That gap is a documented process exception, not a passed gate.
- The six-hour implementation timebox was not measured. It is UNVERIFIED and is not estimated.
- The experimental Mini Agent Harness is not included. It stays on its own branch.
