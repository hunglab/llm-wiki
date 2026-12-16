"""Strict reviewer output checks. Invalid output is a failure."""
import json
import re

FENCE = re.compile(r"^```(?:json)?\n(.*)\n```$", re.DOTALL)
REVIEW_FIELDS = {"verdict", "criteria", "blockers"}
ITEM_FIELDS = {"id", "status", "evidence"}


def assistant_text(stdout):
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("Cursor envelope was not JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("Cursor envelope was not an object")
    if data.get("type") != "result" or data.get("subtype") != "success" or data.get("is_error") is not False:
        raise ValueError("Cursor envelope was not a successful result")
    result = data.get("result")
    if not isinstance(result, str):
        raise ValueError("Cursor result text missing")
    return result


def strict_object(text):
    stripped = text.strip()
    fenced = FENCE.fullmatch(stripped)
    raw = fenced.group(1).strip() if fenced else stripped
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Reviewer output was not a JSON object") from exc
    if not isinstance(payload, dict):
        raise ValueError("Reviewer output was not a JSON object")
    return payload


def validate_review(payload, acceptance):
    if not isinstance(payload, dict) or set(payload) != REVIEW_FIELDS:
        raise ValueError("Reviewer object fields are invalid")
    if payload["verdict"] not in {"PASS", "FAIL"}:
        raise ValueError("Reviewer verdict is invalid")
    blockers = payload["blockers"]
    if not isinstance(blockers, list) or not all(isinstance(item, str) and item.strip() and len(item) <= 300 for item in blockers):
        raise ValueError("Reviewer blockers are invalid")
    items = payload["criteria"]
    expected = [item["id"] for item in acceptance]
    if not isinstance(items, list) or [item.get("id") if isinstance(item, dict) else None for item in items] != expected:
        raise ValueError("Reviewer criteria do not match the task")
    for item in items:
        if set(item) != ITEM_FIELDS or item["status"] not in {"PASS", "FAIL"}:
            raise ValueError("Reviewer criterion is invalid")
        evidence = item["evidence"]
        if not isinstance(evidence, str) or not evidence.strip() or len(evidence) > 500 or "\n" in evidence:
            raise ValueError("Reviewer evidence is invalid")
    passed = all(item["status"] == "PASS" for item in items)
    if payload["verdict"] == "PASS" and (not passed or blockers):
        raise ValueError("PASS verdict contradicts the criteria")
    if payload["verdict"] == "FAIL" and passed and not blockers:
        raise ValueError("FAIL verdict contradicts the criteria")
    return payload


def parse_review(stdout, acceptance):
    return validate_review(strict_object(assistant_text(stdout)), acceptance)


def envelope(payload):
    return json.dumps({
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": json.dumps(payload),
    })
