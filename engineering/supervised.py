"""Owner confirmations. Unattended execution stays disabled."""
from engineering.protocol import task_digest

UNVERIFIED = "An unverified sandbox has not been shown to hold. This run is not isolated."
LIMITATIONS = (
    "Git worktrees are not a security sandbox.",
    UNVERIFIED,
    "Unattended execution is disabled.",
    "The harness does not merge and does not create release tags.",
    "Publishing requires a second confirmation of the exact head SHA and the exact base SHA.",
    "Automated publication is disabled until approval semantics, remote verification, and execution isolation are resolved.",
    "A structural wiki check is not an evaluation result.",
)
REPORT_LIMITATIONS = tuple(item for item in LIMITATIONS if item != UNVERIFIED)


def execution_budget(task):
    return str(task["max_attempts"]) + " attempts, " + str(task["timeout_seconds"]) + " seconds each"


def format_brief(task):
    digest = task_digest(task)
    lines = [
        "Supervised execution",
        "Task: " + task["id"],
        "Objective: " + task["objective"],
        "Allowed paths: " + ", ".join(task["scope"]["allowed"]),
        "Base SHA: " + task["base_sha"],
        "Execution budget: " + execution_budget(task),
        "Task digest: " + digest,
        "Security limitations:",
    ]
    lines.extend("- " + item for item in LIMITATIONS)
    lines.append("Type the task digest to confirm execution.")
    return "\n".join(lines), digest


def judge_confirmation(confirmation, digest, interactive):
    if not interactive:
        return False, "non-interactive execution is refused"
    if not isinstance(confirmation, str) or not confirmation.strip():
        return False, "missing confirmation"
    if confirmation.strip() != digest:
        return False, "confirmation does not match the task digest"
    return True, "owner confirmed the exact task digest"


def judge_publication(confirmation, head, base):
    expected = ""
    if isinstance(head, str) and isinstance(base, str):
        expected = head + " " + base
    if not isinstance(confirmation, str) or not confirmation.strip():
        return False, "missing publication confirmation"
    if not expected or confirmation.strip() != expected:
        return False, "publication confirmation did not match the head and base; push cancelled"
    return True, "owner confirmed the exact head SHA and base SHA"


def classify_execution(state, confirmed, sandbox_status):
    """Separate supervised, checked, blocked, and isolated. An unverified sandbox is never isolated."""
    success = state in {"checked", "passed", "published_unverified"}
    if success and confirmed and sandbox_status == "PASS":
        return "isolated"
    if confirmed and (success or state == "exhausted"):
        return "supervised"
    if state == "checked":
        return "checked"
    return "blocked"


def format_handoff(head, base, diff, gates):
    lines = [
        "Execution stopped before git push.",
        "Head SHA: " + (head or ""),
        "Base SHA: " + (base or ""),
        "Gates:",
    ]
    for item in gates:
        lines.append("- " + item["name"] + ": " + item["status"])
    lines.extend([
        "Diff:",
        diff or "(empty)",
        "Publication is separate. Nothing has been pushed.",
    ])
    return "\n".join(lines)


def format_local_handoff(head, base, diff, gates, branch, package):
    return "\n".join([
        format_handoff(head, base, diff, gates),
        "Local branch retained: " + (branch or ""),
        "Review package: " + (package or ""),
        "Review the retained branch and the package locally. Publishing is a manual follow-up.",
        "Automated publication is disabled until approval semantics, remote verification, and execution isolation are resolved.",
    ])


def format_publish_prompt(head, base, diff, gates):
    return "\n".join([
        format_handoff(head, base, diff, gates),
        "Type the head SHA and the base SHA, separated by one space, to open a draft pull request.",
        "A mismatch cancels the push. Merge and release tags stay manual.",
    ])
