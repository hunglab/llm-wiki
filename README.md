# LLM Wiki

A local-first, agent-maintained knowledge wiki evolving into a reliable, measurable agent memory system. Inspired by [Andrej Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).

**Status: pre-V0 foundation.** No custom engine, benchmark results or release yet.

## Start here

Clone this repository, open `examples/demo-vault` in Obsidian, and use a coding agent with the [agent contract](AGENTS.md). Follow the [implementation plan](IMPLEMENTATION_PLAN.md). Keep personal data in a separate local/private vault; never copy it into this repository.

## Design

Immutable sources → agent compilation → reviewed Markdown patches → linked wiki → evidence-backed queries. Ingest, query and lint are the baseline operations. Future components must justify their cost against the baseline.

The V0 contract is [docs/schema.md](docs/schema.md). See [roadmap](ROADMAP.md), [architecture](docs/architecture.md), [research plan](docs/research/research-plan.md), and [changelog](CHANGELOG.md).

MIT license covers original project material, not third-party sources.
