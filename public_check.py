"""Source-only guard. Inspect the Git index, not the private studio."""
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ALLOWED = re.compile(
    r"(?:[a-z][a-z0-9_]*\.py|[A-Z_]+\.md|LICENSE|requirements\.txt|\.git(?:ignore|attributes)"
    r"|tests/(?:test_[a-z_]+|__init__)\.py|docs/[a-z-]+\.md|canvas/(?:index\.html|cards\.js)"
    r"|examples/[a-z-]+\.json|\.github/(?:workflows/ci\.yml|PULL_REQUEST_TEMPLATE\.md"
    r"|ISSUE_TEMPLATE/(?:bug|feature|config)\.yml))"
)
HOSTS = {"github.com", "docs.github.com", "api.github.com", "ffmpeg.org", "www.gyan.dev",
         "developers.openai.com", "py.sdk.modelcontextprotocol.io", "pypi.org",
         "learn.microsoft.com", "opensource.org", "docs.python.org", "example.test",
         "developer.mozilla.org", "www.python.org"}
FLAGS = {
    "address": r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    "local path": r"(?:[a-z]:[/\\]+(?:users|documents and settings)[/\\]|/(?:users|home)/[^/\s]+/|file[:]/+)",
    "credential": r"(?:gh[pousr]_[\w]{20,}|github_pat_[\w]{30,}|sk-[\w-]{20,}|AKIA[A-Z0-9]{16}"
                  r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:token|api_key|password)\s*[:=]\s*['\x22][^'\x22\s]{10,})",
    "non-HTTPS link": r"(?:ssh[:]/|git[@]|http[:]/)",
}


def check_file(name, data):
    if not ALLOWED.fullmatch(name):
        raise ValueError("unapproved path")
    if len(data) > 256 * 1024 or b"\0" in data:
        raise ValueError("binary or oversized file")
    text = data.decode("utf-8")
    for reason, pattern in FLAGS.items():
        if re.search(pattern, text, re.I):
            raise ValueError(reason)
    for url in re.findall(r"https[:]//[^\s'\"\x60<>)\]]+", text):
        parsed = urlsplit(url)
        if parsed.hostname not in HOSTS or parsed.username or parsed.password:
            raise ValueError("review link destination")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def check_index():
    if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != ROOT:
        raise ValueError("Run in an independent checkout")
    count = 0
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        count += 1
        meta, raw_path = entry.split(b"\t", 1)
        mode, oid, stage = meta.split()
        if mode not in (b"100644", b"100755") or stage != b"0":
            raise ValueError("Links, submodules and unresolved entries are not supported")
        if int(git("cat-file", "-s", oid.decode())) > 256 * 1024:
            raise ValueError("Oversized blob")
        try:
            check_file(raw_path.decode(), git("cat-file", "blob", oid.decode()))
        except ValueError as exc:
            raise ValueError(f"Index entry {count}: {exc}") from exc
    if not count:
        raise ValueError("Empty index")
    return count


if __name__ == "__main__":
    try:
        print(f"Checked {check_index()} indexed text files. Manual review still required.")
    except (ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
