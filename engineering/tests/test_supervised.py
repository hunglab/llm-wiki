import contextlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.cli import main
from engineering.gates import gate
from engineering.protocol import task_digest, validate
from engineering.runner import Result, execute
from engineering.supervised import (
    LIMITATIONS,
    classify_execution,
    format_brief,
    format_publish_prompt,
    judge_confirmation,
    judge_publication,
)
from engineering.tests.test_runner import (
    SANDBOX_OK,
    approved_record,
    authorize,
    edit_readme,
    init_repo,
    passing_review,
    task,
)


def run(*args, **kwargs):
    kwargs.setdefault("gate_runner", lambda name, _root: Result(0, False, "", ""))
    return execute(*args, **kwargs)


def _ready():
    return [
        gate("cursor_executable", "PASS", "found cursor-agent"),
        gate("cursor_argv", "PASS", "sandbox enabled"),
        gate("cursor_auth", "PASS", "authenticated"),
        gate("gh_auth", "PASS", "gh auth status succeeded"),
        gate("sandbox_enforcement", "NOT_IMPLEMENTED", "not measured"),
    ]


class DecisionTests(unittest.TestCase):
    def test_labels_stay_distinct_and_unverified_is_not_isolated(self):
        self.assertEqual(classify_execution("blocked", False, "NOT_IMPLEMENTED"), "blocked")
        self.assertEqual(classify_execution("checked", False, "NOT_IMPLEMENTED"), "checked")
        self.assertEqual(classify_execution("checked", True, "NOT_IMPLEMENTED"), "supervised")
        self.assertEqual(classify_execution("exhausted", True, "FAIL"), "supervised")
        self.assertEqual(classify_execution("checked", True, "PASS"), "isolated")
        self.assertNotEqual(classify_execution("checked", True, "FAIL"), "isolated")
        self.assertNotEqual(classify_execution("checked", True, "NOT_IMPLEMENTED"), "isolated")
        self.assertNotEqual(classify_execution("passed", True, "NOT_APPLICABLE"), "isolated")
        self.assertNotEqual(classify_execution("checked", False, "PASS"), "isolated")

    def test_brief_shows_the_decision_the_owner_confirms(self):
        sample = task("a" * 40)
        text, digest = format_brief(sample)
        self.assertEqual(digest, task_digest(sample))
        self.assertIn("Objective: " + sample["objective"], text)
        self.assertIn("Allowed paths: README.md", text)
        self.assertIn("Base SHA: " + ("a" * 40), text)
        self.assertIn("Execution budget: 3 attempts, 30 seconds each", text)
        self.assertIn("Task digest: " + digest, text)
        for item in LIMITATIONS:
            self.assertIn(item, text)
        self.assertNotIn("sandbox is safe", text.lower())
        self.assertIn("not isolated", text)

    def test_confirmation_and_publication_are_exact(self):
        digest = "ab" * 32
        self.assertFalse(judge_confirmation(None, digest, True)[0])
        self.assertIn("missing", judge_confirmation("", digest, True)[1])
        self.assertIn("non-interactive", judge_confirmation(digest, digest, False)[1])
        self.assertFalse(judge_confirmation(digest[:-1], digest, True)[0])
        self.assertFalse(judge_confirmation(digest + "0", digest, True)[0])
        self.assertTrue(judge_confirmation("  " + digest + "\n", digest, True)[0])
        head, base = "c" * 40, "d" * 40
        self.assertIn("missing", judge_publication("", head, base)[1])
        self.assertFalse(judge_publication(head + "  " + base, head, base)[0])
        self.assertFalse(judge_publication(head[:-1] + " " + base, head, base)[0])
        self.assertTrue(judge_publication(head + " " + base, head, base)[0])
        prompt = format_publish_prompt(head, base, "diff line", [gate("review", "PASS", "ok")])
        self.assertIn(head, prompt)
        self.assertIn(base, prompt)
        self.assertIn("diff line", prompt)
        self.assertIn("review: PASS", prompt)
        self.assertIn("cancels the push", prompt)
        self.assertNotIn("force", prompt.lower())

    def test_attempt_cap_remains_three(self):
        sample = task("a" * 40)
        sample["max_attempts"] = 4
        with self.assertRaises(ValueError):
            validate(sample)


class RunTests(unittest.TestCase):
    def repo(self):
        root, sha = init_repo()
        self.addCleanup(shutil.rmtree, root, True)
        return root, sha

    def test_unattended_does_not_start_the_worker(self):
        root, sha = self.repo()
        calls = {"n": 0}

        def worker(*_args):
            calls["n"] += 1
            return Result(0, False, "", "")

        report = run(task(sha), root, worker, passing_review, publish=True)
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["execution"], "blocked")
        self.assertNotEqual(report["execution"], "isolated")
        self.assertNotIn("implement", report["machine"])
        self.assertIn("unattended execution is disabled", json.dumps(report))
        self.assertNotIn("sandbox is safe", json.dumps(report).lower())
        self.assertNotIn("harness/WIKI-001", subprocess.check_output(["git", "branch"], cwd=root, text=True))

    def test_missing_wrong_and_noninteractive_confirmation_do_not_start(self):
        root, sha = self.repo()
        sample = task(sha)
        digest = task_digest(sample)
        token = "ghp_" + ("e" * 36)

        def cases():
            yield dict(supervised=True, interactive=True, confirmation=None)
            yield dict(supervised=True, interactive=True, confirmation="")
            yield dict(supervised=True, interactive=True, confirmation=digest[:-1])
            yield dict(supervised=True, interactive=False, confirmation=digest)
            yield dict(supervised=True, interactive=True, confirmation=token)

        for kwargs in cases():
            calls = {"n": 0}

            def worker(*_args):
                calls["n"] += 1
                return Result(0, False, "", "")

            report = run(sample, root, worker, passing_review, publish=False, **kwargs)
            self.assertEqual(calls["n"], 0, kwargs)
            self.assertEqual(report["execution"], "blocked", kwargs)
            self.assertNotEqual(report["execution"], "supervised")
            self.assertNotIn(token, json.dumps(report))
            self.assertNotIn("implement", report["machine"])

    def test_supervised_check_is_not_isolated_and_stops_at_three(self):
        root, sha = self.repo()
        sample = task(sha)
        calls = {"n": 0}

        def worker(workspace, prompt, timeout):
            calls["n"] += 1
            if calls["n"] < 3:
                return Result(1, False, "", "")
            return edit_readme(workspace, prompt, timeout)

        report = run(
            sample,
            root,
            worker,
            passing_review,
            publish=False,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
        )
        self.assertEqual(calls["n"], 3)
        self.assertLessEqual(report["attempts_used"], 3)
        self.assertEqual(report["state"], "checked")
        self.assertEqual(report["execution"], "supervised")
        self.assertNotEqual(report["execution"], "isolated")
        self.assertEqual(report["publish_url"], "")
        self.assertIn("harness note", report["diff"])
        self.assertEqual(len(report["head_sha"]), 40)
        self.assertEqual(report["base_sha"], sha)
        by_name = {item["name"]: item["status"] for item in report["gates"]}
        self.assertEqual(by_name["owner_confirmation"], "PASS")
        self.assertEqual(by_name["sandbox_enforcement"], "NOT_IMPLEMENTED")
        self.assertEqual(by_name["publish"], "NOT_APPLICABLE")
        blob = json.dumps(report).lower()
        self.assertIn("not an isolated run", blob)
        self.assertNotIn("sandbox is safe", blob)
        self.assertIn("does not merge", blob)
        self.assertIn("release tags", blob)
        self.assertIn("not an evaluation result", blob)

    def test_checked_no_publish_keeps_the_branch_and_review_package(self):
        root, sha = self.repo()
        sample = task(sha)
        report = run(
            sample,
            root,
            edit_readme,
            passing_review,
            publish=False,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
        )
        self.assertEqual(report["state"], "checked")
        self.assertEqual(report["publish_url"], "")
        self.assertEqual(report["branch"], "harness/WIKI-001")
        self.assertEqual(
            subprocess.check_output(["git", "rev-parse", "refs/heads/harness/WIKI-001"], cwd=root, text=True).strip(),
            report["head_sha"],
        )
        self.assertTrue(report["review_package"].startswith("engineering/reports/"))
        package = root / report["review_package"]
        self.assertTrue(package.is_file())
        body = json.loads(package.read_text(encoding="utf-8"))
        self.assertEqual(set(body), {
            "attempts_used",
            "base_sha",
            "diff",
            "elapsed_seconds",
            "gates",
            "head_sha",
            "limitations",
            "reviewer_verdict",
            "task_digest",
        })
        self.assertEqual(body["task_digest"], task_digest(sample))
        self.assertEqual(body["base_sha"], sha)
        self.assertEqual(body["head_sha"], report["head_sha"])
        self.assertIn("harness note", body["diff"])
        self.assertEqual(body["reviewer_verdict"]["verdict"], "PASS")
        self.assertEqual(body["attempts_used"], 1)
        self.assertGreaterEqual(body["elapsed_seconds"], 0)
        self.assertTrue(any(item["name"] == "review" and item["status"] == "PASS" for item in body["gates"]))
        self.assertIn("not an isolated run", " ".join(body["limitations"]))
        self.assertIn("Automated publication is disabled", " ".join(body["limitations"]))
        self.assertNotIn("subtype", package.read_text(encoding="utf-8"))
        ignore = Path(__file__).resolve().parents[2] / ".gitignore"
        self.assertIn("engineering/reports/", ignore.read_text(encoding="utf-8"))
        listed = subprocess.run(
            ["git", "check-ignore", "-q", report["review_package"]],
            cwd=ignore.parent,
            check=False,
        )
        self.assertEqual(listed.returncode, 0)

    def test_unsuccessful_run_drops_the_branch_and_skips_the_package(self):
        root, sha = self.repo()
        sample = task(sha, max_attempts=1)

        def worker(*_args):
            return Result(1, False, "", "")

        report = run(
            sample,
            root,
            worker,
            passing_review,
            publish=False,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
        )
        self.assertNotEqual(report["state"], "checked")
        self.assertEqual(report["review_package"], "")
        self.assertEqual(report["branch"], "")
        self.assertNotIn("harness/WIKI-001", subprocess.check_output(["git", "branch"], cwd=root, text=True))
        self.assertFalse((root / "engineering" / "reports").exists())

    def test_publication_mismatch_cancels_the_push(self):
        root, sha = self.repo()
        sample = authorize(task(sha))
        calls = {"n": 0}

        def publisher(_ctx):
            calls["n"] += 1
            raise AssertionError("publisher")

        report = run(
            sample,
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
            sandbox_evidence=SANDBOX_OK,
            approval_lookup=approved_record,
            publish_confirmation=("0" * 40) + " " + sha,
        )
        self.assertEqual(calls["n"], 0)
        self.assertEqual(report["state"], "blocked")
        self.assertEqual(report["execution"], "blocked")
        self.assertNotEqual(report["execution"], "isolated")
        self.assertIn("push cancelled", json.dumps(report))
        self.assertEqual(report["publish_url"], "")

    def test_digest_confirmation_does_not_bypass_sandbox_or_approval(self):
        root, sha = self.repo()
        sample = authorize(task(sha))

        def publisher(_ctx):
            raise AssertionError("publisher")

        def confirmer(head, base, _diff, _gates):
            return head + " " + base

        no_sandbox = run(
            sample,
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
            publish_confirmer=confirmer,
            approval_lookup=approved_record,
        )
        self.assertEqual(no_sandbox["state"], "blocked")
        self.assertNotEqual(no_sandbox["execution"], "isolated")
        self.assertEqual(
            {item["name"]: item["status"] for item in no_sandbox["gates"]}["sandbox_enforcement"],
            "NOT_IMPLEMENTED",
        )
        local = task(sha)
        local_report = run(
            local,
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            supervised=True,
            interactive=True,
            confirmation=task_digest(local),
            sandbox_evidence=SANDBOX_OK,
            publish_confirmer=confirmer,
        )
        self.assertEqual(local_report["state"], "blocked")
        self.assertEqual(
            {item["name"]: item["status"] for item in local_report["gates"]}["approval_provenance"],
            "FAIL",
        )
        self.assertNotEqual(local_report["execution"], "isolated")

    def test_matching_shas_publish_only_after_both_gates(self):
        root, sha = self.repo()
        sample = authorize(task(sha))
        seen = {}

        def publisher(ctx):
            seen["ctx"] = ctx
            return {
                "ok": True,
                "url": "https://github.com/hunglab/llm-wiki/pull/9",
                "is_draft": True,
                "ci_status": "PASS",
                "ci_evidence": "required check succeeded for the published head",
                "pushed": False,
            }

        def confirmer(head, base, diff, gates):
            seen["pair"] = head + " " + base
            seen["diff"] = diff
            self.assertTrue(any(item["name"] == "sandbox_enforcement" and item["status"] == "PASS" for item in gates))
            return head + " " + base

        report = run(
            sample,
            root,
            edit_readme,
            passing_review,
            publisher=publisher,
            publish=True,
            supervised=True,
            interactive=True,
            confirmation=task_digest(sample),
            sandbox_evidence=SANDBOX_OK,
            approval_lookup=approved_record,
            publish_confirmer=confirmer,
        )
        self.assertEqual(report["state"], "passed")
        self.assertEqual(report["execution"], "isolated")
        self.assertEqual(seen["ctx"]["head_sha"] + " " + seen["ctx"]["base_sha"], seen["pair"])
        self.assertEqual(seen["ctx"]["base_sha"], sha)
        self.assertIn("harness note", seen["diff"])
        self.assertNotIn("not an isolated run", json.dumps(report))
        self.assertNotIn("sandbox is safe", json.dumps(report).lower())
        self.assertIn("Git worktrees are not a security sandbox.", report["limitations"])


class CliTests(unittest.TestCase):
    def _run(self, argv, stdin, isatty=True, executor=None, preflight_fn=None, probe_fn=None):
        stdout = StringIO()
        stderr = StringIO()
        with contextlib.redirect_stdout(stdout):
            code = main(
                argv,
                stdin=StringIO(stdin),
                stderr=stderr,
                isatty=isatty,
                executor=executor,
                preflight_fn=preflight_fn,
                probe_fn=probe_fn,
            )
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_refuses_unattended_and_noninteractive(self):
        def executor(*_args, **_kwargs):
            raise AssertionError("executor")

        sample = task("a" * 40)
        path = Path(tempfile.mkdtemp(prefix="harness-task-")) / "task.json"
        self.addCleanup(shutil.rmtree, path.parent, True)
        path.write_text(json.dumps(sample), encoding="utf-8")
        digest = task_digest(sample)
        code, out, err = self._run(["engineering", "run", str(path), "--publish"], digest + "\n", executor=executor)
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["execution"], "blocked")
        self.assertNotEqual(payload["execution"], "isolated")
        self.assertIn("unattended execution is disabled", out)
        self.assertNotIn("sandbox is safe", out.lower())
        self.assertEqual(err, "")
        code, out, err = self._run(
            ["engineering", "run", str(path), "--supervised"],
            digest + "\n",
            isatty=False,
            executor=executor,
        )
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["execution"], "blocked")
        self.assertIn("non-interactive", out)
        self.assertNotIn(digest, err)
        vault = Path("/tmp/personal-research-wiki/task.json")
        code, out, _err = self._run(["engineering", "run", str(vault), "--supervised"], digest + "\n", executor=executor)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")

    def test_cli_shows_the_brief_and_separates_publication(self):
        sample = task("b" * 40)
        path = Path(tempfile.mkdtemp(prefix="harness-task-")) / "task.json"
        self.addCleanup(shutil.rmtree, path.parent, True)
        path.write_text(json.dumps(sample), encoding="utf-8")
        digest = task_digest(sample)

        def fail_if_called(*_args, **_kwargs):
            raise AssertionError("should not execute")

        code, out, err = self._run(
            ["engineering", "run", "--supervised", str(path)],
            "\n",
            executor=fail_if_called,
            preflight_fn=fail_if_called,
        )
        self.assertEqual(code, 1)
        self.assertIn("Objective: " + sample["objective"], err)
        self.assertIn("Allowed paths: README.md", err)
        self.assertIn("Base SHA: " + ("b" * 40), err)
        self.assertIn("Execution budget: 3 attempts, 30 seconds each", err)
        self.assertIn("not isolated", err)
        self.assertIn("missing confirmation", out)
        self.assertNotIn(digest, out)

        code, out, err = self._run(
            ["engineering", "run", str(path), "--supervised"],
            digest[:-1] + "\n",
            executor=fail_if_called,
            preflight_fn=fail_if_called,
        )
        self.assertEqual(code, 1)
        self.assertIn("does not match the task digest", out)
        self.assertNotIn(digest[:-1], out)

        seen = {}

        def executor(*_args, **kwargs):
            seen["confirmation"] = kwargs["confirmation"]
            seen["supervised"] = kwargs["supervised"]
            seen["interactive"] = kwargs["interactive"]
            seen["publish"] = kwargs["publish"]
            return {
                "state": "checked",
                "execution": "supervised",
                "branch": "harness/WIKI-001",
                "review_package": "engineering/reports/WIKI-001-" + ("c" * 40) + ".json",
                "head_sha": "c" * 40,
                "base_sha": sample["base_sha"],
                "diff": "harness note\n",
                "gates": [gate("review", "PASS", "ok")],
                "limitations": list(LIMITATIONS),
                "publish_url": "",
            }

        code, out, err = self._run(
            ["engineering", "run", str(path), "--supervised"],
            digest + "\n",
            executor=executor,
            preflight_fn=_ready,
        )
        self.assertEqual(code, 0)
        self.assertEqual(seen["confirmation"], digest)
        self.assertTrue(seen["supervised"])
        self.assertTrue(seen["interactive"])
        self.assertFalse(seen["publish"])
        self.assertEqual(json.loads(out)["execution"], "supervised")
        self.assertIn("Execution stopped before git push.", err)
        self.assertIn("c" * 40, err)
        self.assertIn("harness note", err)
        self.assertIn("Local branch retained: harness/WIKI-001", err)
        self.assertIn("engineering/reports/WIKI-001-" + ("c" * 40) + ".json", err)
        self.assertIn("Automated publication is disabled", err)
        self.assertIn("manual follow-up", err)

        def publishing(*_args, **kwargs):
            typed = kwargs["publish_confirmer"]("d" * 40, sample["base_sha"], "diff body", [gate("review", "PASS", "ok")])
            seen["typed"] = typed
            return {"state": "blocked", "execution": "blocked", "publish_url": ""}

        second = ("e" * 40) + " " + sample["base_sha"]
        code, out, err = self._run(
            ["engineering", "run", str(path), "--supervised", "--publish"],
            digest + "\n" + second + "\n",
            executor=publishing,
            preflight_fn=_ready,
            probe_fn=lambda: dict(SANDBOX_OK),
        )
        self.assertEqual(code, 1)
        self.assertEqual(seen["typed"], second)
        self.assertNotEqual(seen["typed"], digest)
        self.assertIn("diff body", err)
        self.assertIn("d" * 40, err)
        self.assertIn("cancels the push", err)
        self.assertEqual(json.loads(out)["execution"], "blocked")

        def blocked_probe(*_args, **_kwargs):
            raise AssertionError("probe failure must not execute")

        code, out, _err = self._run(
            ["engineering", "run", str(path), "--supervised", "--publish"],
            digest + "\n",
            executor=blocked_probe,
            preflight_fn=_ready,
            probe_fn=lambda: dict(SANDBOX_OK, outside_write="allowed"),
        )
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["execution"], "blocked")
        self.assertNotEqual(payload["execution"], "isolated")
        statuses = {item["name"]: item["status"] for item in payload["gates"]}
        self.assertEqual(statuses["sandbox_enforcement"], "FAIL")
        self.assertNotIn("sandbox is safe", out.lower())


if __name__ == "__main__":
    unittest.main()
