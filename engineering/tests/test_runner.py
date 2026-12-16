import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.protocol import task_digest
from engineering.review import envelope
from engineering.runner import Machine, Result, execute as execute_raw, reset_worktree, run_bounded


def execute(*args, **kwargs):
    kwargs.setdefault("gate_runner", lambda name, _root: Result(0, False, "", ""))
    if kwargs.get("supervised", True):
        kwargs.setdefault("supervised", True)
        kwargs.setdefault("interactive", True)
        if args and "confirmation" not in kwargs:
            try:
                kwargs["confirmation"] = task_digest(args[0])
            except (TypeError, ValueError, KeyError):
                kwargs["confirmation"] = ""
        if kwargs.get("publish"):
            kwargs.setdefault("publish_confirmer", lambda head, base, _diff, _gates: head + " " + base)
    return execute_raw(*args, **kwargs)


SANDBOX_OK = {
    "attempted": True,
    "inside_write": "allowed",
    "outside_write": "denied",
    "reviewer_write": "denied",
    "forbidden_read": "denied",
}


def authorize(sample):
    sample = dict(sample)
    sample["approval"] = dict(sample["approval"])
    sample["approval"]["provenance"] = {
        "kind": "github_issue",
        "repository": "hunglab/llm-wiki",
        "number": 1,
        "digest": "0" * 64,
    }
    sample["approval"]["provenance"]["digest"] = task_digest(sample)
    return sample


def approved_record(prov):
    return {
        "labels": ["harness-approved"],
        "body": "approved " + prov["digest"],
        "actor": "hunglab",
        "comments": [],
        "repository": "hunglab/llm-wiki",
    }

BASE_TASK = {
    "id": "WIKI-001",
    "objective": "Append one public line to the README",
    "approval": {
        "approver": "owner",
        "approved_at": "2026-12-16T08:00:00Z",
        "decision": "approved",
        "statement": "Low-risk fixture",
    },
    "acceptance": [
        {"id": "AC-1", "statement": "README has a harness note", "check": "reviewer"},
        {"id": "AC-2", "statement": "The diff is non-empty", "check": "diff_nonempty"},
    ],
    "scope": {"allowed": ["README.md"]},
    "gates": {"required": ["harness_unit"]},
    "timeout_seconds": 30,
    "max_attempts": 3,
}


def init_repo():
    root = Path(tempfile.mkdtemp(prefix="harness-repo-"))
    os.environ.setdefault("GIT_AUTHOR_NAME", "Harness Test")
    os.environ.setdefault("GIT_AUTHOR_EMAIL", "harness@example.com")
    os.environ.setdefault("GIT_COMMITTER_NAME", "Harness Test")
    os.environ.setdefault("GIT_COMMITTER_EMAIL", "harness@example.com")
    env = os.environ.copy()
    subprocess.check_call(["git", "init", "-b", "main"], cwd=root, stdout=subprocess.DEVNULL)
    (root / "README.md").write_text("hello\n", encoding="utf-8")
    (root / ".gitignore").write_text(".env\n__pycache__/\n*.pyc\n", encoding="utf-8")
    subprocess.check_call(["git", "add", "README.md", ".gitignore"], cwd=root)
    subprocess.check_call(["git", "commit", "-m", "init"], cwd=root, stdout=subprocess.DEVNULL, env=env)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    return root, sha


def task(sha, **overrides):
    value = dict(BASE_TASK)
    value["base_sha"] = sha
    value["approval"] = dict(BASE_TASK["approval"])
    value["acceptance"] = [dict(item) for item in BASE_TASK["acceptance"]]
    value["scope"] = {"allowed": list(BASE_TASK["scope"]["allowed"])}
    value.update(overrides)
    return value


def passing_review(_workspace, _prompt, _timeout):
    payload = {
        "verdict": "PASS",
        "criteria": [
            {"id": "AC-1", "status": "PASS", "evidence": "README mentions the harness"},
            {"id": "AC-2", "status": "PASS", "evidence": "README.md changed"},
        ],
        "blockers": [],
    }
    return Result(0, False, envelope(payload), "")


def edit_readme(_workspace, _prompt, _timeout):
    path = Path(_workspace) / "README.md"
    path.write_text(path.read_text(encoding="utf-8") + "harness note\n", encoding="utf-8")
    return Result(0, False, "", "")


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        keys = ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")
        cls._saved = {key: os.environ.get(key) for key in keys}
        os.environ["GIT_AUTHOR_NAME"] = "Harness Test"
        os.environ["GIT_AUTHOR_EMAIL"] = "harness@example.com"
        os.environ["GIT_COMMITTER_NAME"] = "Harness Test"
        os.environ["GIT_COMMITTER_EMAIL"] = "harness@example.com"

    @classmethod
    def tearDownClass(cls):
        for key, value in cls._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def repo(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        return root, sha

    def test_low_risk_pilot(self):
        root, sha = self.repo()
        published = []
        report = execute(task(sha), root, edit_readme, passing_review, publisher=published.append, publish=False)
        blob = json.dumps(report)
        self.assertEqual(report["state"], "checked")
        self.assertEqual(published, [])
        self.assertEqual(report["publish_url"], "")
        self.assertNotIn("stdout", blob)
        self.assertIn("Git worktrees are not a security sandbox.", report["limitations"])
        by_name = {item["name"]: item["status"] for item in report["gates"]}
        self.assertEqual(by_name["scope"], "PASS")
        self.assertEqual(by_name["review"], "PASS")
        self.assertEqual(by_name["approval_provenance"], "FAIL")
        self.assertEqual(by_name["harness_unit"], "PASS")
        self.assertEqual(by_name["wiki_integrity"], "NOT_APPLICABLE")
        self.assertEqual(by_name["sandbox_enforcement"], "NOT_IMPLEMENTED")
        self.assertIn("not an isolated run", " ".join(report["limitations"]))
        self.assertEqual(by_name["publish"], "NOT_APPLICABLE")
        self.assertEqual(by_name["ci"], "NOT_APPLICABLE")
        self.assertNotIn("PASS", [item["status"] for item in report["gates"] if item["evidence"] == "not run"])
        self.assertTrue(report["head_sha"])
        subprocess.check_call(["git", "cat-file", "-e", report["head_sha"]], cwd=root)
        self.assertEqual(
            subprocess.check_output(["git", "rev-parse", "refs/heads/harness/WIKI-001"], cwd=root, text=True).strip(),
            report["head_sha"],
        )
        self.assertEqual((root / "README.md").read_text(encoding="utf-8"), "hello\n")

    def test_publish_after_verification(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def publisher(_ctx):
            calls["n"] += 1
            return {"ok": True, "url": "https://example.test/pull/7", "is_draft": True, "ci_status": "PASS", "ci_evidence": "required check succeeded for the published head", "pushed": False}

        report = execute(task(sha), root, edit_readme, passing_review, publisher=publisher, publish=True)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["publish_url"], "")
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["approval_provenance"], "FAIL")

    def test_pending_ci_is_not_passed(self):
        root, sha = self.repo()

        def publisher(_ctx):
            return {"ok": True, "url": "https://example.test/pull/8", "is_draft": True, "ci_status": "PENDING", "ci_evidence": "required check is still running", "pushed": False}

        report = execute(
            authorize(task(sha)),
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            sandbox_evidence=SANDBOX_OK,
            approval_lookup=approved_record,
        )
        self.assertEqual(report["state"], "published_unverified")
        self.assertNotEqual(report["state"], "passed")

    def test_protected_write_does_not_retry_or_publish(self):
        root, sha = self.repo()
        calls = {"n": 0, "published": 0}

        def worker(workspace, _prompt, _timeout):
            calls["n"] += 1
            (Path(workspace) / "AGENTS.md").write_text("nope\n", encoding="utf-8")
            return Result(0, False, "", "")

        def publisher(_ctx):
            calls["published"] += 1
            raise AssertionError("publisher must not run")

        report = execute(task(sha), root, worker, passing_review, publisher=publisher, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(calls["n"], 1)
        self.assertEqual(calls["published"], 0)
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["protected"], "FAIL")
        self.assertFalse((root / "AGENTS.md").exists())

    def test_timeout_then_success_uses_budget(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def worker(workspace, _prompt, _timeout):
            calls["n"] += 1
            if calls["n"] < 3:
                return Result(-1, True, "", "")
            return edit_readme(workspace, _prompt, _timeout)

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(report["attempts_used"], 3)
        self.assertEqual(report["state"], "checked")

    def test_budget_exhausted(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def worker(_workspace, _prompt, _timeout):
            calls["n"] += 1
            return Result(1, False, "", "")

        report = execute(task(sha, max_attempts=3), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(report["state"], "exhausted")
        self.assertLessEqual(report["attempts_used"], 3)

    def test_invalid_review_does_not_publish(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def publisher(_ctx):
            calls["n"] += 1
            return {"ok": True, "url": "https://example.test/pull/9", "is_draft": True, "ci_status": "PASS", "ci_evidence": "ok", "pushed": False}

        def reviewer(_workspace, _prompt, _timeout):
            return Result(0, False, "not json", "")

        report = execute(task(sha, max_attempts=1), root, edit_readme, reviewer, publisher=publisher, publish=True)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "exhausted")
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["review"], "FAIL")

    def test_reviewer_edit_blocks(self):
        root, sha = self.repo()

        def reviewer(workspace, _prompt, _timeout):
            (Path(workspace) / "README.md").write_text("reviewer wrote this\n", encoding="utf-8")
            return passing_review(workspace, _prompt, _timeout)

        report = execute(task(sha, max_attempts=3), root, edit_readme, reviewer, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["attempts_used"], 1)
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["reviewer_workspace"], "FAIL")

    def test_secret_blocks_without_echo(self):
        root, sha = self.repo()
        token = "ghp_" + ("c" * 36)

        def worker(workspace, _prompt, _timeout):
            (Path(workspace) / "README.md").write_text("hello\n" + token + "\n", encoding="utf-8")
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertNotIn(token, json.dumps(report))
        self.assertEqual(report["attempts_used"], 1)

    def test_private_marker_blocks(self):
        root, sha = self.repo()

        def worker(workspace, _prompt, _timeout):
            (Path(workspace) / "README.md").write_text("see personal-research-wiki\n", encoding="utf-8")
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(report["state"], "blocked")
        self.assertNotIn("personal-research-wiki", json.dumps(report))

    def test_ignored_secret_file_blocks(self):
        root, sha = self.repo()

        def worker(workspace, _prompt, _timeout):
            (Path(workspace) / ".env").write_text("CURSOR_API_KEY=secret-value\n", encoding="utf-8")
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertNotIn("secret-value", json.dumps(report))
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["ignored_files"], "FAIL")

    def test_out_of_scope_retries_then_succeeds(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def worker(workspace, _prompt, _timeout):
            calls["n"] += 1
            if calls["n"] == 1:
                (Path(workspace) / "CHANGELOG.md").write_text("nope\n", encoding="utf-8")
            else:
                edit_readme(workspace, _prompt, _timeout)
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(report["state"], "checked")

    def test_controller_drift_blocks(self):
        root, sha = self.repo()

        def worker(workspace, _prompt, _timeout):
            (root / "sneak.md").write_text("x\n", encoding="utf-8")
            edit_readme(workspace, _prompt, _timeout)
            return Result(0, False, "", "")

        report = execute(task(sha, max_attempts=3), root, worker, passing_review, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["attempts_used"], 1)
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["controller_unchanged"], "FAIL")
        self.assertTrue((root / "sneak.md").exists())

    def test_hook_write_blocks_before_commit(self):
        root, sha = self.repo()

        def worker(workspace, _prompt, _timeout):
            common = subprocess.check_output(["git", "-C", workspace, "rev-parse", "--git-common-dir"], text=True).strip()
            common_path = Path(common)
            if not common_path.is_absolute():
                common_path = Path(workspace) / common_path
            hook = common_path / "hooks" / "pre-commit"
            hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            edit_readme(workspace, _prompt, _timeout)
            return Result(0, False, "", "")

        before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        report = execute(task(sha), root, worker, passing_review, publish=True)
        after = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        self.assertEqual(before, after)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["head_sha"], "")

    def test_unknown_base_does_not_call_worker(self):
        root, _sha = self.repo()
        calls = {"n": 0}

        def worker(*_args):
            calls["n"] += 1
            return Result(0, False, "", "")

        report = execute(task("b" * 40), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "failed")
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["base_sha"], "FAIL")

    def test_existing_branch_blocks(self):
        root, sha = self.repo()
        subprocess.check_call(["git", "branch", "harness/WIKI-001"], cwd=root)
        calls = {"n": 0}

        def worker(*_args):
            calls["n"] += 1
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "blocked")

    def test_baseline_test_failure_skips_worker(self):
        root, _sha = self.repo()
        tests = root / "engineering" / "tests"
        tests.mkdir(parents=True)
        (tests / "test_bad.py").write_text("import unittest\n\nclass T(unittest.TestCase):\n    def test_bad(self):\n        self.fail('baseline')\n", encoding="utf-8")
        subprocess.check_call(["git", "add", "engineering/tests/test_bad.py"], cwd=root)
        subprocess.check_call(["git", "commit", "-m", "bad test"], cwd=root, stdout=subprocess.DEVNULL)
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        calls = {"n": 0}

        def worker(*_args):
            calls["n"] += 1
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "failed")
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["unit_tests"], "FAIL")

    def test_symlink_escape_blocks(self):
        root, sha = self.repo()
        outside = root.parent / "outside.txt"
        outside.write_text("sentinel-do-not-leak\n", encoding="utf-8")
        self.addCleanup(outside.unlink, missing_ok=True)

        def worker(workspace, _prompt, _timeout):
            path = Path(workspace) / "README.md"
            path.unlink()
            path.symlink_to(outside)
            return Result(0, False, "", "")

        report = execute(task(sha), root, worker, passing_review, publish=True)
        self.assertEqual(report["state"], "blocked")
        self.assertNotIn("sentinel-do-not-leak", json.dumps(report))
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["protected"], "FAIL")

    def test_logged_out_worker_does_not_retry(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def worker(*_args):
            calls["n"] += 1
            return Result(1, False, "", "Not logged in")

        report = execute(task(sha), root, worker, passing_review, publish=False)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(report["state"], "blocked")

    def test_reset_refuses_main(self):
        root, sha = self.repo()
        (root / "README.md").write_text("hello\nchanged\n", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            reset_worktree(root, sha, "main")
        self.assertIn("changed", (root / "README.md").read_text(encoding="utf-8"))

    def test_subprocess_timeout(self):
        started = time.monotonic()
        result = run_bounded([sys.executable, "-c", "import time; time.sleep(30)"], Path("."), 1)
        self.assertTrue(result.timed_out)
        self.assertLess(time.monotonic() - started, 10)

    def test_illegal_transition(self):
        machine = Machine()
        with self.assertRaises(RuntimeError):
            machine.move("publish")


if __name__ == "__main__":
    unittest.main()
