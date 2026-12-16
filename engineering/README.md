# Mini Agent Harness v0.1

Experimental workflow runner, separate from the wiki engine. Code controls the workflow. The model edits and reviews. A person owns approval, publishing policy, and merges.

No Grok execution, paid API client, extra subscription, automatic merge, or release tag. The private research wiki is out of scope. Git worktrees are not a security sandbox.

## Task file

JSON only. Required fields:

- `id`: `WIKI-` plus digits
- `objective`: one line
- `base_sha`: full 40-character commit that exists in this clone
- `approval`: `approver`, `approved_at` (`YYYY-MM-DDTHH:MM:SSZ`), `decision` (`approved`), `statement`
- `acceptance`: one to ten items with `id` (`AC-` plus digits), `statement`, and `check`
- `scope.allowed`: repo-relative paths that do not overlap protected paths
- `timeout_seconds`: 1 through 1800, per worker or reviewer process
- `max_attempts`: 1 through 3

Acceptance checks:

| Check | Who decides |
| --- | --- |
| `diff_nonempty` | the harness, from `git diff` |
| `tests` | the harness, from `python3 -m unittest discover -s engineering/tests` |
| `reviewer` | a separate Cursor process; the harness only accepts a strict JSON verdict |

Protected paths: `engineering/`, `.github/`, `docs/schema.md`, `examples/fixtures/`, `AGENTS.md`, `IMPLEMENTATION_PLAN.md`.

`engineering/tasks/example.json` is a schema fixture. It is not a pilot.

## Commands

From the repository root:

```bash
python3 engineering/protocol.py engineering/tasks/example.json
python3 -m unittest discover -s engineering/tests -v
python3 -m engineering preflight
python3 -m engineering run path/to/task.json
python3 -m engineering run path/to/task.json --no-publish
```

`run` uses `cursor-agent`. It does not call an executable named `agent`.

The worker runs in a new Git worktree at `base_sha` on `harness/<id>`. The reviewer is a second process with `--mode ask`, `--sandbox enabled`, and no `--resume`. The harness commits only allowed paths, pushes only `harness/WIKI-*`, and opens a draft with `gh pr create --draft`. CI comes from `gh pr view`. An empty check list is `NOT_APPLICABLE`. A check that is still running is `PENDING`, and the run state is `published_unverified` rather than `passed`.

## Gate statuses

`PASS`, `FAIL`, `NOT_IMPLEMENTED`, `NOT_APPLICABLE`, and `PENDING`. A gate that did not run is `NOT_APPLICABLE`. Pending or missing CI is never reported as `PASS`.

Live `run` does not start Cursor unless `cursor-agent about` shows a logged-in user. Live publishing stays off unless preflight reports both `sandbox_enforcement: PASS` and `gh_auth: PASS`. Preflight reads `~/.cursor/cli-config.json`. When `sandbox.mode` is `disabled`, the harness still passes `--sandbox enabled` and reports `sandbox_enforcement` as `NOT_IMPLEMENTED` until that override is empirically verified.

## What this does not prove

- A worktree or a sandbox flag is not an OS boundary.
- Unit tests do not prove wiki content.
- Reviewer JSON is validated, not trusted as a merge.
- Controller drift is reported and is not automatically reverted.
- Raw model transcripts are not written into reports or pull requests.
