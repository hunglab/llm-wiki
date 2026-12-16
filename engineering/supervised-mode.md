# Supervised local execution

Proposal only. This mode is not implemented and must not be enabled until the owner accepts the trust model below.

Unattended Cursor execution and autonomous publishing stay blocked. The disposable sandbox probe has not shown that writes outside the workspace, reviewer writes, and synthetic reads are denied. A worktree is not that boundary. This proposal does not add a VM, a container platform, or any other isolation system.

## Checkpoint

1. A person starts the run from the terminal and confirms the task digest before the worker starts.
2. The worker and the read-only reviewer run only inside that confirmed task. The harness still refuses protected paths, private vault paths, and credential environment variables.
3. The run stops before `git push`. It prints the head SHA, the base SHA, the diff, and every gate.
4. A second confirmation from the same person is required before a draft pull request. That confirmation names the exact head SHA and the exact base SHA. A mismatch cancels the push.
5. The draft is still the only GitHub write. Merge and release tags stay manual.

## What would still have to be true

The publication checkpoint does not make an unverified sandbox safe. `--publish` remains refused until an empirical probe records an allowed workspace write and denials bound to the outside write, the reviewer write, and the synthetic read. Config, a sandbox flag, and a missing file are not those denials.

GitHub approval still has to be an allowlisted actor authorizing that exact task digest. The push URL, `origin/main`, and the created draft still have to match the allowlisted repository and those SHAs.

## Not in this proposal

No new subscription, paid API, global Cursor setting, or private vault access. No automatic merge. No claim that a structural wiki check is an evaluation result.
