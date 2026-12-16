import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.publish import draft_command, publish_draft, push_command


def completed(code, stdout=""):
    return SimpleNamespace(returncode=code, stdout=stdout, stderr="")


class PublishTests(unittest.TestCase):
    def test_draft_command_shape(self):
        argv = draft_command("harness/WIKI-001", "[harness] WIKI-001", "body")
        self.assertEqual(argv[:4], ["gh", "pr", "create", "--draft"])
        self.assertNotIn("merge", argv)
        self.assertNotIn("--force", argv)

    def test_refuses_main(self):
        with self.assertRaises(RuntimeError):
            draft_command("main", "title", "body")
        with self.assertRaises(RuntimeError):
            push_command("main")

    def test_refuses_secret_body(self):
        with self.assertRaises(RuntimeError):
            draft_command("harness/WIKI-001", "title", "leak ghp_" + ("b" * 36))

    def test_push_has_no_force(self):
        argv = push_command("harness/WIKI-004")
        self.assertEqual(argv, ["git", "push", "-u", "origin", "harness/WIKI-004"])

    def test_auth_failure_does_not_push(self):
        calls = []

        def runner(command, cwd):
            calls.append(command)
            return completed(1, "")

        result = publish_draft(Path("."), Path("."), "harness/WIKI-001", "title", "body", runner=runner)
        self.assertFalse(result["ok"])
        self.assertEqual(calls, [["gh", "auth", "status"]])
        self.assertNotIn("merge", json.dumps(calls))

    def test_create_and_read_empty_checks(self):
        calls = []

        def runner(command, cwd):
            calls.append(list(command))
            if command[:3] == ["gh", "auth", "status"]:
                return completed(0)
            if command[:3] == ["git", "push", "-u"]:
                return completed(0)
            if command[:3] == ["gh", "pr", "create"]:
                return completed(0, "https://github.com/example/llm-wiki/pull/2\n")
            if command[:3] == ["gh", "pr", "view"]:
                payload = {"url": "https://github.com/example/llm-wiki/pull/2", "isDraft": True, "statusCheckRollup": [], "state": "OPEN"}
                return completed(0, json.dumps(payload))
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-002", "[harness] WIKI-002", "report", runner=runner)
        self.assertTrue(result["ok"])
        self.assertTrue(result["is_draft"])
        self.assertEqual(result["ci_status"], "NOT_APPLICABLE")
        self.assertTrue(result["pushed"])
        self.assertFalse(any("merge" in part for command in calls for part in command))

    def test_pending_checks_stay_pending(self):
        def runner(command, cwd):
            if command[:3] == ["gh", "pr", "view"]:
                payload = {
                    "url": "https://github.com/example/llm-wiki/pull/3",
                    "isDraft": True,
                    "statusCheckRollup": [{"name": "unit", "status": "IN_PROGRESS", "conclusion": ""}],
                }
                return completed(0, json.dumps(payload))
            return completed(0)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-003", "[harness] WIKI-003", "report", runner=runner)
        self.assertEqual(result["ci_status"], "PENDING")
        self.assertNotEqual(result["ci_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
