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


def interpret_checks(rollup, required_name="unit", head_sha=None):
    """Require one named successful check on the exact published head. Absence is not PASS."""
    if rollup is None:
        return "NOT_IMPLEMENTED", "statusCheckRollup missing"
    if not isinstance(rollup, list):
        return "NOT_IMPLEMENTED", "statusCheckRollup has an unexpected type"
    if not isinstance(required_name, str) or not required_name:
        return "NOT_IMPLEMENTED", "required CI check name is missing"
    if not isinstance(head_sha, str) or len(head_sha) != 40:
        return "NOT_IMPLEMENTED", "published head SHA is missing"
    if not rollup:
        return "FAIL", "no checks reported for the published head"
    matched = []
    for check in rollup:
        if not isinstance(check, dict):
            return "NOT_IMPLEMENTED", "check entry is not an object"
        if check.get("name") != required_name:
            continue
        sha = check.get("head_sha") or check.get("headSha") or ""
        if sha != head_sha:
            return "FAIL", "required check is not for the published head"
        matched.append(check)
    if not matched:
        return "FAIL", "required check was not reported for the published head"
    pending = False
    success = False
    for check in matched:
        conclusion = str(check.get("conclusion") or "").upper()
        status = str(check.get("status") or "").upper()
        if conclusion in {"FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}:
            return "FAIL", "required check failed"
        if conclusion in {"SKIPPED", "NEUTRAL"}:
            return "FAIL", "required check was skipped"
        if conclusion == "SUCCESS":
            success = True
            continue
        if conclusion in {"", "NONE", "NULL"} and status in {"", "QUEUED", "IN_PROGRESS", "PENDING", "WAITING", "REQUESTED"}:
            pending = True
            continue
        return "NOT_IMPLEMENTED", "unrecognized check payload"
    if pending:
        return "PENDING", "required check is still running"
    if success:
        return "PASS", "required check succeeded for the published head"
    return "NOT_IMPLEMENTED", "required check had no usable conclusion"
