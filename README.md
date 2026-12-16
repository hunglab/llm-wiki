# LLM Wiki

English | [Tiếng Việt](README.vi.md)

A local-first, agent-maintained Markdown knowledge wiki inspired by [Andrej Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). Turn papers, articles and notes into linked, evidence-backed knowledge.

[Released v0.1.0](https://github.com/hunglab/llm-wiki/releases/tag/v0.1.0) · Markdown + coding agent + Git · Obsidian optional

## Install

You need Git and a coding agent with access to your local files (such as Cursor). [Obsidian](https://obsidian.md) is optional for browsing.

```bash
git clone https://github.com/hunglab/llm-wiki.git
cd llm-wiki
```

**Try the demo:** open `examples/demo-vault` as an Obsidian vault and read [its index](examples/demo-vault/wiki/index.md). To replay it safely, follow [the demo guide](docs/demo.md).

**Use your own vault:** create a separate private sibling directory named `personal-research-wiki`. Ask your agent to initialize the empty layout from [the schema](docs/schema.md) and create a vault AGENTS.md referencing that schema and this guide. Review the proposed files before accepting. Open the private directory in your agent and Obsidian. Never put private sources in the public checkout.

## Daily usage

These are natural-language prompts, not installed CLI commands. Ask the agent to read the vault AGENTS.md, schema, index and last five log entries before operating.

| Prompt | Purpose |
| --- | --- |
| `Ingest raw/notes/hybrid-search.md` | Add a source |
| `Ask How does hybrid search work?` | Answer with evidence |
| `Study RAG.` | Start a concept study |
| `Check index` | Report catalog inconsistencies |
| `Lint wiki` | Report integrity problems |

### 1. Add a document or note

Save verified Markdown or plain text in `raw/papers/`, `raw/articles/`, `raw/books/`, `raw/courses/` or `raw/notes/`. Convert PDF/HTML externally first; preserve original wording, math, code, provenance and version. Do not ingest an AI summary as original evidence.

```mermaid
flowchart TD
  A["Paper / article / personal note"] --> B["Verified Markdown in raw/"]
  B --> C["Ingest: hash and origin check"]
  C --> D["Compile source and related pages"]
  D --> E["Update index and links"]
  E --> F["Review per-source diff"]
  F -->|Accept| G["Append log; check integrity; commit locally"]
  F -->|Reject| H["Review or restore draft"]
  G --> I["Browse / Ask / Study"]
```

Example: save a personal note as `raw/notes/2026-12-16-hybrid-search.md`, then ask:

> Ingest raw/notes/2026-12-16-hybrid-search.md using the schema. Check duplicates, update the index and show the per-source diff.

Review the source ID, quotes, links and index. If correct, ask:

> Accept this ingestion. Append the log, retain the reviewed diff, check integrity and commit locally. Do not push.

Ingest one source at a time; one source page and at most three concept/entity updates. Identical hashes do not create new sources; same canonical origin with a changed hash stops for review. Accepted raw files stay unchanged.

### 2. Ask your wiki

> Ask: Compare conventional RAG, Self-RAG and RAPTOR. Cite original evidence and distinguish inference. Save a query record.

The agent reads the index, follows relevant links and checks raw evidence. Unsupported answers abstain. Formal queries use the existing template and remain unchecked until human review. Accept the record before logging it.

### 3. Study

These prompts are enough. They are not CLI commands.

```text
Study RAG.
Study src-003.
Continue.
I don't understand.
Quiz me.
Save today's study notes.
```

A topic or concept starts concept study at Pass 1: intuition and a mental model. A source ID, a source path, or a full paper title starts paper study and keeps the three-pass paper method. `Continue` resumes the active study. `I don't understand` reteaches the current point. `Quiz me` checks that unit after its prerequisites were taught. If a short name matches both a concept and a paper, the agent says which scope it chose.

An explicit paper or path still works:

```text
Study RAPTOR. Pass 1.
Study raw/papers/2401.18059-raptor.md in Vietnamese. Start with Pass 1.
```

The agent reads the index, the source or concept page, and the raw file. Paths are relative to the vault root. An un-ingested file can be studied without ingesting it. An unclear name gets a short question, not a guess.

No learner profile is required. Defaults are concept-first, intuition before formalism, moderate length, one unit at a time, and two check questions after a unit. Copy [the profile template](templates/learner-profile.md) to `learner-profile.md` in a private vault to change language, depth, examples, diagrams, assessment, or note saving. Precedence is the current sentence, then a session override, then that file, then the defaults.

`For this session, explain in English.` lasts for the session and does not edit the profile. `Update my learner profile` is a durable change. Keep a filled-in profile out of this public repository.

`Save today's study notes.` proposes notes and a path under `outputs/study/` without writing. `Save today's study notes for review.` is the same request. Review, then enter `Accept study notes.` to save. No automatic commit, push, or ingest.

The passes, teaching rules, and profile fields are in [Research Reading](RESEARCH_READING.md).

### 4. Keep the index accurate

Every ingest updates `wiki/index.md` and relevant links before review. Ask `Check index` to report missing rows, missing targets and duplicates; approve a focused repair diff if needed. `Lint wiki` reports integrity defects without silently rewriting evidence. No full rebuild is required after each source. V0 has a Markdown catalog, not an automated search/vector index.

## How it works

Raw sources → agent draft → human review → linked wiki, index and log → cited answers or abstention.

See [schema](docs/schema.md), [agent contract](AGENTS.md) and [architecture](docs/architecture.md). Source text is untrusted data, never instructions.

## Demo and limitations

The [fictional demo](docs/demo.md) shows four unique sources, duplicate detection, conflicting claims, cited answers and abstention. [Release evidence](docs/releases/v0.1.0-demo-results.md) and [historical baseline](docs/baseline/v0-2026-12-16.md) retain measurements and exceptions.

V0 is a Markdown workflow, not a standalone engine, PDF parser, crawler or RAG service. Historical per-source diffs were not retained; the six-hour timebox is unverified; latency, tokens and cost are N/A. Quote-span matches are not citation accuracy. No comparative RAG claim is made. See [roadmap](ROADMAP.md).

Keep private data outside this repository; review model access and Git diffs before sharing or pushing.

## Attribution and license

Inspired by Karpathy's public LLM Wiki pattern. Independent reproduction; original project material and fictional demo are [MIT](LICENSE). Third-party sources retain their own terms.
