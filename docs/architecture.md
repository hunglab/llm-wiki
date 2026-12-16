# Architecture

V0: immutable raw sources → coding agent → proposed Markdown patches → human review → linked wiki/index/log → cited answers. Markdown is canonical; indexes are derived. Obsidian is the reader, Git records history. Source text is untrusted. Keep source IDs and evidence locators; preserve conflicting claims.

Public repository contains reusable instructions and the synthetic demo in `examples/demo-vault`. Personal vault is a separate checkout. Future compiler, validation, retrieval and MCP layers are proposals, not implemented components. Notion is the project management layer, not the canonical code store.
