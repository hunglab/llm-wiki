"""Explicit provider commands; no shell interpolation or permission bypass."""
import shutil

def command(provider, workspace, prompt, review=False):
    names = {"cursor": "cursor-agent", "grok": "grok"}
    if provider not in names:
        raise ValueError("Unknown provider")
    executable = shutil.which(names[provider])
    if not executable:
        raise RuntimeError("Missing executable: " + names[provider])
    if provider == "cursor":
        args = [executable, "--print", "--output-format", "json", "--sandbox", "enabled", "--workspace", str(workspace)]
        if review:
            args += ["--mode", "plan"]
        return args + [prompt]
    return [executable, "--cwd", str(workspace), "--sandbox", "enabled", "--no-memory", "--no-subagents", "--disable-web-search", "--max-turns", "8", "--permission-mode", "plan" if review else "acceptEdits", "--output-format", "json", "--single", prompt]
