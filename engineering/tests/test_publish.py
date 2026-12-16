import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.publish import draft_command, publish_draft, push_command, remote_allowed

HEAD = "c" * 40
BASE = "b" * 40


def completed(code, stdout=""):
    return SimpleNamespace(returncode=code, stdout=stdout, stderr="")


def identity_runner(calls, extra, auth_code=0):
    def runner(command, cwd):
        calls.append(list(command))
        if command[:3] == ["git", "remote", "get-url"]:
            return completed(0, "https://github.com/hunglab/llm-wiki.git\n")
        if command[:3] == ["gh", "repo", "view"]:
            return completed(0, json.dumps({"nameWithOwner": "hunglab/llm-wiki"}))
        if command[:2] == ["git", "rev-parse"] and "origin/main" in command:
            return completed(0, BASE + "\n")
        if command[:2] == ["git", "rev-parse"]:
            return completed(0, HEAD + "\n")
        if command[:3] == ["gh", "auth", "status"]:
            return completed(auth_code, "")
        if auth_code != 0:
            raise AssertionError(command)
        if command[:3] == ["git", "push", "-u"]:
            return completed(0)
        if command[:3] == ["git", "ls-remote", "origin"]:
            return completed(0, HEAD + "\t" + command[-1] + "\n")
        return extra(command, cwd)
    return runner


class PublishTests(unittest.TestCase):
    def test_draft_command_shape(self):
        argv = draft_command("harness/WIKI-001", "[harness] WIKI-001", "body")
        self.assertEqual(argv[:3], ["gh", "pr", "create"])
        self.assertIn("--draft", argv)
        self.assertIn("--repo", argv)
        self.assertIn("hunglab/llm-wiki", argv)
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

        def extra(command, cwd):
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-001", "title", "body", HEAD, BASE, runner=identity_runner(calls, extra, auth_code=1))
        self.assertFalse(result["ok"])
        self.assertFalse(any(command[:3] == ["git", "push", "-u"] for command in calls))
        self.assertNotIn("merge", json.dumps(calls))

    def test_unexpected_remote_does_not_push(self):
        calls = []

        def runner(command, cwd):
            calls.append(list(command))
            if command[:3] == ["git", "remote", "get-url"]:
                return completed(0, "https://github.com/other/repo.git\n")
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-001", "title", "body", HEAD, BASE, runner=runner)
        self.assertFalse(result["ok"])
        self.assertFalse(result["pushed"])
        self.assertFalse(any(command[:2] == ["git", "push"] for command in calls))
        self.assertFalse(remote_allowed("https://github.com/other/repo.git"))

    def test_created_pr_must_match_head(self):
        calls = []

        def extra(command, cwd):
            if command[:3] == ["gh", "pr", "create"]:
                self.assertIn("--repo", command)
                self.assertIn("hunglab/llm-wiki", command)
                return completed(0, "https://github.com/hunglab/llm-wiki/pull/2\n")
            if command[:3] == ["gh", "pr", "view"]:
                self.assertIn("--repo", command)
                payload = {
                    "url": "https://github.com/hunglab/llm-wiki/pull/2",
                    "isDraft": True,
                    "headRefOid": "d" * 40,
                    "baseRefName": "main",
                    "baseRefOid": BASE,
                    "headRepositoryOwner": {"login": "hunglab"},
                    "headRepository": {"name": "llm-wiki"},
                }
                return completed(0, json.dumps(payload))
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-002", "[harness] WIKI-002", "report", HEAD, BASE, runner=identity_runner(calls, extra))
        self.assertFalse(result["ok"])
        self.assertNotEqual(result["ci_status"], "PASS")

    def test_empty_checks_are_not_success(self):
        def extra(command, cwd):
            if command[:3] == ["gh", "pr", "create"]:
                return completed(0)
            if command[:3] == ["gh", "pr", "view"]:
                payload = {
                    "url": "https://github.com/hunglab/llm-wiki/pull/2",
                    "isDraft": True,
                    "headRefOid": HEAD,
                    "baseRefName": "main",
                    "baseRefOid": BASE,
                    "headRepositoryOwner": {"login": "hunglab"},
                    "headRepository": {"name": "llm-wiki"},
                }
                return completed(0, json.dumps(payload))
            if command[:2] == ["gh", "api"]:
                return completed(0, json.dumps({"check_runs": []}))
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-002", "[harness] WIKI-002", "report", HEAD, BASE, runner=identity_runner([], extra))
        self.assertTrue(result["ok"])
        self.assertTrue(result["is_draft"])
        self.assertEqual(result["ci_status"], "FAIL")
        self.assertNotEqual(result["ci_status"], "PASS")

    def test_pending_checks_stay_pending(self):
        def extra(command, cwd):
            if command[:3] == ["gh", "pr", "create"]:
                return completed(0)
            if command[:3] == ["gh", "pr", "view"]:
                payload = {
                    "url": "https://github.com/hunglab/llm-wiki/pull/3",
                    "isDraft": True,
                    "headRefOid": HEAD,
                    "baseRefName": "main",
                    "baseRefOid": BASE,
                    "headRepositoryOwner": {"login": "hunglab"},
                    "headRepository": {"name": "llm-wiki"},
                }
                return completed(0, json.dumps(payload))
            if command[:2] == ["gh", "api"]:
                payload = {"check_runs": [{"name": "unit", "status": "IN_PROGRESS", "conclusion": "", "head_sha": HEAD}]}
                return completed(0, json.dumps(payload))
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-003", "[harness] WIKI-003", "report", HEAD, BASE, runner=identity_runner([], extra))
        self.assertEqual(result["ci_status"], "PENDING")
        self.assertNotEqual(result["ci_status"], "PASS")

    def test_push_url_must_be_allowlisted(self):
        calls = []

        def runner(command, cwd):
            calls.append(list(command))
            if command[:4] == ["git", "remote", "get-url", "--push"]:
                return completed(0, "https://github.com/other/repo.git\n")
            if command[:3] == ["git", "remote", "get-url"]:
                return completed(0, "https://github.com/hunglab/llm-wiki.git\n")
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-004", "title", "body", HEAD, BASE, runner=runner)
        self.assertFalse(result["ok"])
        self.assertFalse(result["pushed"])
        self.assertFalse(any(command[:2] == ["git", "push"] for command in calls))

    def test_expected_base_blocks_push(self):
        calls = []

        def runner(command, cwd):
            calls.append(list(command))
            if command[:3] == ["git", "remote", "get-url"]:
                return completed(0, "https://github.com/hunglab/llm-wiki.git\n")
            if command[:3] == ["gh", "repo", "view"]:
                return completed(0, json.dumps({"nameWithOwner": "hunglab/llm-wiki"}))
            if command[:2] == ["git", "rev-parse"] and "origin/main" in command:
                return completed(0, "d" * 40 + "\n")
            if command[:2] == ["git", "rev-parse"]:
                return completed(0, HEAD + "\n")
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-005", "title", "body", HEAD, BASE, runner=runner)
        self.assertFalse(result["ok"])
        self.assertFalse(any(command[:2] == ["git", "push"] for command in calls))

    def test_pushed_sha_must_match_before_create(self):
        calls = []

        def runner(command, cwd):
            calls.append(list(command))
            if command[:3] == ["git", "remote", "get-url"]:
                return completed(0, "https://github.com/hunglab/llm-wiki.git\n")
            if command[:3] == ["gh", "repo", "view"]:
                return completed(0, json.dumps({"nameWithOwner": "hunglab/llm-wiki"}))
            if command[:2] == ["git", "rev-parse"] and "origin/main" in command:
                return completed(0, BASE + "\n")
            if command[:2] == ["git", "rev-parse"]:
                return completed(0, HEAD + "\n")
            if command[:3] == ["gh", "auth", "status"]:
                return completed(0)
            if command[:3] == ["git", "push", "-u"]:
                return completed(0)
            if command[:3] == ["git", "ls-remote", "origin"]:
                return completed(0, ("a" * 40) + "\t" + command[-1] + "\n")
            raise AssertionError(command)

        result = publish_draft(Path("."), Path("."), "harness/WIKI-006", "title", "body", HEAD, BASE, runner=runner)
        self.assertFalse(result["ok"])
        self.assertTrue(result["pushed"])
        self.assertFalse(any(command[:3] == ["gh", "pr", "create"] for command in calls))


if __name__ == "__main__":
    unittest.main()
