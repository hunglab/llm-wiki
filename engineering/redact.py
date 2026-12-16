"""Redact secrets before they reach reports or pull requests."""
import re

SECRET = re.compile(
    r"(-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|sk-[A-Za-z0-9]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|CURSOR_API_KEY\s*=\s*\S+"
    r"|GH_TOKEN\s*=\s*\S+"
    r"|GITHUB_TOKEN\s*=\s*\S+)",
    re.IGNORECASE,
)
HOME_PATH = re.compile(r"/Users/[^/\s]+")
PRIVATE_MARKER = re.compile(r"personal-research-wiki|private-vault")


def redact(text):
    if not isinstance(text, str):
        text = str(text)
    text = SECRET.sub("[REDACTED]", text)
    text = HOME_PATH.sub("/Users/[REDACTED]", text)
    return text


def findings(text):
    """Return finding labels. Never return the matched secret."""
    found = []
    if SECRET.search(text):
        found.append("secret")
    if PRIVATE_MARKER.search(text):
        found.append("private-vault-marker")
    if HOME_PATH.search(text):
        found.append("home-path")
    return found
