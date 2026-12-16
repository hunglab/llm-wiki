"""Cursor CLI argv builder. Grok is refused. No shell interpolation."""
import shutil
from pathlib import Path

BYPASS = {"--force", "--approve-mcps", "--yolo", "--always-approve"}


def command(provider, workspace, prompt, review=False, executable=None, output_format="json"):
    if provider == "grok":
        raise RuntimeError("Grok execution is disabled")
    if provider != "cursor":
        raise ValueError("Unknown provider")
    if output_format not in {"json", "stream-json"}:
        raise ValueError("Invalid output format")
    if not isinstance(prompt, str) or not prompt.strip() or "\x00" in prompt:
        raise ValueError("Invalid prompt")
    if executable is None:
        executable = shutil.which("cursor-agent")
        if not executable:
            raise RuntimeError("Missing executable: cursor-agent")
    if Path(executable).name != "cursor-agent":
        raise RuntimeError("Refusing executable named " + Path(executable).name)
    args = [
        executable,
        "--print",
        "--output-format",
        output_format,
        "--sandbox",
        "enabled",
        "--workspace",
        str(workspace),
    ]
    if review:
        args.extend(["--mode", "ask"])
    args.append(prompt)
    assert_safe(args)
    return args


def assert_safe(args):
    if "--force" in args or "--approve-mcps" in args or "--yolo" in args:
        raise RuntimeError("Refusing permission bypass")
    if args.count("--sandbox") != 1 or args[args.index("--sandbox") + 1] != "enabled":
        raise RuntimeError("Sandbox must be enabled")
    if "--resume" in args or "--continue" in args:
        raise RuntimeError("Refusing to reuse a session")
    if any(flag in args for flag in BYPASS):
        raise RuntimeError("Refusing permission bypass")
