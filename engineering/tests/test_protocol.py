import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from protocol import validate, verify_scope

class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.task = dict(id="WIKI-001", objective="Improve documentation", base_sha="a"*40, allowed=["README.md"], max_attempts=3)

    def test_valid(self):
        self.assertEqual(validate(self.task), self.task)
        self.assertEqual(verify_scope(self.task, ["README.md"]), [])

    def test_protected(self):
        self.assertEqual(verify_scope(self.task, ["docs/schema.md"]), ["docs/schema.md"])

    def test_traversal(self):
        self.assertTrue(verify_scope(self.task, ["README.md/../AGENTS.md"]))

    def test_budget(self):
        self.task["max_attempts"] = True
        with self.assertRaises(ValueError):
            validate(self.task)

    def test_overlap(self):
        self.task["allowed"] = ["docs"]
        with self.assertRaises(ValueError):
            validate(self.task)
