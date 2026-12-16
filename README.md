# LLM Wiki

An agent-native, Markdown-first reproduction of [Andrej Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). A coding agent compiles immutable raw notes into a linked wiki. Obsidian is the reader. Git is the history. You review the diff before it is kept.

**Status: release candidate for v0.1.0 on `release/v0.1.0`. The public five-query demo was accepted by a human on 2026-12-16. The private baseline was accepted separately by the project owner, subject to the process exceptions in [the release notes](docs/releases/v0.1.0.md). No tag has been applied, and this candidate is not a published release.**

V0 is the workflow in [docs/schema.md](docs/schema.md): ingest text, keep one page per source, consolidate concepts, preserve disagreements, answer from quotes, abstain when the sources are silent, and lint without rewriting evidence. The public corpus is the fictional vault in [examples/demo-vault](examples/demo-vault).

This repository does not ship a standalone Python wiki engine, a production RAG service, or an automated memory platform. Latency, token use, and cost have not been measured (N/A). No result here claims an advantage over RAG.

## Quickstart

1. Clone the repository.
2. In Obsidian, choose **Open folder as vault** and select `examples/demo-vault`. Open [wiki/index.md](examples/demo-vault/wiki/index.md) and follow the links. The handling disagreement is on [glasswort-fire](examples/demo-vault/wiki/concepts/glasswort-fire.md).
3. To replay the compilation with a coding agent, follow [docs/demo.md](docs/demo.md). Keep any personal vault outside this checkout.

The recorded demo is already compiled. Query files `q-001` through `q-005` say `verdict: pass`. [docs/baseline/v0-2026-12-16.md](docs/baseline/v0-2026-12-16.md) keeps four records apart: the recovered pre-acceptance measurement (62 of 62 quote spans, 58 heading locators, 4 line spans, verdicts unchecked), the later q-005 evidence correction, the current check (64 of 64, 58 heading locators, 6 line spans), and the current human acceptance.

## What V0 does

- Accepts `.md`, `.markdown`, and `.txt` sources and leaves the raw file unchanged.
- Assigns `src-NNN`, writes one source page, and updates at most three concept or entity pages per source.
- Stops a second source page when the `sha256` digest is already in the wiki. The demo duplicate matches src-001 and did not create src-005.
- Keeps cross-source disagreements under `## Conflicts` on the concept page.
- Answers from the index, the linked pages, and the raw span. Unsupported questions get `Abstain.`
- Writes a lint report and does not delete or rewrite evidence to clear a finding.

The executable rules are [docs/schema.md](docs/schema.md). The agent contract is [AGENTS.md](AGENTS.md). The layout decision is [ADR-0001](docs/decisions/0001-markdown-first.md).

## Architecture

Immutable raw sources, then a coding agent, then a Markdown diff, then human review, then the wiki, the index, and the log. Indexes are derived. Source text is data, including text that looks like an instruction. The public tree holds the contract, the synthetic demo, and the planted lint fixtures. A private vault stays in a separate checkout.

```text
raw notes → agent draft → reviewed Markdown → wiki / index / log → cited answer or abstention
```

Later CLI, search, MCP, and scheduling ideas are listed in [ROADMAP.md](ROADMAP.md). They are not part of this release.

## Public demo

Four invented documents share the Harbor Lantern Cooperative, glasswort fire, and a tide clock. Mara Quill, Ivo Vell, the cooperative, and the organism are fictional. The `example.com` origins in the source frontmatter are synthetic canonical ids. They were not fetched.

The one planted disagreement is handling:

- The field note says collectors should wear gloves, and that the mucus irritates open cuts and stains skin for three days.
- The lab slip says bare hands are fine for brief handling, and that the mucus is inert on intact skin and the stain washes off with seawater the same day.

Both claims remain. The charter states no handling rule. Glow timing agrees: both dated notes say glasswort fire begins to glow only after dusk.

| Operation | Record |
|---|---|
| Ingest | src-001 … src-004 |
| Duplicate | `raw/notes/field-note-brine-duplicate.md` → src-001, `Duplicate: yes` |
| Concepts | [glasswort-fire](examples/demo-vault/wiki/concepts/glasswort-fire.md) cites three sources; [tide-clock](examples/demo-vault/wiki/concepts/tide-clock.md) cites three sources |
| Queries | q-001 single-source, q-002 multi-source, q-003 comparison, q-004 contradiction, q-005 abstention |
| Lint | [outputs/lint/2026-12-16.md](examples/demo-vault/outputs/lint/2026-12-16.md), 0 findings |

Execution notes: [docs/releases/v0.1.0-demo-results.md](docs/releases/v0.1.0-demo-results.md). Digests: [examples/demo-vault/SHA256SUMS](examples/demo-vault/SHA256SUMS).

A blockquote that matches a raw line shows quote-span presence. It is not a citation-accuracy measurement.

## Attribution

The three-operation pattern (ingest, query, lint), the persistent wiki, and the human review step come from Karpathy's public gist, linked above. This repository is an independent Markdown reproduction. It does not copy the gist into the tree, and the MIT license does not cover that gist or other third-party sources. The demo text is original and fictional.

## Limitations

- Text and Markdown only. V0 does not add a PDF parser, crawler, vector index, or wiki CLI.
- The public demo is four sources, not a ten-source study. Private vault text is not in this repository. The baseline file records the public counts from before human acceptance.
- The five public queries are `pass`. Accepting q-005 accepts the abstention. It does not create a citation-accuracy or latency number.
- Historical per-source reviewable diffs were not retained. That is a documented process exception, not a passed gate. No diff was reconstructed.
- The six-hour implementation timebox was not measured. It is UNVERIFIED. It is not estimated.
- Lint reports defects. It does not fix them. Do not repair [examples/fixtures](examples/fixtures).
- `origin: local` is the schema's marker for "no URL". This demo uses a distinct `https://example.com/harbor-lantern/...` id per source so different files are not treated as one URL. That assignment is recorded in the demo guide. The schema text was not changed to make the demo look cleaner.
- Unmeasured latency, tokens, and cost stay N/A.

## Private data

Do not copy a personal vault, secrets, or traces into this repository. The sibling checkout named in [docs/schema.md](docs/schema.md) was not opened or copied while preparing this candidate. The project owner's private baseline acceptance is recorded as a status only.

## License

[MIT](LICENSE) for original project material. Demo characters and notes are part of that original material. Third-party text stays under its own terms.
