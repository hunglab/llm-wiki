"""Draft pull request handoff. Merge is not a command this module can build."""
import json
import re
import subprocess

from engineering.gates import interpret_checks
from engineering.redact import redact


def draft_command(head, title, body, base="main"):
    if base != "main" or not re.fullmatch(r"harness/WIKI-[0-9]+", head or ""):
        raise RuntimeError("Refusing protected branch")
    if not isinstance(title, str) or not title.strip() or "\n" in title or len(title) > 120:
        raise RuntimeError("Invalid pull request title")
    if not isinstance(body, str) or not body.strip():
        raise RuntimeError("Invalid pull request body")
    if redact(body) != body or redact(title) != title:
        raise RuntimeError("Refusing to publish sensitive text")
    command = ["gh", "pr", "create", "--draft", "--base", base, "--head", head, "--title", title, "--body", body]
    if "--draft" not in command or "merge" in command or "--force" in command:
        raise RuntimeError("Refusing non-draft publish")
    return command


def push_command(branch):
    if not re.fullmatch(r"harness/WIKI-[0-9]+", branch or ""):
        raise RuntimeError("Refusing push to protected branch")
    command = ["git", "push", "-u", "origin", branch]
    if "--force" in command or "-f" in command:
        raise RuntimeError("Refusing force push")
    return command


def _run(command, cwd, runner):
    if runner is None:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, env=_env(), check=False)
    return runner(command, cwd)


def _env():
    import os
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GH_PROMPT_DISABLED"] = "1"
    return env


def publish_draft(controller, worktree, branch, title, body, runner=None):
    """Push the task branch and open a draft PR. Returns gate inputs, never a merge."""
    failed = {"ok": False, "url": "", "is_draft": False, "ci_status": "NOT_APPLICABLE", "ci_evidence": "", "pushed": False}
    auth = _run(["gh", "auth", "status"], controller, runner)
    if auth.returncode != 0:
        failed["ci_evidence"] = "gh auth status failed"
        return failed
    pushed = _run(push_command(branch), worktree, runner)
    if pushed.returncode != 0:
        failed["ci_evidence"] = "git push failed"
        return failed
    failed["pushed"] = True
    created = _run(draft_command(branch, title, body), controller, runner)
    if created.returncode != 0:
        failed["ci_evidence"] = "draft pull request was not created"
        return failed
    viewed = _run(["gh", "pr", "view", branch, "--json", "url,isDraft,statusCheckRollup,state"], controller, runner)
    if viewed.returncode != 0:
        failed["ci_status"] = "NOT_IMPLEMENTED"
        failed["ci_evidence"] = "could not read the pull request back"
        return failed
    try:
        payload = json.loads(viewed.stdout)
    except json.JSONDecodeError:
        failed["ci_status"] = "NOT_IMPLEMENTED"
        failed["ci_evidence"] = "pull request JSON was invalid"
        return failed
    is_draft = payload.get("isDraft") is True
    url = payload.get("url") if isinstance(payload.get("url"), str) else ""
    ci_status, ci_evidence = interpret_checks(payload.get("statusCheckRollup"))
    return {
        "ok": is_draft and url.startswith("https://"),
        "url": url if url.startswith("https://") else "",
        "is_draft": is_draft,
        "ci_status": ci_status,
        "ci_evidence": ci_evidence,
        "pushed": True,
    }
