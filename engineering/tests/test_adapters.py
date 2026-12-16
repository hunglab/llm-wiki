import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engineering.adapters import command


class AdapterTests(unittest.TestCase):
    def test_cursor_worker_argv(self):
        argv = command("cursor", "/tmp/work", "do the task", executable="/usr/local/bin/cursor-agent")
        self.assertEqual(argv[0], "/usr/local/bin/cursor-agent")
        self.assertIn("--print", argv)
        self.assertEqual(argv[argv.index("--sandbox") + 1], "enabled")
        self.assertNotIn("--mode", argv)
        self.assertNotIn("--force", argv)
        self.assertNotIn("--approve-mcps", argv)
        self.assertEqual(argv[-1], "do the task")

    def test_review_is_separate_readonly_mode(self):
        argv = command("cursor", "/tmp/work", "review", review=True, executable="cursor-agent")
        self.assertEqual(argv[argv.index("--mode") + 1], "ask")
        self.assertNotIn("--resume", argv)

    def test_prompt_is_one_argument(self):
        argv = command("cursor", "/tmp/work", "hello; rm -rf /", executable="cursor-agent")
        self.assertEqual(argv[-1], "hello; rm -rf /")
        self.assertEqual(argv.count("hello; rm -rf /"), 1)

    def test_refuses_agent_binary(self):
        with self.assertRaises(RuntimeError):
            command("cursor", "/tmp/work", "x", executable="/usr/local/bin/agent")

    def test_grok_disabled(self):
        with self.assertRaises(RuntimeError):
            command("grok", "/tmp/work", "x", executable="cursor-agent")


if __name__ == "__main__":
    unittest.main()
