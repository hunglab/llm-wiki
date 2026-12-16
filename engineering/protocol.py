"""Fail-closed task contract and path scope checks."""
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
    "timeout_seconds",
    "max_attempts",
}
APPROVAL_FIELDS = {"approver", "approved_at", "decision", "statement"}
ACCEPTANCE_FIELDS = {"id", "statement", "check"}
SCOPE_FIELDS = {"allowed"}
CHECKS = {"reviewer", "tests", "diff_nonempty"}
ALWAYS_DENIED = {".git", "private", "private-vault"}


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
    approval = task["approval"]
    if not isinstance(approval, dict) or set(approval) != APPROVAL_FIELDS:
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
    timeout = task["timeout_seconds"]
    if type(timeout) is not int or not 1 <= timeout <= 1800:
        raise ValueError("Invalid timeout")
    attempts = task["max_attempts"]
    if type(attempts) is not int or not 1 <= attempts <= 3:
        raise ValueError("Invalid attempt budget")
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
