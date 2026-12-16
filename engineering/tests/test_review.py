import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.review import envelope, parse_review

ACCEPTANCE = [
    {"id": "AC-1", "statement": "Documented", "check": "reviewer"},
    {"id": "AC-2", "statement": "Changed", "check": "diff_nonempty"},
]


def payload(**overrides):
    value = {
        "verdict": "PASS",
        "criteria": [
            {"id": "AC-1", "status": "PASS", "evidence": "The README names the harness"},
            {"id": "AC-2", "status": "PASS", "evidence": "README.md changed"},
        ],
        "blockers": [],
    }
    value.update(overrides)
    return value


class ReviewTests(unittest.TestCase):
    def test_accepts_exact_object(self):
        parsed = parse_review(envelope(payload()), ACCEPTANCE)
        self.assertEqual(parsed["verdict"], "PASS")

    def test_accepts_single_fence(self):
        fenced = "```json\n" + json.dumps(payload()) + "\n```"
        stdout = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": fenced})
        self.assertEqual(parse_review(stdout, ACCEPTANCE)["verdict"], "PASS")

    def test_rejects_prose(self):
        text = "Looks good.\n" + json.dumps(payload())
        stdout = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": text})
        with self.assertRaises(ValueError):
            parse_review(stdout, ACCEPTANCE)

    def test_rejects_disagreement(self):
        bad = payload()
        bad["criteria"][0]["status"] = "FAIL"
        with self.assertRaises(ValueError):
            parse_review(envelope(bad), ACCEPTANCE)

    def test_rejects_missing_criterion(self):
        bad = payload()
        bad["criteria"] = bad["criteria"][:1]
        with self.assertRaises(ValueError):
            parse_review(envelope(bad), ACCEPTANCE)

    def test_rejects_error_envelope(self):
        stdout = json.dumps({"type": "result", "subtype": "error", "is_error": True, "result": "{}"})
        with self.assertRaises(ValueError):
            parse_review(stdout, ACCEPTANCE)


if __name__ == "__main__":
    unittest.main()
