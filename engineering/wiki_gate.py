"""Structural wiki checks. This gate does not score answers or claims."""
import subprocess
from pathlib import Path

from engineering.gates import gate

_SOURCE_KEYS = ("id", "raw", "sha256")
_PAGE_KEYS = ("id", "sources")
_PASS_CHANGED = "changed wiki pages passed structural checks; this is not an evaluation result"
_PASS_NONE = "no wiki pages changed; structural check only; this is not an evaluation result"


def wiki_integrity(work, base):
    if not isinstance(base, str) or len(base) != 40:
        return gate("wiki_integrity", "NOT_IMPLEMENTED", "wiki integrity has no base commit")
    names = _git(work, ["diff", "--name-only", base, "HEAD"])
    if names.returncode != 0:
        return gate("wiki_integrity", "FAIL", "could not diff the worktree against the base")
    changed = [line.strip() for line in names.stdout.splitlines() if line.strip()]
    if any(path == "examples/fixtures" or path.startswith("examples/fixtures/") for path in changed):
        return gate("wiki_integrity", "FAIL", "examples/fixtures changed")
    diff = _git(work, ["diff", "--unified=0", base, "HEAD"])
    if diff.returncode != 0:
        return gate("wiki_integrity", "FAIL", "could not read the worktree diff")
    added = "\n".join(line[1:] for line in diff.stdout.splitlines() if line.startswith("+") and not line.startswith("+++"))
    if "personal-research-wiki" in added or "private-vault" in added:
        return gate("wiki_integrity", "FAIL", "private vault marker was added")
    pages = [path for path in changed if path.startswith("wiki/") and path.endswith(".md")]
    problems = _pages(work, pages)
    if problems:
        return gate("wiki_integrity", "FAIL", problems[0])
    if pages:
        return gate("wiki_integrity", "PASS", _PASS_CHANGED)
    return gate("wiki_integrity", "PASS", _PASS_NONE)


def _pages(work, pages):
    problems = []
    seen = {}
    root = Path(work)
    wiki = root / "wiki"
    if wiki.is_dir():
        for path in wiki.rglob("*.md"):
            rel = path.relative_to(root).as_posix()
            fields = _fields(_read(path))
            page_id = fields.get("id") if fields else ""
            if page_id:
                seen.setdefault(page_id, []).append(rel)
    for rel in pages:
        path = root / rel
        text = _read(path)
        fields = _fields(text)
        if rel.startswith("wiki/sources/"):
            problems.extend(_required(rel, fields, _SOURCE_KEYS))
        elif rel.startswith("wiki/concepts/") or rel.startswith("wiki/entities/"):
            problems.extend(_required(rel, fields, _PAGE_KEYS))
        problems.extend(_links(root, rel, text))
    for page_id, locations in seen.items():
        if len(locations) > 1:
            problems.append("duplicate wiki id " + page_id)
    return problems


def _required(rel, fields, keys):
    if fields is None:
        return [rel + " is missing frontmatter"]
    missing = [key for key in keys if not fields.get(key)]
    if missing:
        return [rel + " is missing " + ",".join(missing)]
    return []


def _links(root, rel, text):
    problems = []
    source = root / rel
    for target in _targets(text):
        if target.startswith("/") or "\\" in target or ".." in target.split("/"):
            candidate = (source.parent / target)
        else:
            candidate = source.parent / target
        try:
            resolved = candidate.resolve()
            resolved.relative_to(root.resolve())
        except (OSError, ValueError):
            problems.append(rel + " has a link outside the worktree")
            continue
        if not resolved.is_file():
            problems.append(rel + " links to a missing file")
    return problems


def _targets(text):
    found = []
    index = 0
    while True:
        start = text.find("](", index)
        if start < 0:
            break
        end = text.find(")", start + 2)
        if end < 0:
            break
        target = text[start + 2:end].split("#", 1)[0].strip()
        index = end + 1
        if target and "://" not in target and not target.startswith("mailto:"):
            found.append(target)
    return found


def _fields(text):
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        if not line or line[:1].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields


def _read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _git(work, args):
    return subprocess.run(["git", "-C", str(work), *args], capture_output=True, text=True, check=False)
