# Supervised local execution

Experimental prototype. This is not a production-ready autonomous or supervised harness.

Enabled for a local, confirmed run. Unattended execution is disabled. Automated publication is disabled.

1. A person starts the run from the terminal. The harness shows the objective, allowed paths, base SHA, execution budget, and security limitations. The person types the exact task digest before the worker starts. A missing confirmation or a non-interactive session is refused.
2. The worker and the read-only reviewer run only inside that confirmed task. The harness still refuses protected paths, private vault paths, and credential environment variables. The attempt budget remains at most three.
3. A successful run with publishing off stops before `git push`. It keeps the local branch `harness/<id>` and writes `engineering/reports/<id>-<head>.json`. That directory is gitignored. The package holds the task digest, base SHA, head SHA, diff, gate results, reviewer verdict, elapsed time, attempt count, and security limitations. `state: checked` with `execution: supervised` means local verification finished and nothing was pushed. An unverified sandbox is not isolated and is not safe. The worktree directory is removed. The branch remains so it can be reviewed. A later run of the same task id is refused until that branch is removed by hand.
4. Review the retained branch and the package locally. Compare `git diff <base> <head>` with the package. Publishing is a separate manual decision. This prototype does not push, open a pull request, merge, or create a release tag on this path.
5. `--publish` remains a gated command, not an automated publisher. It still asks for a second confirmation naming the exact head SHA and the exact base SHA, and a mismatch cancels the push. Do not use it while execution isolation is unverified. `execution: isolated` is reported only when the empirical sandbox probe passed.

## Manual review and publication handoff

After `python3 -m engineering run <task.json> --supervised` reaches `checked`:

1. Read the retained branch named in the handoff. It points at the head SHA.
2. Read the review package path printed with that handoff. Confirm the digest, both SHAs, the diff, the gates, the reviewer verdict, the elapsed time, the attempt count, and the security limitations.
3. Decide whether the diff is acceptable. The harness has not published it.
4. Leave the branch in place until that review is finished. Removing it is what allows the same task id to run again.

Automated publication stays off. These three items are unresolved and are prerequisites for any future automated publishing:

- Approval semantics. A local JSON approval is not authenticated provenance, and this prototype does not settle what a future publisher may treat as approval.
- Remote verification. This prototype does not treat a remote check as authority to publish.
- Execution isolation. The sandbox has not been shown to hold. A checked no-publish run is supervised, not isolated. The live Cursor pilot stays blocked until that measurement exists.

Local confirmation does not replace an allowlisted GitHub approval of that exact task digest. Merge and release tags stay manual.

## What still has to be true

The publication checkpoint does not make an unverified sandbox safe. `--publish` remains refused until an empirical probe records an allowed workspace write and denials bound to the outside write, the reviewer write, and the synthetic read. Config, a sandbox flag, and a missing file are not those denials.

GitHub approval still has to be an allowlisted actor authorizing that exact task digest. The push URL, `origin/main`, and the created draft still have to match the allowlisted repository and those SHAs.

## Not in this mode

No new subscription, paid API, global Cursor setting, or private vault access. No automatic merge. No claim that a structural wiki check is an evaluation result.
