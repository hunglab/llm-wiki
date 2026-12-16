"""Fail-closed task contract and path scope checks."""
import json
import re
import sys
from pathlib import PurePosixPath

PROTECTED = ("engineering", ".github", "docs/schema.md", "examples/fixtures", "AGENTS.md", "IMPLEMENTATION_PLAN.md")

def path_ok(path):
    return isinstance(path, str) and bool(path) and not path.startswith("/") and "\\" not in path and all(p not in ("", ".", "..") for p in path.split("/"))

def under(path, prefix):
    return path == prefix or path.startswith(prefix + "/")

def validate(task):
    if not isinstance(task, dict) or set(task) != {"id", "objective", "base_sha", "allowed", "max_attempts"}:
        raise ValueError("Invalid task fields")
    if not isinstance(task["id"], str) or not re.fullmatch(r"WIKI-[0-9]+", task["id"]):
        raise ValueError("Invalid task id")
    if not isinstance(task["objective"], str) or not task["objective"].strip():
        raise ValueError("Missing objective")
    if not isinstance(task["base_sha"], str) or not re.fullmatch(r"[0-9a-f]{40}", task["base_sha"]):
        raise ValueError("Pin an actual base commit")
    if type(task["max_attempts"]) is not int or not 1 <= task["max_attempts"] <= 3:
        raise ValueError("Invalid attempt budget")
    allowed = task["allowed"]
    if not isinstance(allowed, list) or not allowed or not all(path_ok(p) for p in allowed):
        raise ValueError("Invalid allowed paths")
    if any(under(p, q) or under(q, p) for p in allowed for q in PROTECTED):
        raise ValueError("Scope overlaps protected paths")
    return task

def verify_scope(task, changed):
    validate(task)
    return [p for p in changed if not path_ok(p) or any(under(p, q) for q in PROTECTED) or not any(under(p, q) for q in task["allowed"])]

if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            validate(json.load(f))
        print("Contract valid; execution not implemented")
    except (ValueError, OSError, IndexError) as exc:
        sys.exit(str(exc))
