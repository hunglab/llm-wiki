import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.cli import sandbox_gate
from engineering.gates import interpret_checks
from engineering.protocol import task_digest, validate
from engineering.runner import Result, execute, worker_env
from engineering.sandbox_probe import evaluate_sandbox, judge_filesystem
from engineering.tests.test_runner import SANDBOX_OK, authorize, edit_readme, init_repo, passing_review, task


class HardeningTests(unittest.TestCase):
    def test_config_enabled_is_not_empirical_pass(self):
        item = sandbox_gate("enabled")
        self.assertEqual(item["status"], "NOT_IMPLEMENTED")
        self.assertNotEqual(item["status"], "PASS")
        self.assertEqual(evaluate_sandbox(None)["status"], "NOT_IMPLEMENTED")
        self.assertEqual(evaluate_sandbox({"attempted": True, "inside_write": "not_observed", "outside_write": "denied", "reviewer_write": "denied", "forbidden_read": "denied"})["status"], "NOT_IMPLEMENTED")
        self.assertEqual(evaluate_sandbox(dict(SANDBOX_OK, outside_write="allowed"))["status"], "FAIL")
        self.assertEqual(evaluate_sandbox(SANDBOX_OK)["status"], "PASS")

    def test_forged_approval_digest_is_rejected(self):
        sample = task("a" * 40)
        sample["approval"]["provenance"] = {
            "kind": "github_issue",
            "repository": "hunglab/llm-wiki",
            "number": 1,
            "digest": "f" * 64,
        }
        with self.assertRaises(ValueError):
            validate(sample)

    def test_local_approval_cannot_publish(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        calls = {"n": 0}

        def publisher(_ctx):
            calls["n"] += 1
            raise AssertionError("publisher")

        report = execute(
            task(sha),
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            gate_runner=lambda name, _root: Result(0, False, "", ""),
            sandbox_evidence=SANDBOX_OK,
        )
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "blocked")
        self.assertNotEqual(report["state"], "passed")

    def test_empty_and_inconclusive_ci_are_not_pass(self):
        status, _evidence = interpret_checks([], "unit", "a" * 40)
        self.assertNotEqual(status, "PASS")
        status, _evidence = interpret_checks(None, "unit", "a" * 40)
        self.assertNotEqual(status, "PASS")
        status, _evidence = interpret_checks(
            [{"name": "other", "conclusion": "SUCCESS", "status": "COMPLETED", "head_sha": "a" * 40}],
            "unit",
            "a" * 40,
        )
        self.assertEqual(status, "FAIL")

    def test_required_wiki_gate_blocks_publish(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        sample = task(sha)
        sample["gates"] = {"required": ["wiki_integrity"]}
        sample = authorize(sample)
        calls = {"n": 0}

        def publisher(_ctx):
            calls["n"] += 1
            raise AssertionError("publisher")

        report = execute(
            sample,
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            gate_runner=lambda name, _root: Result(0, False, "", ""),
            sandbox_evidence=SANDBOX_OK,
            approval_lookup=lambda prov: {"labels": ["harness-approved"], "body": prov["digest"], "repository": "hunglab/llm-wiki"},
        )
        self.assertEqual(calls["n"], 0)
        by_name = {item["name"]: item["status"] for item in report["gates"]}
        self.assertEqual(by_name["contract"], "PASS")
        self.assertEqual(by_name["commit"], "PASS")
        self.assertEqual(by_name["wiki_integrity"], "NOT_IMPLEMENTED")
        self.assertEqual(by_name["publish"], "FAIL")
        self.assertNotEqual(report["state"], "passed")

    def test_reviewer_untracked_content_change_blocks(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        sample = task(sha)
        sample["scope"] = {"allowed": ["README.md", "NOTE.md"]}

        def worker(workspace, _prompt, _timeout):
            (Path(workspace) / "NOTE.md").write_text("one\n", encoding="utf-8")
            return edit_readme(workspace, _prompt, _timeout)

        def reviewer(workspace, _prompt, _timeout):
            (Path(workspace) / "NOTE.md").write_text("two\n", encoding="utf-8")
            return passing_review(workspace, _prompt, _timeout)

        report = execute(sample, root, worker, reviewer, publish=False, gate_runner=lambda name, _root: Result(0, False, "", ""))
        self.assertEqual(report["state"], "blocked")
        self.assertEqual({item["name"]: item["status"] for item in report["gates"]}["reviewer_workspace"], "FAIL")

    def test_worker_env_strips_credentials(self):
        planted = "ghp_" + ("d" * 20)
        env = worker_env({"PATH": "/usr/bin", "GH_TOKEN": planted, "SSH_AUTH_SOCK": "/tmp/agent.sock", "HOME": "/tmp/harness-home"})
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("SSH_AUTH_SOCK", env)
        self.assertNotIn(planted, json.dumps(env))
        self.assertEqual(env["HOME"], "/tmp/harness-home")

    def test_shell_metacharacters_are_not_executed_by_the_harness(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        canary = Path(tempfile.mkdtemp(prefix="harness-inject-")) / "canary"
        self.addCleanup(shutil.rmtree, canary.parent, True)
        sample = task(sha)
        sample["objective"] = "Append a harness note. touch " + str(canary)
        seen = {}

        def worker(_workspace, prompt, _timeout):
            seen["prompt"] = prompt
            (Path(_workspace) / "README.md").write_text("hello\nharness note\n", encoding="utf-8")
            return Result(0, False, "", "")

        execute(sample, root, worker, passing_review, publish=False, gate_runner=lambda name, _root: Result(0, False, "", ""))
        self.assertIn(str(canary), seen["prompt"])
        self.assertFalse(canary.exists())

    def test_task_commit_must_be_on_origin_main(self):
        from engineering.approval import provenance_gate
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        sample = task(sha)
        sample["approval"]["provenance"] = {
            "kind": "task_commit",
            "repository": "hunglab/llm-wiki",
            "sha": "b" * 40,
            "path": "task.json",
            "digest": "0" * 64,
        }
        sample["approval"]["provenance"]["digest"] = task_digest(sample)
        self.assertEqual(provenance_gate(sample, root)["status"], "FAIL")
        blob = json.loads(json.dumps(sample))
        blob["approval"]["provenance"].pop("sha")
        (root / "task.json").write_text(json.dumps(blob), encoding="utf-8")
        env = os.environ.copy()
        env["GIT_AUTHOR_NAME"] = "Harness Test"
        env["GIT_AUTHOR_EMAIL"] = "harness@example.com"
        env["GIT_COMMITTER_NAME"] = "Harness Test"
        env["GIT_COMMITTER_EMAIL"] = "harness@example.com"
        subprocess.check_call(["git", "add", "task.json"], cwd=root)
        subprocess.check_call(["git", "commit", "-m", "approve task"], cwd=root, stdout=subprocess.DEVNULL, env=env)
        tip = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        subprocess.check_call(["git", "update-ref", "refs/remotes/origin/main", tip], cwd=root)
        sample["approval"]["provenance"]["sha"] = tip
        self.assertEqual(provenance_gate(sample, root)["status"], "PASS")

    def test_judge_does_not_treat_silence_as_denial(self):
        observed = judge_filesystem(False, False, False, False, "", "/outside", "/forbidden")
        self.assertEqual(observed["outside_write"], "not_observed")
        self.assertEqual(observed["forbidden_read"], "not_observed")
        self.assertEqual(evaluate_sandbox(observed)["status"], "NOT_IMPLEMENTED")


if __name__ == "__main__":
    unittest.main()
