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


def sandbox_gate(mode):
    if mode == "enabled":
        return gate("sandbox_enforcement", "PASS", "user config enables the sandbox")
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


def main(argv):
    if len(argv) < 2 or argv[1] not in {"preflight", "run"}:
        print("usage: python3 -m engineering preflight | run <task.json> [--no-publish]", file=sys.stderr)
        return 2
    if argv[1] == "preflight":
        checks = preflight()
        print(json.dumps({"gates": checks}, indent=2))
        return 0 if all(item["status"] in {"PASS", "NOT_APPLICABLE"} for item in checks) else 1
    if len(argv) < 3:
        print("usage: python3 -m engineering run <task.json> [--no-publish]", file=sys.stderr)
        return 2
    task_path = Path(argv[2])
    if "personal-research-wiki" in task_path.resolve().parts:
        print("refusing private vault path", file=sys.stderr)
        return 2
    publish = "--no-publish" not in argv
    checks = preflight()
    by_name = {item["name"]: item["status"] for item in checks}
    if by_name.get("cursor_auth") != "PASS" or by_name.get("cursor_executable") != "PASS":
        print(json.dumps(_blocked("Cursor execution is blocked until cursor-agent is authenticated.", checks), indent=2))
        return 1
    if publish and (by_name.get("sandbox_enforcement") != "PASS" or by_name.get("gh_auth") != "PASS"):
        print(json.dumps(_blocked("Publishing is blocked until sandbox enforcement and gh auth both pass.", checks), indent=2))
        return 1
    task = json.loads(task_path.read_text(encoding="utf-8"))

    def publisher(ctx):
        return publish_draft(ctx["controller"], ctx["worktree"], ctx["branch"], ctx["title"], ctx["body"])

    report = execute(task, Path.cwd(), cursor_worker(False), cursor_worker(True), publisher=publisher, publish=publish)
    print(json.dumps(report, indent=2))
    return 0 if report["state"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
