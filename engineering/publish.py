"""Draft pull request handoff. Merge is not a command this module can build."""
import json
import re
import subprocess

from engineering.gates import interpret_checks
from engineering.redact import redact

ALLOWED_REPO = "hunglab/llm-wiki"
ALLOWED_REMOTES = {
    "https://github.com/hunglab/llm-wiki.git",
    "https://github.com/hunglab/llm-wiki",
    "git@github.com:hunglab/llm-wiki.git",
    "ssh://git@github.com/hunglab/llm-wiki.git",
}


def remote_allowed(url):
    return (url or "").strip().rstrip("/") in {item.rstrip("/") for item in ALLOWED_REMOTES}


def draft_command(head, title, body, base="main"):
    if base != "main" or not re.fullmatch(r"harness/WIKI-[0-9]+", head or ""):
        raise RuntimeError("Refusing protected branch")
    if not isinstance(title, str) or not title.strip() or "\n" in title or len(title) > 120:
        raise RuntimeError("Invalid pull request title")
    if not isinstance(body, str) or not body.strip():
        raise RuntimeError("Invalid pull request body")
    if redact(body) != body or redact(title) != title:
        raise RuntimeError("Refusing to publish sensitive text")
    command = [
        "gh", "pr", "create", "--repo", ALLOWED_REPO, "--draft", "--base", base,
        "--head", head, "--title", title, "--body", body,
    ]
    if "--draft" not in command or "--repo" not in command or "merge" in command or "--force" in command:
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


def _failed(evidence, ci_status="NOT_APPLICABLE", pushed=False):
    return {
        "ok": False,
        "url": "",
        "is_draft": False,
        "ci_status": ci_status,
        "ci_evidence": evidence,
        "pushed": pushed,
    }


def verify_identity(controller, worktree, head_sha, base_sha, runner=None):
    fetch = _run(["git", "remote", "get-url", "origin"], controller, runner)
    if fetch.returncode != 0 or not remote_allowed(fetch.stdout.strip()):
        return "origin fetch URL is not hunglab/llm-wiki"
    push = _run(["git", "remote", "get-url", "--push", "origin"], controller, runner)
    if push.returncode != 0 or not remote_allowed(push.stdout.strip()):
        return "origin push URL is not hunglab/llm-wiki"
    viewed = _run(["gh", "repo", "view", ALLOWED_REPO, "--json", "nameWithOwner"], controller, runner)
    if viewed.returncode != 0:
        return "could not confirm the allowlisted repository"
    try:
        payload = json.loads(viewed.stdout)
    except json.JSONDecodeError:
        return "repository identity JSON was invalid"
    if payload.get("nameWithOwner") != ALLOWED_REPO:
        return "gh repository is not hunglab/llm-wiki"
    head = _run(["git", "rev-parse", "HEAD"], worktree, runner)
    if head.returncode != 0 or head.stdout.strip() != head_sha:
        return "worktree HEAD does not match the commit to publish"
    base = _run(["git", "rev-parse", "origin/main"], controller, runner)
    if base.returncode != 0 or base.stdout.strip() != base_sha:
        return "origin/main does not match the expected base SHA"
    return ""


def _remote_sha(stdout, ref):
    for line in (stdout or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == ref and re.fullmatch(r"[0-9a-f]{40}", parts[0]):
            return parts[0]
    return ""


def publish_draft(controller, worktree, branch, title, body, head_sha, base_sha, runner=None):
    """Push the task branch and open a draft PR. Returns gate inputs, never a merge."""
    if not isinstance(head_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        return _failed("published head SHA is missing", "NOT_IMPLEMENTED")
    if not isinstance(base_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", base_sha):
        return _failed("expected base SHA is missing", "NOT_IMPLEMENTED")
    identity = verify_identity(controller, worktree, head_sha, base_sha, runner)
    if identity:
        return _failed(identity)
    auth = _run(["gh", "auth", "status"], controller, runner)
    if auth.returncode != 0:
        return _failed("gh auth status failed")
    pushed = _run(push_command(branch), worktree, runner)
    if pushed.returncode != 0:
        return _failed("git push failed")
    ref = "refs/heads/" + branch
    listed = _run(["git", "ls-remote", "origin", ref], worktree, runner)
    if listed.returncode != 0 or _remote_sha(listed.stdout, ref) != head_sha:
        return _failed("pushed ref does not match the exact head SHA", "FAIL", True)
    created = _run(draft_command(branch, title, body), controller, runner)
    if created.returncode != 0:
        return _failed("draft pull request was not created", pushed=True)
    view_cmd = [
        "gh", "pr", "view", branch, "--repo", ALLOWED_REPO, "--json",
        "url,isDraft,headRefOid,baseRefName,baseRefOid,headRepositoryOwner,headRepository",
    ]
    viewed = _run(view_cmd, controller, runner)
    if viewed.returncode != 0:
        return _failed("could not read the pull request back", "NOT_IMPLEMENTED", True)
    try:
        payload = json.loads(viewed.stdout)
    except json.JSONDecodeError:
        return _failed("pull request JSON was invalid", "NOT_IMPLEMENTED", True)
    url = payload.get("url") if isinstance(payload.get("url"), str) else ""
    owner = payload.get("headRepositoryOwner", {})
    repo = payload.get("headRepository", {})
    owner_login = owner.get("login") if isinstance(owner, dict) else ""
    repo_name = repo.get("name") if isinstance(repo, dict) else ""
    identity_ok = (
        payload.get("isDraft") is True
        and url.startswith("https://github.com/hunglab/llm-wiki/")
        and payload.get("headRefOid") == head_sha
        and payload.get("baseRefName") == "main"
        and payload.get("baseRefOid") == base_sha
        and owner_login == "hunglab"
        and repo_name == "llm-wiki"
    )
    if not identity_ok:
        return _failed("created pull request does not match the allowlisted head and base", "FAIL", True)
    checks = _run(["gh", "api", "repos/" + ALLOWED_REPO + "/commits/" + head_sha + "/check-runs"], controller, runner)
    if checks.returncode != 0:
        return {
            "ok": True,
            "url": url,
            "is_draft": True,
            "ci_status": "NOT_IMPLEMENTED",
            "ci_evidence": "could not read check runs for the published head",
            "pushed": True,
        }
    try:
        rollup = json.loads(checks.stdout).get("check_runs")
    except json.JSONDecodeError:
        return {
            "ok": True,
            "url": url,
            "is_draft": True,
            "ci_status": "NOT_IMPLEMENTED",
            "ci_evidence": "check run JSON was invalid",
            "pushed": True,
        }
    ci_status, ci_evidence = interpret_checks(rollup, "unit", head_sha)
    return {
        "ok": True,
        "url": url,
        "is_draft": True,
        "ci_status": ci_status,
        "ci_evidence": ci_evidence,
        "pushed": True,
    }
