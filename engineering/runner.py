"""State machine, isolated worktree, timeout, bounded repair, and run reports.

Trusted checks run in this process. The worker's directory is not a sandbox.
"""
import hashlib
import json
import os
import py_compile
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from engineering.adapters import command
from engineering.approval import provenance_gate
from engineering.gates import gate
from engineering.protocol import is_protected, task_digest, under, validate
from engineering.redact import findings, redact
from engineering.review import parse_review
from engineering.sandbox_probe import evaluate_sandbox
from engineering.supervised import (
    REPORT_LIMITATIONS,
    classify_execution,
    judge_confirmation,
    judge_publication,
)
from engineering.wiki_gate import wiki_integrity

HARNESS_ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_ENV = {"CURSOR_API_KEY", "SSH_AUTH_SOCK", "GH_TOKEN", "GITHUB_TOKEN"}
GATE_NAMES = (
    "contract",
    "base_sha",
    "scope",
    "protected",
    "secrets",
    "ignored_files",
    "controller_unchanged",
    "timeout",
    "attempts",
    "diff",
    "unit_tests",
    "python_syntax",
    "review",
    "reviewer_workspace",
    "commit",
    "approval_provenance",
    "sandbox_enforcement",
    "harness_unit",
    "wiki_integrity",
    "publish",
    "ci",
)
EDGES = {
    "load": {"validate"},
    "validate": {"prepare", "failed"},
    "prepare": {"implement", "failed", "blocked"},
    "implement": {"verify", "blocked"},
    "verify": {"review", "repair", "exhausted"},
    "repair": {"implement"},
    "review": {"publish", "repair", "blocked", "exhausted", "failed"},
    "publish": {"done", "failed"},
}


class Machine:
    def __init__(self):
        self.state = "load"
        self.path = ["load"]

    def move(self, nxt):
        if nxt not in EDGES.get(self.state, ()):
            raise RuntimeError("illegal transition " + self.state + " -> " + nxt)
        self.state = nxt
        self.path.append(nxt)


class Result:
    def __init__(self, returncode, timed_out, stdout="", stderr=""):
        self.returncode = returncode
        self.timed_out = bool(timed_out)
        self.stdout = stdout or ""
        self.stderr = stderr or ""


def run_bounded(cmd, cwd, timeout, env=None):
    if isinstance(cmd, str) or not isinstance(cmd, list) or not cmd:
        raise ValueError("command must be an argv list")
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
        env=env,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        timed_out = False
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        timed_out = True
    return Result(proc.returncode if proc.returncode is not None else -1, timed_out, (out or "")[:1_000_000], (err or "")[:1_000_000])


def worker_env(base=None):
    env = dict(os.environ if base is None else base)
    for key in list(env):
        upper = key.upper()
        if (
            upper in SENSITIVE_ENV
            or upper.startswith(("GH_", "GITHUB_", "AWS_", "SSH_"))
            or upper.endswith("_TOKEN")
            or upper.endswith("_SECRET")
            or "PASSWORD" in upper
            or "PRIVATE_KEY" in upper
        ):
            del env[key]
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GH_PROMPT_DISABLED"] = "1"
    return env


def cursor_worker(review=False):
    def run(workspace, prompt, timeout):
        return run_bounded(command("cursor", workspace, prompt, review=review), workspace, timeout, env=worker_env())
    return run


def git(repo, args, check=True):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GH_PROMPT_DISABLED"] = "1"
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env, check=False)
    if check and proc.returncode != 0:
        detail = redact(proc.stderr.strip() or proc.stdout.strip() or "git failed")
        raise RuntimeError(detail[:300])
    return proc


def _abs_git_path(repo, value):
    path = Path(value.strip())
    if not path.is_absolute():
        path = (Path(repo) / path).resolve()
    return path.resolve()


def fingerprint(repo):
    status = git(repo, ["status", "--porcelain=v1", "-uall"], check=False).stdout
    common = _abs_git_path(repo, git(repo, ["rev-parse", "--git-common-dir"]).stdout)
    digest = hashlib.sha256(status.encode())
    for name in ("config", "HEAD"):
        digest.update(_hash_path(common / name).encode())
    digest.update(_hash_path(common / "hooks").encode())
    return digest.hexdigest()


def _hash_path(path):
    digest = hashlib.sha256()
    if not path.exists():
        digest.update(b"absent")
        return digest.hexdigest()
    if path.is_file():
        digest.update(path.read_bytes())
        return digest.hexdigest()
    for item in sorted(path.rglob("*")):
        digest.update(str(item.relative_to(path)).encode())
        if item.is_file() and not item.is_symlink():
            digest.update(item.read_bytes())
    return digest.hexdigest()


def changed_paths(work, base):
    diff = _lines(git(work, ["diff", "--name-only", base], check=False))
    others = _lines(git(work, ["ls-files", "--others", "--exclude-standard"], check=False))
    ignored = _lines(git(work, ["ls-files", "--others", "-i", "--exclude-standard"], check=False))
    return sorted(set(diff + others)), ignored


def _lines(proc):
    if proc.returncode != 0:
        raise RuntimeError("git status query failed")
    return [line for line in proc.stdout.splitlines() if line]


def escapes(root, rel):
    path = Path(root) / rel
    if not path.is_symlink():
        return False
    try:
        target = path.resolve()
    except OSError:
        return True
    root_r = Path(root).resolve()
    return target != root_r and root_r not in target.parents


def sensitive(root, rels):
    for rel in rels:
        path = Path(root) / rel
        if not path.is_file() or path.is_symlink():
            continue
        if path.stat().st_size > 1_000_000:
            return rel
        if findings(path.read_text(encoding="utf-8", errors="replace")):
            return rel
    return ""


def outside(task, rel):
    return not any(under(rel, prefix) for prefix in task["scope"]["allowed"])


def compile_python(work, changed):
    sources = [rel for rel in changed if rel.endswith(".py")]
    if not sources:
        return None
    for rel in sources:
        dest = tempfile.NamedTemporaryFile(suffix=".pyc", delete=False)
        dest.close()
        try:
            py_compile.compile(str(Path(work) / rel), cfile=dest.name, doraise=True)
        except py_compile.PyCompileError:
            return gate("python_syntax", "FAIL", rel)
        finally:
            Path(dest.name).unlink(missing_ok=True)
    return gate("python_syntax", "PASS", str(len(sources)) + " python files compiled")


def run_tests(work, timeout):
    return run_bounded([sys.executable, "-m", "unittest", "discover", "-s", "engineering/tests"], work, min(timeout, 300))


def tree_snapshot(work):
    status = git(work, ["status", "--porcelain=v1", "-uall", "--ignored"], check=False).stdout
    diff = git(work, ["diff", "HEAD"], check=False).stdout
    digest = hashlib.sha256()
    rels = set(_lines(git(work, ["ls-files", "--others", "--exclude-standard"], check=False)))
    rels.update(_lines(git(work, ["ls-files", "--others", "-i", "--exclude-standard"], check=False)))
    for rel in sorted(rels):
        path = Path(work) / rel
        digest.update(rel.encode())
        if path.is_symlink():
            digest.update(os.readlink(path).encode())
        elif path.is_file():
            digest.update(path.read_bytes()[:1_000_000])
    return status + "\n" + diff + "\n" + digest.hexdigest()


def default_gate_runner(name, _controller):
    if name != "harness_unit":
        return None
    if not (HARNESS_ROOT / "engineering" / "tests").is_dir():
        return Result(1, False, "", "absent")
    return run_bounded(
        [sys.executable, "-m", "unittest", "discover", "-s", "engineering/tests"],
        HARNESS_ROOT,
        300,
        env=worker_env(),
    )


def manifest_gates(task, work, base, gate_runner=None):
    runner = gate_runner or default_gate_runner
    required = set(task["gates"]["required"])
    results = []
    for name in ("harness_unit", "wiki_integrity"):
        if name not in required:
            results.append(gate(name, "NOT_APPLICABLE", "not required by the trusted manifest"))
            continue
        if name == "wiki_integrity":
            results.append(wiki_integrity(work, base))
            continue
        if not (HARNESS_ROOT / "engineering" / "tests").is_dir():
            results.append(gate("harness_unit", "FAIL", "trusted harness tests are absent from the controller"))
            continue
        try:
            result = runner(name, str(HARNESS_ROOT))
        except Exception:
            result = None
        if result is None:
            results.append(gate("harness_unit", "NOT_IMPLEMENTED", "trusted harness tests were not executed"))
        elif result.timed_out or result.returncode != 0:
            results.append(gate("harness_unit", "FAIL", "trusted harness tests failed"))
        else:
            results.append(gate("harness_unit", "PASS", "controller harness tests passed"))
    return results


def _required_ok(task, items):
    by_name = {item["name"]: item["status"] for item in items}
    return all(by_name.get(name) == "PASS" for name in task["gates"]["required"])


def current_branch(work):
    return git(work, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()


def reset_worktree(work, base, branch):
    if Path(work).resolve() != _abs_git_path(work, git(work, ["rev-parse", "--show-toplevel"]).stdout):
        raise RuntimeError("refusing to reset an unexpected directory")
    if current_branch(work) != branch or branch in {"main", "master"}:
        raise RuntimeError("refusing to reset this branch")
    git(work, ["reset", "--hard", base])
    git(work, ["clean", "-fdx"])


def committed_diff(work, base, head):
    proc = git(work, ["diff", "--find-renames", base, head], check=False)
    if proc.returncode != 0:
        return ""
    text = redact(proc.stdout)
    if len(text) > 12000:
        text = text[:12000] + "\n[truncated]"
    return text


def commit_allowed(work, base, branch, task):
    if current_branch(work) != branch or branch in {"main", "master"}:
        raise RuntimeError("refusing to commit on this branch")
    if git(work, ["merge-base", "--is-ancestor", base, "HEAD"], check=False).returncode != 0:
        raise RuntimeError("HEAD is not descended from the pinned base")
    status = git(work, ["status", "--porcelain=v1", "-uall"], check=False).stdout
    dirty = []
    for line in status.splitlines():
        if " -> " in line or '"' in line or len(line) < 4:
            raise RuntimeError("refusing an unusual git status entry")
        dirty.append(line[3:])
    allowed = task["scope"]["allowed"]
    if any(is_protected(path) or not any(under(path, prefix) for prefix in allowed) for path in dirty):
        raise RuntimeError("refusing to commit out of scope")
    if dirty:
        for path in dirty:
            git(work, ["add", "--", path])
        staged = _lines(git(work, ["diff", "--cached", "--name-only"], check=False))
        if sorted(staged) != sorted(dirty):
            raise RuntimeError("index does not match the allowed files")
        commit = git(work, ["commit", "-m", "harness: " + task["id"]], check=False)
        if commit.returncode != 0:
            raise RuntimeError("commit failed")
    head = git(work, ["rev-parse", "HEAD"]).stdout.strip()
    if head == base:
        raise RuntimeError("no changes to commit")
    names = _lines(git(work, ["diff", "--name-only", base + ".." + head], check=False))
    if any(is_protected(path) or not any(under(path, prefix) for prefix in allowed) for path in names):
        raise RuntimeError("commit range leaves the allowed scope")
    return head


def implement_prompt(task, attempt, failure):
    lines = [
        "Implement task " + task["id"] + ". Attempt " + str(attempt) + " of " + str(task["max_attempts"]) + ".",
        "Objective: " + task["objective"],
        "Write only these paths: " + ", ".join(task["scope"]["allowed"]),
        "Do not modify protected files, do not read personal-research-wiki, and do not push.",
        "Acceptance:",
    ]
    lines.extend("- " + item["id"] + ": " + item["statement"] for item in task["acceptance"])
    if failure:
        lines.append("Previous deterministic failure: " + failure)
    return "\n".join(lines)


def review_prompt(task, base):
    lines = [
        "Read-only review. Do not edit files.",
        "Compare the worktree with commit " + base + ".",
        "Return one JSON object and no other text with verdict, criteria, and blockers.",
        "Verdict PASS requires every criterion PASS and an empty blockers list.",
        "Criteria in this order:",
    ]
    lines.extend("- " + item["id"] + ": " + item["statement"] for item in task["acceptance"])
    return "\n".join(lines)


def _review_record(payload):
    if not isinstance(payload, dict):
        return None
    criteria = []
    for item in payload.get("criteria") or []:
        if not isinstance(item, dict):
            continue
        criteria.append({
            "id": str(item.get("id", "")),
            "status": str(item.get("status", "")),
            "evidence": redact(str(item.get("evidence", ""))),
        })
    blockers = payload.get("blockers") or []
    return {
        "verdict": str(payload.get("verdict", "")),
        "criteria": criteria,
        "blockers": [redact(str(item)) for item in blockers],
    }


def _package_name(task_id, head):
    prefix, _, suffix = (task_id or "").partition("-")
    if prefix != "WIKI" or not suffix.isdigit():
        raise RuntimeError("refusing to persist a review package for this task")
    if len(head) != 40 or any(char not in "0123456789abcdef" for char in head):
        raise RuntimeError("refusing to persist a review package without a head SHA")
    return task_id + "-" + head + ".json"


def persist_review_package(repo, report):
    """Write the local review package. The directory is gitignored."""
    name = _package_name(report.get("task_id") or "", report.get("head_sha") or "")
    directory = Path(repo) / "engineering" / "reports"
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "task_digest": report.get("task_digest") or "",
        "base_sha": report.get("base_sha") or "",
        "head_sha": report.get("head_sha") or "",
        "diff": report.get("diff") or "",
        "gates": report.get("gates") or [],
        "reviewer_verdict": report.get("reviewer_verdict"),
        "elapsed_seconds": report.get("elapsed_seconds"),
        "attempts_used": report.get("attempts_used"),
        "limitations": report.get("limitations") or [],
    }
    path = directory / name
    path.write_text(redact(json.dumps(payload, indent=2, sort_keys=True) + "\n"), encoding="utf-8")
    return "engineering/reports/" + name


def render_body(task, outcome, head, gates):
    rows = [
        "## Harness report",
        "",
        "Task: " + task["id"],
        "State: " + outcome,
        "Base: " + task["base_sha"],
        "Head: " + head,
        "",
        "| Gate | Status | Evidence |",
        "| --- | --- | --- |",
    ]
    for item in gates:
        rows.append("| " + item["name"] + " | " + item["status"] + " | " + item["evidence"].replace("|", "/") + " |")
    rows.extend(["", "This pull request is a draft. Git worktrees are not a security sandbox. Nothing is merged."])
    body = "\n".join(rows)
    if redact(body) != body:
        raise RuntimeError("refusing to publish sensitive report text")
    return body


def _linked(repo):
    git_dir = _abs_git_path(repo, git(repo, ["rev-parse", "--git-dir"]).stdout)
    common = _abs_git_path(repo, git(repo, ["rev-parse", "--git-common-dir"]).stdout)
    return git_dir != common


def _exists(repo, sha):
    return git(repo, ["cat-file", "-e", sha + "^{commit}"], check=False).returncode == 0


def _branch_exists(repo, branch):
    return git(repo, ["show-ref", "--verify", "--quiet", "refs/heads/" + branch], check=False).returncode == 0


def _outside_repo(child, parent):
    child = Path(child).resolve()
    parent = Path(parent).resolve()
    if child == parent or parent in child.parents:
        raise RuntimeError("worktree is inside the controller checkout")


def execute(
    task,
    repo,
    worker,
    reviewer,
    publisher=None,
    publish=False,
    gate_runner=None,
    approval_lookup=None,
    sandbox_evidence=None,
    supervised=False,
    confirmation=None,
    interactive=False,
    publish_confirmation=None,
    publish_confirmer=None,
):
    machine = Machine()
    gates = []
    attempts = []
    limitations = [
        "Git worktrees are not a security sandbox.",
        "The controller fingerprint detects changes after the fact. It is not a filesystem boundary.",
        "The harness does not merge and does not create release tags.",
        "A sandbox flag or config value is not evidence that the sandbox held.",
        "Controller drift is reported and not automatically reverted.",
        "Local JSON approval is unauthenticated until provenance is verified.",
        "Unattended execution is disabled.",
        "Publishing requires a second confirmation of the exact head SHA and the exact base SHA.",
        "A structural wiki check is not an evaluation result.",
    ]
    for item in REPORT_LIMITATIONS:
        if item not in limitations:
            limitations.append(item)
    repo = Path(repo).resolve()
    outcome = "failed"
    head_sha = ""
    url = ""
    keep_branch = False
    parent = None
    work = None
    created = False
    branch = ""
    used = 0
    confirmed = False
    diff_text = ""
    started = time.monotonic()
    reviewer_record = None

    def finish(state):
        present = {item["name"] for item in gates}
        for name in GATE_NAMES:
            if name not in present:
                gates.append(gate(name, "NOT_APPLICABLE", "not run"))
        task_id = task.get("id") if isinstance(task, dict) and isinstance(task.get("id"), str) else ""
        base = task.get("base_sha") if isinstance(task, dict) and isinstance(task.get("base_sha"), str) else ""
        if len(base) != 40:
            base = ""
        try:
            digest = task_digest(task) if isinstance(task, dict) else ""
        except (TypeError, ValueError, KeyError):
            digest = ""
        sandbox_status = next((item["status"] for item in gates if item["name"] == "sandbox_enforcement"), "")
        execution = classify_execution(state, confirmed, sandbox_status)
        if execution == "isolated" and sandbox_status != "PASS":
            execution = "supervised" if confirmed else "blocked"
        return {
            "task_id": task_id,
            "task_digest": digest,
            "state": state,
            "execution": execution,
            "branch": branch if keep_branch else "",
            "base_sha": base,
            "head_sha": head_sha,
            "attempts_used": used,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "attempts": attempts,
            "gates": gates,
            "reviewer_verdict": reviewer_record,
            "review_package": "",
            "limitations": limitations,
            "publish_url": url,
            "diff": diff_text,
            "machine": machine.path,
        }

    try:
        machine.move("validate")
        if not supervised:
            gates.append(gate("owner_confirmation", "FAIL", "unattended execution is disabled"))
            machine.move("prepare")
            machine.move("blocked")
            return finish("blocked")
        try:
            validate(task)
        except (ValueError, TypeError) as exc:
            gates.append(gate("contract", "FAIL", str(exc)))
            machine.move("failed")
            return finish("failed")
        gates.append(gate("contract", "PASS", "schema accepted"))
        machine.move("prepare")
        accepted, evidence = judge_confirmation(confirmation, task_digest(task), interactive)
        if not accepted:
            gates.append(gate("owner_confirmation", "FAIL", evidence))
            machine.move("blocked")
            return finish("blocked")
        gates.append(gate("owner_confirmation", "PASS", evidence))
        confirmed = True
        if not _exists(repo, task["base_sha"]):
            gates.append(gate("base_sha", "FAIL", "pinned commit is not in this repository"))
            machine.move("failed")
            return finish("failed")
        if _linked(repo):
            gates.append(gate("base_sha", "FAIL", "run the harness from the main work tree"))
            machine.move("failed")
            return finish("failed")
        branch = "harness/" + task["id"]
        if _branch_exists(repo, branch):
            gates.append(gate("branch", "FAIL", "task branch already exists"))
            machine.move("blocked")
            return finish("blocked")
        parent = Path(tempfile.mkdtemp(prefix="harness-"))
        work = parent / "wt"
        try:
            _outside_repo(parent, repo)
        except RuntimeError as exc:
            gates.append(gate("base_sha", "FAIL", str(exc)))
            machine.move("failed")
            return finish("failed")
        added = git(repo, ["worktree", "add", "-b", branch, str(work), task["base_sha"]], check=False)
        if added.returncode != 0:
            gates.append(gate("base_sha", "FAIL", "could not create a worktree at the pinned commit"))
            machine.move("failed")
            return finish("failed")
        created = True
        checked = git(work, ["rev-parse", "HEAD"]).stdout.strip()
        if checked != task["base_sha"]:
            gates.append(gate("base_sha", "FAIL", "worktree HEAD does not match the pin"))
            machine.move("failed")
            return finish("failed")
        gates.append(gate("base_sha", "PASS", checked))
        if (work / "engineering" / "tests").is_dir():
            baseline = run_tests(work, task["timeout_seconds"])
            if baseline.timed_out or baseline.returncode != 0:
                gates.append(gate("unit_tests", "FAIL", "baseline tests failed before the worker ran"))
                machine.move("failed")
                return finish("failed")
        ignored_before = set(changed_paths(work, task["base_sha"])[1])
        baseline_fp = fingerprint(repo)
        failure = ""
        passed = None
        while used < task["max_attempts"]:
            machine.move("implement")
            used += 1
            try:
                result = worker(str(work), implement_prompt(task, used, failure), task["timeout_seconds"])
            except Exception as exc:
                result = Result(1, False, "", redact(str(exc)))
            changed, ignored = changed_paths(work, task["base_sha"])
            attempts.append({
                "number": used,
                "returncode": result.returncode,
                "timed_out": result.timed_out,
                "changed": changed,
            })
            if fingerprint(repo) != baseline_fp:
                gates.append(gate("controller_unchanged", "FAIL", "controller repository changed during the worker run"))
                machine.move("blocked")
                outcome = "blocked"
                break
            auth_blob = (result.stdout + "\n" + result.stderr).lower()
            if "not logged in" in auth_blob:
                gates.append(gate("cursor_auth", "FAIL", "cursor-agent is not logged in"))
                machine.move("blocked")
                outcome = "blocked"
                break
            ignored_new = [path for path in ignored if path not in ignored_before]
            if ignored_new or any(escapes(work, rel) for rel in changed) or any(is_protected(rel) for rel in changed):
                if ignored_new:
                    gates.append(gate("ignored_files", "FAIL", "ignored files appeared"))
                if any(is_protected(rel) for rel in changed) or any(escapes(work, rel) for rel in changed):
                    gates.append(gate("protected", "FAIL", "protected or escaping path"))
                    gates.append(gate("scope", "FAIL", "change is outside the allowed scope"))
                machine.move("blocked")
                outcome = "blocked"
                if current_branch(work) == branch:
                    reset_worktree(work, task["base_sha"], branch)
                break
            secret = sensitive(work, changed)
            if secret:
                gates.append(gate("secrets", "FAIL", "sensitive content in " + secret))
                machine.move("blocked")
                outcome = "blocked"
                if current_branch(work) == branch:
                    reset_worktree(work, task["base_sha"], branch)
                break
            soft = []
            if any(outside(task, rel) for rel in changed):
                soft.append(gate("scope", "FAIL", "change is outside the allowed scope"))
            if result.timed_out:
                soft.append(gate("timeout", "FAIL", "attempt timed out"))
            elif result.returncode != 0:
                soft.append(gate("worker", "FAIL", "worker exit " + str(result.returncode)))
            syntax = compile_python(work, changed)
            if syntax and syntax["status"] != "PASS":
                soft.append(syntax)
            required_tests = any(item["check"] == "tests" for item in task["acceptance"])
            tests_present = (work / "engineering" / "tests").is_dir()
            test_gate = None
            if required_tests and not tests_present:
                test_gate = gate("unit_tests", "FAIL", "engineering/tests absent")
                soft.append(test_gate)
            elif tests_present and not soft:
                test_run = run_tests(work, task["timeout_seconds"])
                if test_run.timed_out or test_run.returncode != 0:
                    test_gate = gate("unit_tests", "FAIL", "unit tests failed")
                    soft.append(test_gate)
                else:
                    test_gate = gate("unit_tests", "PASS", "unittest exit 0")
            diff_gate = None
            if any(item["check"] == "diff_nonempty" for item in task["acceptance"]):
                if changed:
                    diff_gate = gate("diff", "PASS", str(len(changed)) + " paths")
                else:
                    diff_gate = gate("diff", "FAIL", "diff is empty")
                    soft.append(diff_gate)
            if soft:
                failure = "; ".join(item["name"] + " " + item["status"] for item in soft)
                if any(item["name"] in {"scope", "timeout"} for item in soft):
                    if current_branch(work) == branch:
                        reset_worktree(work, task["base_sha"], branch)
                machine.move("verify")
                if used == task["max_attempts"]:
                    gates.extend(soft)
                    machine.move("exhausted")
                    outcome = "exhausted"
                    break
                machine.move("repair")
                continue
            pre_review = tree_snapshot(work)
            machine.move("verify")
            machine.move("review")
            try:
                reviewed = reviewer(str(work), review_prompt(task, task["base_sha"]), task["timeout_seconds"])
            except Exception as exc:
                reviewed = Result(1, False, "", redact(str(exc)))
            post_review = tree_snapshot(work)
            if fingerprint(repo) != baseline_fp or post_review != pre_review:
                gates.append(gate("reviewer_workspace", "FAIL", "reviewer changed the workspace or controller"))
                machine.move("blocked")
                outcome = "blocked"
                break
            review_error = ""
            payload = None
            if reviewed.timed_out or reviewed.returncode != 0:
                review_error = "reviewer did not return a result"
            else:
                try:
                    payload = parse_review(reviewed.stdout, task["acceptance"])
                except ValueError as exc:
                    review_error = redact(str(exc))
            if review_error or payload["verdict"] != "PASS":
                failure = review_error or "review verdict FAIL"
                if used == task["max_attempts"]:
                    gates.append(gate("review", "FAIL", failure))
                    machine.move("exhausted")
                    outcome = "exhausted"
                    break
                machine.move("repair")
                continue
            reviewer_record = _review_record(payload)
            passed = {
                "changed": changed,
                "syntax": syntax,
                "tests": test_gate,
                "diff": diff_gate,
            }
            break
        if not passed:
            return finish(outcome)
        gates.append(gate("scope", "PASS", "changes are inside the allowed scope"))
        gates.append(gate("protected", "PASS", "no protected paths changed"))
        gates.append(gate("secrets", "PASS", "no sensitive markers in the diff"))
        gates.append(gate("ignored_files", "PASS", "no ignored files appeared"))
        gates.append(gate("controller_unchanged", "PASS", "controller fingerprint matched"))
        gates.append(gate("timeout", "PASS", "successful attempt finished inside the timeout"))
        gates.append(gate("attempts", "PASS", str(used) + " of " + str(task["max_attempts"])))
        if passed["diff"]:
            gates.append(passed["diff"])
        if passed["tests"]:
            gates.append(passed["tests"])
        if passed["syntax"]:
            gates.append(passed["syntax"])
        gates.append(gate("review", "PASS", "reviewer verdict PASS"))
        gates.append(gate("reviewer_workspace", "PASS", "reviewer did not change the worktree"))
        try:
            head_sha = commit_allowed(work, task["base_sha"], branch, task)
        except RuntimeError as exc:
            gates.append(gate("commit", "FAIL", str(exc)))
            machine.move("failed")
            return finish("blocked")
        gates.append(gate("commit", "PASS", head_sha))
        diff_text = committed_diff(work, task["base_sha"], head_sha)
        produced = manifest_gates(task, work, task["base_sha"], gate_runner)
        gates.extend(produced)
        gates.append(provenance_gate(task, repo, approval_lookup))
        sandbox_item = evaluate_sandbox(sandbox_evidence)
        gates.append(sandbox_item)
        if sandbox_item["status"] != "PASS":
            limitations.append("This execution was not covered by a measured sandbox and is not an isolated run.")
        machine.move("publish")
        if not _required_ok(task, produced):
            gates.append(gate("publish", "FAIL", "required trusted gates did not pass"))
            gates.append(gate("ci", "NOT_APPLICABLE", "publish blocked"))
            machine.move("failed")
            return finish("blocked")
        if not publish:
            gates.append(gate("publish", "NOT_APPLICABLE", "publish disabled"))
            gates.append(gate("ci", "NOT_APPLICABLE", "publish disabled"))
            machine.move("done")
            keep_branch = True
            report = finish("checked")
            report["review_package"] = persist_review_package(repo, report)
            return report
        by_name = {item["name"]: item["status"] for item in gates}
        if by_name.get("approval_provenance") != "PASS" or by_name.get("sandbox_enforcement") != "PASS":
            gates.append(gate("publish", "FAIL", "approval or sandbox evidence blocked publishing"))
            gates.append(gate("ci", "NOT_APPLICABLE", "publish blocked"))
            machine.move("failed")
            return finish("blocked")
        typed = publish_confirmation
        if publish_confirmer is not None:
            typed = publish_confirmer(head_sha, task["base_sha"], diff_text, list(gates))
        matched, match_evidence = judge_publication(typed, head_sha, task["base_sha"])
        if not matched:
            gates.append(gate("publish_confirmation", "FAIL", match_evidence))
            gates.append(gate("publish", "FAIL", match_evidence))
            gates.append(gate("ci", "NOT_APPLICABLE", "push cancelled"))
            machine.move("failed")
            return finish("blocked")
        gates.append(gate("publish_confirmation", "PASS", match_evidence))
        body = render_body(task, "published", head_sha, gates)
        ctx = {
            "controller": str(repo),
            "worktree": str(work),
            "branch": branch,
            "head_sha": head_sha,
            "base_sha": task["base_sha"],
            "title": "[harness] " + task["id"],
            "body": body,
        }
        try:
            published = publisher(ctx) if publisher else None
        except (RuntimeError, OSError) as exc:
            published = None
            gates.append(gate("publish", "FAIL", str(exc)))
        if not published or not published.get("ok") or published.get("is_draft") is not True:
            if not any(item["name"] == "publish" for item in gates):
                gates.append(gate("publish", "FAIL", "draft pull request was not created"))
            ci_status = published.get("ci_status", "NOT_APPLICABLE") if published else "NOT_APPLICABLE"
            ci_evidence = published.get("ci_evidence", "not run") if published else "not run"
            if ci_status not in {"PASS", "FAIL", "NOT_IMPLEMENTED", "NOT_APPLICABLE", "PENDING"}:
                ci_status, ci_evidence = "NOT_IMPLEMENTED", "unrecognized CI status"
            gates.append(gate("ci", ci_status, ci_evidence))
            keep_branch = bool(published and published.get("pushed"))
            machine.move("failed")
            return finish("blocked")
        url = published.get("url") or ""
        keep_branch = bool(published.get("pushed"))
        gates.append(gate("publish", "PASS", "draft pull request created"))
        ci_status = published.get("ci_status", "NOT_IMPLEMENTED")
        ci_evidence = published.get("ci_evidence", "missing CI result")
        if ci_status not in {"PASS", "FAIL", "NOT_IMPLEMENTED", "NOT_APPLICABLE", "PENDING"}:
            ci_status, ci_evidence = "NOT_IMPLEMENTED", "unrecognized CI status"
        gates.append(gate("ci", ci_status, ci_evidence))
        machine.move("done")
        if ci_status == "PASS":
            return finish("passed")
        if ci_status == "PENDING" or str(ci_evidence).startswith("no checks"):
            return finish("published_unverified")
        return finish("blocked")
    finally:
        if created and work is not None:
            git(repo, ["worktree", "remove", "--force", str(work)], check=False)
        if created and branch and not keep_branch:
            git(repo, ["branch", "-D", branch], check=False)
        if parent is not None:
            shutil.rmtree(parent, ignore_errors=True)
