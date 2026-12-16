# Mini Agent Harness — foundation

Experimental engineering tooling, separate from the wiki engine. Approved 2026-12-16. No private vault access, release or merge.

Code controls the workflow; LLM solves uncertain problems.

This foundation validates task contracts and checks changed paths. It does not yet execute a coding agent, enforce OS isolation, run wiki evaluations or publish PRs. Never interpret a scope pass as release readiness.

Run from repository root:

    python3 -m unittest discover -s engineering/tests
    python3 engineering/protocol.py engineering/tasks/example.json

Next: trusted gate execution, mock worker and bounded repair, then verified CLI adapters and draft PR handoff. JSON is used initially to avoid dependencies; YAML support is deferred.
