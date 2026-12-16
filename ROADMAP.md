# Roadmap

| Milestone | Target tag | Gate |
|---|---|---|
| V0: agent-native reproduction | v0.1.0 | 6-hour local MVP, 10 sources, 5 checked queries, lint, sanitized demo |
| V1: reliability | v0.2.0 | Observed failures justify CLI, deduplication, validation and search; regression evidence |
| V2: shared memory | v0.3.0 | Controlled wiki/RAG/hybrid comparison; MCP integration and measured cost/latency |
| V3: automation | v0.4.0 | Research Radar discovery, approval, ingestion, freshness and cost evidence |
| Stable | v1.0.0 | Demonstrated stability |

All milestones are planned. Use V0 during RAG study before expanding. Main plus short-lived feature branches; annotated tags only after acceptance. Record ADRs and actual experiment results. No fixed deadlines.

## Status on 2026-12-16

The gate table above is unchanged. A process exception is not a pass of that table. Current acceptance is below. [docs/baseline/v0-2026-12-16.md](docs/baseline/v0-2026-12-16.md) separates the recovered pre-acceptance measurement (62 of 62, verdicts unchecked), the q-005 evidence correction, the current 64 of 64 quote-span check, and the current human acceptance. The recovered file's historical wording does not split or pass the gate table.

| Stage | What it requires | Status |
|---|---|---|
| Private research baseline acceptance | The V0 schedule and acceptance list in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md): ten private sources, one review per source, five human-checked private queries, lint, and a sanitized demo only after those content gates pass | Accepted by the project owner outside this repository, subject to the process exceptions in the release notes. This repository does not contain that vault and does not re-verify it. |
| Public synthetic demo acceptance | The fictional vault in `examples/demo-vault` | Human verdicts for q-001 through q-005 are `pass`. Functional checks for this vault are in the release notes. Per-source diffs were not retained. |
| Release candidate preparation | Branch `release/v0.1.0`, merged to `main` by [#2](https://github.com/hunglab/llm-wiki/pull/2) at `d28e1c2` | Merged. |
| Final release publication | Annotated tag `v0.1.0` and the [public GitHub release](https://github.com/hunglab/llm-wiki/releases/tag/v0.1.0) | Published 2026-12-16. Tag `v0.1.0` points at `d28e1c2`. |

Documentation merged in [#3](https://github.com/hunglab/llm-wiki/pull/3) (`eb28600`) is on `main` after tag `v0.1.0`. It is outside that tag. Measurements and process exceptions stay in the release notes and in [docs/baseline/v0-2026-12-16.md](docs/baseline/v0-2026-12-16.md).

### Process exceptions

Approved by the project owner for V0. These are not passed verification gates, and they do not waive source integrity, evidence correctness, human query acceptance, duplicate detection, contradiction handling, lint, or privacy.

| Exception | Record | Not recorded as |
|---|---|---|
| Historical per-source reviewable diffs were not retained, in the private baseline and in this public demo. | Documented process exception | PASS |
| The six-hour implementation timebox was not measured. No start, stop, or duration is reconstructed or estimated. | UNVERIFIED | PASS or FAIL |
| Latency, token consumption, and cost were not measured. | N/A | A number |

V1, V2, and V3 are unchanged plans. They are not implemented.

No comparative RAG result has been recorded. Latency, tokens, and cost are N/A.
