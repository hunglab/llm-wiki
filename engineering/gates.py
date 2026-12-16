"""Deterministic gates. Status is never invented."""
STATUSES = ("PASS", "FAIL", "NOT_IMPLEMENTED", "NOT_APPLICABLE", "PENDING")


def gate(name, status, evidence):
    if status not in STATUSES:
        raise ValueError("Invalid gate status")
    from engineering.redact import redact
    text = redact(evidence).replace("\n", " ").strip()
    if len(text) > 300:
        text = text[:297] + "..."
    return {"name": name, "status": status, "evidence": text}


def require_pass(gates, names):
    by_name = {item["name"]: item["status"] for item in gates}
    missing = [name for name in names if name not in by_name]
    if missing:
        return False
    return all(by_name[name] == "PASS" for name in names)


def interpret_checks(rollup):
    """Map GitHub check rollup to a gate status. Pending is never PASS."""
    if rollup is None:
        return "NOT_IMPLEMENTED", "statusCheckRollup missing"
    if not isinstance(rollup, list):
        return "NOT_IMPLEMENTED", "statusCheckRollup has an unexpected type"
    if not rollup:
        return "NOT_APPLICABLE", "no checks reported"
    pending = False
    saw_success = False
    for check in rollup:
        if not isinstance(check, dict):
            return "NOT_IMPLEMENTED", "check entry is not an object"
        conclusion = str(check.get("conclusion") or "").upper()
        status = str(check.get("status") or "").upper()
        if conclusion in {"FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}:
            return "FAIL", "a check failed"
        if conclusion == "SUCCESS":
            saw_success = True
            continue
        if conclusion in {"SKIPPED", "NEUTRAL"}:
            continue
        if conclusion in {"", "NONE", "NULL"} and status in {"", "QUEUED", "IN_PROGRESS", "PENDING", "WAITING", "REQUESTED"}:
            pending = True
            continue
        return "NOT_IMPLEMENTED", "unrecognized check payload"
    if pending:
        return "PENDING", "checks still running"
    if not saw_success:
        return "NOT_APPLICABLE", "checks were skipped"
    return "PASS", "all completed checks succeeded"
