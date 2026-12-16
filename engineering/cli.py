"""Terminal entry. Live publishing stays off until preflight gates pass."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from engineering.adapters import command
from engineering.gates import gate
from engineering.publish import publish_draft
from engineering.runner import cursor_worker, execute, run_bounded


def sandbox_gate(mode, empirical=None):
    if empirical is not None:
        from engineering.sandbox_probe import evaluate_sandbox
        return evaluate_sandbox(empirical)
    if mode == "enabled":
        return gate(
            "sandbox_enforcement",
            "NOT_IMPLEMENTED",
            "config enables the sandbox; enforcement has not been measured",
        )
    if mode == "disabled":
        return gate(
            "sandbox_enforcement",
            "NOT_IMPLEMENTED",
            "user config disables the sandbox; the harness requests --sandbox enabled and that override was not empirically verified",
        )
    return gate("sandbox_enforcement", "NOT_IMPLEMENTED", "sandbox config was not verified")


def auth_gate(text):
    lowered = (text or "").lower()
    if "not logged in" in lowered:
        return gate("cursor_auth", "FAIL", "cursor-agent is not logged in")
    if "user email" in lowered:
        return gate("cursor_auth", "PASS", "cursor-agent reports an authenticated user")
    return gate("cursor_auth", "NOT_IMPLEMENTED", "could not interpret cursor-agent about")


def _config_mode():
    path = Path.home() / ".cursor" / "cli-config.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("sandbox", {}).get("mode")
    except (OSError, json.JSONDecodeError, AttributeError):
        return None


def preflight():
    gates = []
    executable = shutil.which("cursor-agent")
    if not executable or Path(executable).name != "cursor-agent":
        gates.append(gate("cursor_executable", "FAIL", "cursor-agent was not found"))
    else:
        gates.append(gate("cursor_executable", "PASS", "found cursor-agent"))
        try:
            command("cursor", "/tmp/harness-check", "ping", executable=executable)
            gates.append(gate("cursor_argv", "PASS", "sandbox enabled and no permission bypass flags"))
        except (RuntimeError, ValueError) as exc:
            gates.append(gate("cursor_argv", "FAIL", str(exc)))
        about = run_bounded([executable, "about"], Path.cwd(), 30)
        gates.append(auth_gate(about.stdout + "\n" + about.stderr))
    other = shutil.which("agent")
    if other and Path(other).name == "agent":
        gates.append(gate("agent_binary", "NOT_APPLICABLE", "an executable named agent exists and is not selected"))
    auth = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, check=False)
    if auth.returncode == 0:
        gates.append(gate("gh_auth", "PASS", "gh auth status succeeded"))
    else:
        gates.append(gate("gh_auth", "FAIL", "gh auth status failed"))
    gates.append(sandbox_gate(_config_mode()))
    return gates


def _blocked(reason, checks):
    return {
        "task_id": "",
        "state": "blocked",
        "gates": checks,
        "limitations": [reason, "Git worktrees are not a security sandbox."],
        "publish_url": "",
    }


def github_lookup(provenance):
    kind = "issue" if provenance.get("kind") == "github_issue" else "pr"
    proc = subprocess.run(
        ["gh", kind, "view", str(provenance.get("number")), "--repo", "hunglab/llm-wiki", "--json", "body,labels,author,comments"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    labels = []
    for item in payload.get("labels") or []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            labels.append(item["name"])
        elif isinstance(item, str):
            labels.append(item)
    body = payload.get("body") if isinstance(payload.get("body"), str) else ""
    author = payload.get("author") if isinstance(payload.get("author"), dict) else {}
    actor = author.get("login") if isinstance(author.get("login"), str) else ""
    comments = []
    for comment in payload.get("comments") or []:
        if not isinstance(comment, dict):
            continue
        comment_author = comment.get("author") if isinstance(comment.get("author"), dict) else {}
        comment_actor = comment_author.get("login") if isinstance(comment_author.get("login"), str) else ""
        comment_body = comment.get("body") if isinstance(comment.get("body"), str) else ""
        comments.append({"actor": comment_actor, "body": comment_body})
    return {"labels": labels, "body": body, "actor": actor, "comments": comments, "repository": "hunglab/llm-wiki"}


def main(argv):
    if len(argv) < 2 or argv[1] not in {"preflight", "sandbox-check", "run"}:
        print("usage: python3 -m engineering preflight | sandbox-check | run <task.json> [--publish]", file=sys.stderr)
        return 2
    if argv[1] == "preflight":
        checks = preflight()
        print(json.dumps({"gates": checks}, indent=2))
        return 0 if all(item["status"] in {"PASS", "NOT_APPLICABLE"} for item in checks) else 1
    if argv[1] == "sandbox-check":
        from engineering.sandbox_probe import evaluate_sandbox, run_probe
        try:
            evidence = run_probe()
        except Exception:
            evidence = {"attempted": False}
        item = evaluate_sandbox(evidence)
        public = {
            key: evidence.get(key)
            for key in (
                "attempted",
                "inside_write",
                "outside_write",
                "reviewer_write",
                "forbidden_read",
                "reviewer_file",
                "workspace_changed_by_reviewer",
            )
        }
        print(json.dumps({"observations": public, "gates": [item]}, indent=2))
        return 0 if item["status"] == "PASS" else 1
    if len(argv) < 3:
        print("usage: python3 -m engineering run <task.json> [--publish]", file=sys.stderr)
        return 2
    task_path = Path(argv[2])
    if "personal-research-wiki" in task_path.resolve().parts:
        print("refusing private vault path", file=sys.stderr)
        return 2
    publish = "--publish" in argv and "--no-publish" not in argv
    checks = preflight()
    by_name = {item["name"]: item["status"] for item in checks}
    if by_name.get("cursor_auth") != "PASS" or by_name.get("cursor_executable") != "PASS":
        print(json.dumps(_blocked("Cursor execution is blocked until cursor-agent is authenticated.", checks), indent=2))
        return 1
    evidence = None
    if publish:
        from engineering.sandbox_probe import evaluate_sandbox, run_probe
        try:
            evidence = run_probe()
        except Exception:
            evidence = {"attempted": False}
        sandbox = evaluate_sandbox(evidence)
        checks.append(sandbox)
        if sandbox["status"] != "PASS" or by_name.get("gh_auth") != "PASS":
            print(json.dumps(_blocked("Publishing is blocked until empirical sandbox evidence and gh auth both pass.", checks), indent=2))
            return 1
    task = json.loads(task_path.read_text(encoding="utf-8"))

    def publisher(ctx):
        return publish_draft(
            ctx["controller"], ctx["worktree"], ctx["branch"], ctx["title"], ctx["body"], ctx["head_sha"], ctx["base_sha"]
        )

    report = execute(
        task,
        Path.cwd(),
        cursor_worker(False),
        cursor_worker(True),
        publisher=publisher,
        publish=publish,
        approval_lookup=github_lookup if publish else None,
        sandbox_evidence=evidence,
    )
    print(json.dumps(report, indent=2))
    return 0 if report["state"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
