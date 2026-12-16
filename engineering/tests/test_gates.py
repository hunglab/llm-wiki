import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.gates import gate, interpret_checks


class GateTests(unittest.TestCase):
    def test_pending_is_not_pass(self):
        status, _evidence = interpret_checks(
            [{"name": "unit", "status": "IN_PROGRESS", "conclusion": "", "head_sha": "a" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "PENDING")
        self.assertNotEqual(status, "PASS")

    def test_empty_checks_are_not_success(self):
        status, _evidence = interpret_checks([], "unit", "a" * 40)
        self.assertEqual(status, "FAIL")
        self.assertNotEqual(status, "PASS")

    def test_missing_rollup_is_not_implemented(self):
        status, _evidence = interpret_checks(None, "unit", "a" * 40)
        self.assertEqual(status, "NOT_IMPLEMENTED")

    def test_failure(self):
        status, _evidence = interpret_checks(
            [{"name": "unit", "status": "COMPLETED", "conclusion": "FAILURE", "head_sha": "a" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "FAIL")

    def test_success_requires_name_and_sha(self):
        status, evidence = interpret_checks(
            [{"name": "unit", "status": "COMPLETED", "conclusion": "SUCCESS", "head_sha": "b" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "FAIL")
        self.assertNotEqual(status, "PASS")
        status, _evidence = interpret_checks(
            [{"name": "unit", "status": "COMPLETED", "conclusion": "SUCCESS", "head_sha": "a" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "PASS")
        self.assertIn("published head", _evidence)

    def test_skipped_only_is_not_success(self):
        status, _evidence = interpret_checks(
            [{"name": "unit", "status": "COMPLETED", "conclusion": "SKIPPED", "head_sha": "a" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "FAIL")
        self.assertNotEqual(status, "PASS")

    def test_success_without_sha_is_not_pass(self):
        status, _evidence = interpret_checks([{"name": "unit", "status": "COMPLETED", "conclusion": "SUCCESS"}])
        self.assertEqual(status, "NOT_IMPLEMENTED")
        self.assertNotEqual(status, "PASS")

    def test_unknown_status_rejected(self):
        with self.assertRaises(ValueError):
            gate("scope", "OK", "nope")

    def test_secret_redacted(self):
        item = gate("secrets", "FAIL", "ghp_" + ("a" * 36))
        self.assertNotIn("ghp_", item["evidence"])
        self.assertIn("[REDACTED]", item["evidence"])


if __name__ == "__main__":
    unittest.main()
