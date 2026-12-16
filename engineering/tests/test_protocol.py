import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.protocol import validate, verify_scope

BASE = "a" * 40


def task(**overrides):
    value = {
        "id": "WIKI-001",
        "objective": "Improve the public README",
        "base_sha": BASE,
        "approval": {
            "approver": "owner",
            "approved_at": "2026-12-16T08:00:00Z",
            "decision": "approved",
            "statement": "Owner approved this fixture",
        },
        "acceptance": [
            {"id": "AC-1", "statement": "README mentions the harness", "check": "reviewer"},
            {"id": "AC-2", "statement": "The diff is non-empty", "check": "diff_nonempty"},
        ],
        "scope": {"allowed": ["README.md"]},
        "gates": {"required": ["harness_unit"]},
        "timeout_seconds": 60,
        "max_attempts": 3,
    }
    value.update(overrides)
    return value


class ProtocolTests(unittest.TestCase):
    def test_valid(self):
        loaded = validate(task())
        self.assertEqual(loaded["id"], "WIKI-001")
        self.assertEqual(verify_scope(loaded, ["README.md"]), [])

    def test_old_contract_rejected(self):
        with self.assertRaises(ValueError):
            validate({"id": "WIKI-001", "objective": "x", "base_sha": BASE, "allowed": ["README.md"], "max_attempts": 3})

    def test_protected_change(self):
        self.assertEqual(verify_scope(task(), ["docs/schema.md"]), ["docs/schema.md"])

    def test_traversal(self):
        self.assertEqual(verify_scope(task(), ["README.md/../AGENTS.md"]), ["README.md/../AGENTS.md"])

    def test_bool_budget_rejected(self):
        sample = task()
        sample["max_attempts"] = True
        with self.assertRaises(ValueError):
            validate(sample)

    def test_attempt_cap(self):
        sample = task()
        sample["max_attempts"] = 4
        with self.assertRaises(ValueError):
            validate(sample)

    def test_timeout_bounds(self):
        sample = task()
        sample["timeout_seconds"] = 0
        with self.assertRaises(ValueError):
            validate(sample)
        sample["timeout_seconds"] = True
        with self.assertRaises(ValueError):
            validate(sample)

    def test_scope_overlap(self):
        sample = task()
        sample["scope"] = {"allowed": ["docs"]}
        with self.assertRaises(ValueError):
            validate(sample)

    def test_unapproved(self):
        sample = task()
        sample["approval"]["decision"] = "pending"
        with self.assertRaises(ValueError):
            validate(sample)

    def test_unknown_check(self):
        sample = task()
        sample["acceptance"][0]["check"] = "shell"
        with self.assertRaises(ValueError):
            validate(sample)

    def test_git_path_denied(self):
        self.assertTrue(verify_scope(task(), [".git/config"]))

    def test_example_file(self):
        path = Path(__file__).resolve().parents[1] / "tasks" / "example.json"
        validate(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
