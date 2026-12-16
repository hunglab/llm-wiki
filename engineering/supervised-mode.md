# Supervised local execution

Enabled. Unattended execution is disabled.

1. A person starts the run from the terminal. The harness shows the objective, allowed paths, base SHA, execution budget, and security limitations. The person types the exact task digest before the worker starts. A missing confirmation or a non-interactive session is refused.
2. The worker and the read-only reviewer run only inside that confirmed task. The harness still refuses protected paths, private vault paths, and credential environment variables. The attempt budget remains at most three.
3. The run stops before `git push`. It prints the head SHA, the base SHA, the diff, and every gate. `state: checked` with `execution: supervised` means verification finished and nothing was pushed. An unverified sandbox is not isolated and is not safe.
4. `--publish` asks for a second confirmation naming the exact head SHA and the exact base SHA. A mismatch cancels the push. `execution: isolated` is reported only when the empirical sandbox probe passed.
5. The draft is still the only GitHub write. Merge and release tags stay manual. Local confirmation does not replace an allowlisted GitHub approval of that exact task digest.

## What still has to be true

The publication checkpoint does not make an unverified sandbox safe. `--publish` remains refused until an empirical probe records an allowed workspace write and denials bound to the outside write, the reviewer write, and the synthetic read. Config, a sandbox flag, and a missing file are not those denials.

GitHub approval still has to be an allowlisted actor authorizing that exact task digest. The push URL, `origin/main`, and the created draft still have to match the allowlisted repository and those SHAs.

## Not in this mode

No new subscription, paid API, global Cursor setting, or private vault access. No automatic merge. No claim that a structural wiki check is an evaluation result.
