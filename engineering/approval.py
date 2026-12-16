"""Approval provenance. A self-asserted JSON field is not authentication."""
import json
import re
import subprocess

from engineering.gates import gate
from engineering.protocol import task_digest

ALLOWED_ACTOR = "hunglab"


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
        if record.get("repository") != "hunglab/llm-wiki":
            return gate("approval_provenance", "FAIL", "approval record repository mismatch")
        if not _actor_bound(record, provenance["digest"]):
            return gate("approval_provenance", "FAIL", "allowlisted actor did not authorize this exact task digest")
        return gate("approval_provenance", "PASS", ALLOWED_ACTOR + " authorized the exact task digest")
    if kind == "task_commit":
        return _task_commit(task, repo, provenance)
    return gate("approval_provenance", "FAIL", "unsupported approval provenance")


def _exact_digest(text, digest):
    if not isinstance(text, str) or not isinstance(digest, str):
        return False
    return re.search(r"(?<![0-9a-fA-F])" + re.escape(digest) + r"(?![0-9a-fA-F])", text) is not None


def _actor_bound(record, digest):
    if record.get("actor") == ALLOWED_ACTOR and _exact_digest(record.get("body"), digest):
        return True
    comments = record.get("comments")
    if not isinstance(comments, list):
        return False
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        if comment.get("actor") == ALLOWED_ACTOR and _exact_digest(comment.get("body"), digest):
            return True
    return False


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
