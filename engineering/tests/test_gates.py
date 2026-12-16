import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.gates import gate, interpret_checks


class GateTests(unittest.TestCase):
    def test_pending_is_not_pass(self):
        status, _evidence = interpret_checks([{"status": "IN_PROGRESS", "conclusion": ""}])
        self.assertEqual(status, "PENDING")
        self.assertNotEqual(status, "PASS")

    def test_empty_checks_are_not_applicable(self):
        status, _evidence = interpret_checks([])
        self.assertEqual(status, "NOT_APPLICABLE")

    def test_missing_rollup_is_not_implemented(self):
        status, _evidence = interpret_checks(None)
        self.assertEqual(status, "NOT_IMPLEMENTED")

    def test_failure(self):
        status, _evidence = interpret_checks([{"status": "COMPLETED", "conclusion": "FAILURE"}])
        self.assertEqual(status, "FAIL")

    def test_success(self):
        status, _evidence = interpret_checks([{"status": "COMPLETED", "conclusion": "SUCCESS"}])
        self.assertEqual(status, "PASS")

    def test_skipped_only_is_not_success(self):
        status, _evidence = interpret_checks([{"status": "COMPLETED", "conclusion": "SKIPPED"}])
        self.assertEqual(status, "NOT_APPLICABLE")

    def test_unknown_status_rejected(self):
        with self.assertRaises(ValueError):
            gate("scope", "OK", "nope")

    def test_secret_redacted(self):
        item = gate("secrets", "FAIL", "ghp_" + ("a" * 36))
        self.assertNotIn("ghp_", item["evidence"])
        self.assertIn("[REDACTED]", item["evidence"])


if __name__ == "__main__":
    unittest.main()
