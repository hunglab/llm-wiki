# Mini Agent Harness v0.1

Experimental prototype, separate from the wiki engine. It is not a production-ready autonomous or supervised harness. Code controls the workflow. The model edits and reviews. A person owns approval, publishing policy, and merges. Automated publication is disabled.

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
python3 -m engineering sandbox-check
python3 -m engineering run path/to/task.json --supervised
python3 -m engineering run path/to/task.json --supervised --publish
```

`run` uses `cursor-agent`. It does not call an executable named `agent`. Unattended `run` is refused. `--supervised` is a terminal session: the owner sees the objective, allowed paths, base SHA, execution budget, and security limitations, then types the exact task digest. A missing confirmation or a non-interactive session is refused. The attempt budget stays at most three. Publishing is off unless `--publish` is present. `--no-publish` forces it off. Automated publication stays disabled: approval semantics, remote verification, and execution isolation are unresolved prerequisites for any future automated publisher. `--publish` still stops before `git push` and asks for the exact head SHA and the exact base SHA on a second line. A mismatch cancels the push. Do not use `--publish` while isolation is unverified.

The worker runs in a new Git worktree at `base_sha` on `harness/<id>`. The reviewer is a second process with `--mode ask`, `--sandbox enabled`, and no `--resume`. A local task can reach `checked` after implementation and review. The worktree is removed. A successful no-publish run keeps `harness/<id>` and writes a gitignored package at `engineering/reports/<id>-<head>.json` with the task digest, both SHAs, the diff, the gates, the reviewer verdict, the elapsed time, the attempt count, and the security limitations. Review that branch and package before doing anything else. The same task id cannot run again until the retained branch is deleted by hand. Publishing requires an authenticated approval (`github_issue`, `github_pr`, or `task_commit` on `origin/main`), a required gate manifest, empirical sandbox observations, and an allowlisted remote `hunglab/llm-wiki`. The harness commits only allowed paths, pushes only `harness/WIKI-*`, and opens a draft with `gh pr create --repo hunglab/llm-wiki --draft`. The run is `passed` only when the named `unit` check is `SUCCESS` on that exact head SHA. An empty check list or a still-running check leaves the state `published_unverified`.

## Gate statuses

`PASS`, `FAIL`, `NOT_IMPLEMENTED`, `NOT_APPLICABLE`, and `PENDING`. A gate that did not run is `NOT_APPLICABLE`. Pending, skipped, missing, or unnamed CI is never reported as `PASS`. `wiki_integrity` checks changed wiki pages for frontmatter, duplicate ids, links that stay inside the worktree, fixture edits, and private-vault markers. A pass is a structural check. It is not an evaluation result and it does not score answers. `harness_unit` runs the controller test suite, not files from the worker worktree.

Live `run` does not start Cursor unless `cursor-agent about` shows a logged-in user. A supervised run that reaches `checked` reports `execution: supervised` and `sandbox_enforcement` as `NOT_IMPLEMENTED` unless empirical evidence was supplied. That state is not an isolated run, and an unverified sandbox is not treated as safe. `execution: isolated` is used only when the empirical probe passed. `execution: blocked` is a refusal. `state: checked` means verification finished and nothing was pushed. `--publish` runs `sandbox-check` first and refuses to publish unless that probe returns `PASS` and `gh auth status` succeeds. Preflight reads `~/.cursor/cli-config.json` and does not edit it. `sandbox.mode: enabled` and the `--sandbox enabled` argument are not enforcement evidence. A missing write is not a denial. Denial counts only when the tool operation that named the path records a denial. Until that probe passes, `sandbox_enforcement` stays `NOT_IMPLEMENTED` or `FAIL`.

Publishing also checks the fetch URL and the push URL, `origin/main` against the task base SHA, the pushed ref against the exact head SHA, and the draft pull request's head and base. GitHub approval counts only when `hunglab` authorizes that exact task digest.

`engineering/supervised-mode.md` is the enabled owner checkpoint. Unattended execution stays disabled. A confirmed digest does not authorize a push, and it does not replace GitHub approval or the sandbox probe.

## What this does not prove

- A worktree, a Git fingerprint, or a sandbox flag is not an OS boundary.
- Unit tests do not prove wiki content.
- Reviewer JSON is validated, not trusted as a merge.
- Controller drift is reported and is not automatically reverted.
- Raw model transcripts are not written into reports or pull requests.
- Local JSON approval fields are not authenticated provenance.
- Approval semantics, remote verification, and execution isolation are unresolved. They are prerequisites for any future automated publishing. A checked no-publish run is not an isolated run, and it is not a live pilot.
