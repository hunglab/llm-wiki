"""Approval provenance. A self-asserted JSON field is not authentication."""
import json
import subprocess

from engineering.gates import gate
from engineering.protocol import task_digest


def provenance_gate(task, repo, lookup=None):
    provenance = task["approval"].get("provenance")
    if not isinstance(provenance, dict) or provenance.get("kind") in {None, "local"}:
        return gate("approval_provenance", "FAIL", "local task approval is unauthenticated")
    if provenance.get("digest") != task_digest(task):
        return gate("approval_provenance", "FAIL", "approval digest does not match the task")
    if provenance.get("repository") != "hunglab/llm-wiki":
        return gate("approval_provenance", "FAIL", "approval repository is not allowlisted")
    kind = provenance["kind"]
    if kind in {"github_issue", "github_pr"}:
        if lookup is None:
            return gate("approval_provenance", "NOT_IMPLEMENTED", "approval lookup was not executed")
        record = lookup(provenance)
        if not isinstance(record, dict):
            return gate("approval_provenance", "NOT_IMPLEMENTED", "approval lookup returned no record")
        labels = record.get("labels") or []
        if "harness-approved" not in labels:
            return gate("approval_provenance", "FAIL", "approval record is missing harness-approved")
        body = record.get("body") if isinstance(record.get("body"), str) else ""
        if provenance["digest"] not in body:
            return gate("approval_provenance", "FAIL", "approval record does not contain the task digest")
        if record.get("repository") != "hunglab/llm-wiki":
            return gate("approval_provenance", "FAIL", "approval record repository mismatch")
        return gate("approval_provenance", "PASS", kind + " matches the task digest")
    if kind == "task_commit":
        return _task_commit(task, repo, provenance)
    return gate("approval_provenance", "FAIL", "unsupported approval provenance")


def _task_commit(task, repo, provenance):
    ancestor = _git(repo, ["merge-base", "--is-ancestor", provenance["sha"], "origin/main"])
    if ancestor.returncode != 0:
        return gate("approval_provenance", "FAIL", "task commit is not on origin/main")
    shown = _git(repo, ["show", provenance["sha"] + ":" + provenance["path"]])
    if shown.returncode != 0:
        return gate("approval_provenance", "FAIL", "task commit does not contain the task file")
    try:
        committed = json.loads(shown.stdout)
    except json.JSONDecodeError:
        return gate("approval_provenance", "FAIL", "committed task file is not JSON")
    if task_digest(committed) != provenance["digest"] or task_digest(task) != provenance["digest"]:
        return gate("approval_provenance", "FAIL", "committed task does not match the running task")
    return gate("approval_provenance", "PASS", "task commit on origin/main matches the digest")


def _git(repo, args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
