import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.cli import auth_gate, sandbox_gate


class CliBoundaryTests(unittest.TestCase):
    def test_logged_out_beats_email_label(self):
        item = auth_gate("User Email          Not logged in\n")
        self.assertEqual(item["status"], "FAIL")
        self.assertNotIn("@", item["evidence"])

    def test_disabled_sandbox_is_not_a_pass(self):
        item = sandbox_gate("disabled")
        self.assertEqual(item["status"], "NOT_IMPLEMENTED")
        self.assertNotEqual(item["status"], "PASS")

    def test_enabled_sandbox(self):
        self.assertEqual(sandbox_gate("enabled")["status"], "NOT_IMPLEMENTED")
        self.assertNotEqual(sandbox_gate("enabled")["status"], "PASS")

    def test_unknown_sandbox(self):
        self.assertEqual(sandbox_gate(None)["status"], "NOT_IMPLEMENTED")


if __name__ == "__main__":
    unittest.main()
