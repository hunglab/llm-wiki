"""Fail-closed task contract and path scope checks."""
import hashlib
import json
import re
import sys
from datetime import datetime

try:
    from engineering.redact import redact
except ImportError:  # python3 engineering/protocol.py
    from redact import redact

PROTECTED = (
    "engineering",
    ".github",
    "docs/schema.md",
    "examples/fixtures",
    "AGENTS.md",
    "IMPLEMENTATION_PLAN.md",
)
FIELDS = {
    "id",
    "objective",
    "base_sha",
    "approval",
    "acceptance",
    "scope",
    "gates",
    "timeout_seconds",
    "max_attempts",
}
APPROVAL_FIELDS = {"approver", "approved_at", "decision", "statement"}
ACCEPTANCE_FIELDS = {"id", "statement", "check"}
SCOPE_FIELDS = {"allowed"}
GATES_FIELDS = {"required"}
TRUSTED_GATES = {"harness_unit", "wiki_integrity"}
CHECKS = {"reviewer", "tests", "diff_nonempty"}
ALWAYS_DENIED = {".git", "private", "private-vault"}
ALLOWED_REPOSITORY = "hunglab/llm-wiki"


def path_ok(path):
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path:
        return False
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return parts[0] not in ALWAYS_DENIED and ".git" not in parts


def under(path, prefix):
    return path == prefix or path.startswith(prefix + "/")


def _overlaps_protected(path):
    return any(under(path, item) or under(item, path) for item in PROTECTED)


def _utc(value):
    if not isinstance(value, str):
        raise ValueError("Invalid approval time")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValueError("Invalid approval time") from exc


def task_digest(task):
    cloned = json.loads(json.dumps(task))
    provenance = cloned.get("approval", {}).get("provenance")
    if isinstance(provenance, dict):
        provenance.pop("digest", None)
        provenance.pop("sha", None)
        if provenance == {"kind": "local"}:
            cloned["approval"].pop("provenance", None)
    payload = json.dumps(cloned, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _provenance(provenance):
    if not isinstance(provenance, dict) or "kind" not in provenance:
        raise ValueError("Invalid approval provenance")
    kind = provenance["kind"]
    if kind == "local":
        if set(provenance) != {"kind"}:
            raise ValueError("Invalid approval provenance")
        return
    if kind in {"github_issue", "github_pr"}:
        expected = {"kind", "repository", "number", "digest"}
    elif kind == "task_commit":
        expected = {"kind", "repository", "sha", "path", "digest"}
    else:
        raise ValueError("Invalid approval provenance")
    if set(provenance) != expected:
        raise ValueError("Invalid approval provenance")
    if provenance["repository"] != ALLOWED_REPOSITORY:
        raise ValueError("Approval repository is not allowlisted")
    if not isinstance(provenance["digest"], str) or not re.fullmatch(r"[0-9a-f]{64}", provenance["digest"]):
        raise ValueError("Invalid approval digest")
    if kind == "task_commit":
        if not isinstance(provenance["sha"], str) or not re.fullmatch(r"[0-9a-f]{40}", provenance["sha"]):
            raise ValueError("Invalid approval commit")
        if not path_ok(provenance["path"]):
            raise ValueError("Invalid approval path")
        return
    number = provenance["number"]
    if type(number) is not int or number < 1:
        raise ValueError("Invalid approval number")


def _approval(approval):
    if not isinstance(approval, dict):
        raise ValueError("Invalid approval")
    keys = set(approval)
    if keys != APPROVAL_FIELDS and keys != APPROVAL_FIELDS | {"provenance"}:
        raise ValueError("Invalid approval")
    approver = approval["approver"]
    if not isinstance(approver, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", approver):
        raise ValueError("Invalid approver")
    _utc(approval["approved_at"])
    if approval["decision"] != "approved":
        raise ValueError("Task is not approved")
    statement = approval["statement"]
    if not isinstance(statement, str) or not statement.strip() or len(statement) > 500 or "\n" in statement:
        raise ValueError("Invalid approval statement")
    if "provenance" in approval:
        _provenance(approval["provenance"])


def _gates(manifest):
    if not isinstance(manifest, dict) or set(manifest) != GATES_FIELDS:
        raise ValueError("Invalid gate manifest")
    required = manifest["required"]
    if not isinstance(required, list) or not required or len(required) > 5 or len(set(required)) != len(required):
        raise ValueError("Invalid gate manifest")
    if any(name not in TRUSTED_GATES for name in required):
        raise ValueError("Invalid gate manifest")


def validate(task):
    if not isinstance(task, dict) or set(task) != FIELDS:
        raise ValueError("Invalid task fields")
    if not isinstance(task["id"], str) or not re.fullmatch(r"WIKI-[0-9]+", task["id"]):
        raise ValueError("Invalid task id")
    objective = task["objective"]
    if not isinstance(objective, str) or not objective.strip() or len(objective) > 2000 or "\n" in objective:
        raise ValueError("Invalid objective")
    if not isinstance(task["base_sha"], str) or not re.fullmatch(r"[0-9a-f]{40}", task["base_sha"]):
        raise ValueError("Pin an actual base commit")
    _approval(task["approval"])
    acceptance = task["acceptance"]
    if not isinstance(acceptance, list) or not acceptance or len(acceptance) > 10:
        raise ValueError("Invalid acceptance criteria")
    seen = []
    for item in acceptance:
        if not isinstance(item, dict) or set(item) != ACCEPTANCE_FIELDS:
            raise ValueError("Invalid acceptance criterion")
        if not isinstance(item["id"], str) or not re.fullmatch(r"AC-[0-9]+", item["id"]):
            raise ValueError("Invalid acceptance id")
        if item["id"] in seen:
            raise ValueError("Duplicate acceptance id")
        seen.append(item["id"])
        text = item["statement"]
        if not isinstance(text, str) or not text.strip() or len(text) > 300 or "\n" in text:
            raise ValueError("Invalid acceptance statement")
        if item["check"] not in CHECKS:
            raise ValueError("Invalid acceptance check")
    scope = task["scope"]
    if not isinstance(scope, dict) or set(scope) != SCOPE_FIELDS:
        raise ValueError("Invalid scope")
    allowed = scope["allowed"]
    if not isinstance(allowed, list) or not allowed or len(allowed) > 20:
        raise ValueError("Invalid allowed paths")
    if len(set(allowed)) != len(allowed) or not all(path_ok(path) for path in allowed):
        raise ValueError("Invalid allowed paths")
    if any(_overlaps_protected(path) for path in allowed):
        raise ValueError("Scope overlaps protected paths")
    _gates(task["gates"])
    timeout = task["timeout_seconds"]
    if type(timeout) is not int or not 1 <= timeout <= 1800:
        raise ValueError("Invalid timeout")
    attempts = task["max_attempts"]
    if type(attempts) is not int or not 1 <= attempts <= 3:
        raise ValueError("Invalid attempt budget")
    provenance = task["approval"].get("provenance")
    if isinstance(provenance, dict) and provenance.get("kind") not in {None, "local"}:
        if provenance.get("digest") != task_digest(task):
            raise ValueError("approval digest does not match the task")
    return task


def is_protected(path):
    return (not path_ok(path)) or _overlaps_protected(path)


def verify_scope(task, changed):
    validate(task)
    allowed = task["scope"]["allowed"]
    bad = []
    for path in changed:
        if not path_ok(path) or _overlaps_protected(path) or not any(under(path, prefix) for prefix in allowed):
            bad.append(path)
    return bad


if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf-8") as handle:
            validate(json.load(handle))
        print("Contract valid")
    except (ValueError, OSError, IndexError, json.JSONDecodeError) as exc:
        sys.exit(redact(str(exc)))
