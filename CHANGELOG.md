# Changelog

## Unreleased

- Added the Mini Agent Harness v0.1 under `engineering/`: JSON task contracts, deterministic gates, worktree execution, bounded repair, Cursor review parsing, and draft pull-request handoff. No release tag.
- Added a hardening pass for harness publishing: empirical sandbox evidence, authenticated approval provenance, a trusted gate manifest, named CI on the published head, and an allowlisted GitHub repository check. Live publishing stays off unless those gates pass. No release tag.
- Bound sandbox denials to the attempted tool operation, required the allowlisted actor and exact task digest, checked the push URL and base SHA, and added a structural wiki integrity check. A no-publish run is not reported as isolated. Supervised publication remains a proposal. No release tag.
- Established project documentation, agent contract, synthetic demo scaffold and evaluation plan.
- Defined the V0 schema, page templates, and synthetic lint/safety fixtures. No sources ingested and no benchmark results.
- No functional release or measured benchmark yet.
