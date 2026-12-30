"""Offline governance regression checks; these do not emulate GitHub Actions."""
import ast
import io
import json
import os
from pathlib import Path
import re
import tempfile
import textwrap
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = {"id": 1, "fork": False, "owner": {"type": "User", "id": 41}}


def workflow_script(step):
    content = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    block = content.split(f"      - name: {step}\n", 1)[1].split("      - name:", 1)[0]
    return textwrap.dedent(block.split("        run: |\n", 1)[1]).rstrip()


class Policy(unittest.TestCase):
    def execute_manual(self, inputs, pr=None, actual=None):
        with tempfile.TemporaryDirectory() as directory:
            event = Path(directory) / "event.json"
            event.write_text(json.dumps({"repository": REPOSITORY, "inputs": inputs}),
                             encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_API_URL": "https://api.github.com",
                   "GITHUB_REPOSITORY": "", "GH_TOKEN": ""}
            with patch.dict(os.environ, env), patch("urllib.request.urlopen", return_value=(
                    io.BytesIO(json.dumps(pr).encode("utf-8")))) as request, patch(
                    "subprocess.check_output", return_value=actual or "a" * 40):
                step = "Validate manual request" if pr is not None else "Verify reviewed head"
                exec(compile(workflow_script(step), "ci-manual", "exec"), {})
            return request.call_count

    def test_manual_guards_and_head_race(self):
        inputs = {"pull_request": "1", "expected_head": "a" * 40}
        pr = {"state": "open", "draft": False,
              "base": {"ref": "main", "repo": {"id": 1}},
              "head": {"repo": {"id": 2, "fork": True}, "sha": "a" * 40}}
        self.assertEqual(self.execute_manual(inputs, pr), 1)
        for invalid in [{**inputs, "pull_request": "1;exit"},
                        {**inputs, "expected_head": "short"},
                        {**inputs, "expected_head": "b" * 40}]:
            with self.subTest(inputs=invalid), self.assertRaises(SystemExit):
                self.execute_manual(invalid, pr)
        for key, value in [("state", "closed"), ("draft", True),
                           ("base", {"ref": "release", "repo": {"id": 1}}),
                           ("head", {"repo": {"id": 1, "fork": False}, "sha": "a" * 40})]:
            with self.subTest(key=key), self.assertRaises(SystemExit):
                self.execute_manual(inputs, {**pr, key: value})
        self.execute_manual(inputs, actual="a" * 40)
        with self.assertRaises(SystemExit):
            self.execute_manual(inputs, actual="b" * 40)

    def test_manual_owner_branch_still_requires_exact_head(self):
        inputs = {"pull_request": "1", "expected_head": "a" * 40}
        pr = {"state": "open", "draft": False, "user": {"id": 41},
              "base": {"ref": "main", "repo": REPOSITORY},
              "head": {"repo": REPOSITORY, "sha": "a" * 40}}
        self.assertEqual(self.execute_manual(inputs, pr), 1)
        for invalid in [{"user": {"id": 42}}, {"draft": True},
                        {"head": {"repo": REPOSITORY, "sha": "b" * 40}}]:
            with self.subTest(invalid=invalid), self.assertRaises(SystemExit):
                self.execute_manual(inputs, {**pr, **invalid})

    def classify(self, paths, draft=False, fork=True, base="main", author=42):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            output = root / "output"
            event.write_text(json.dumps({"repository": REPOSITORY, "sender": {"id": 41},
                "pull_request": {"user": {"id": author},
                "base": {"ref": base, "repo": {"id": 1}},
                "head": {"repo": {"id": 2 if fork else 1, "fork": fork}},
                "draft": draft}}), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_OUTPUT": str(output)}
            with patch.dict(os.environ, env), patch("subprocess.check_output", return_value=(
                    "\0".join(paths) + "\0").encode("utf-8")):
                exec(compile(workflow_script("Classify pull request"), "ci-classify", "exec"), {})
            return output.read_text(encoding="utf-8")

    def test_docs_and_drafts_have_cheap_gate(self):
        self.assertIn("smoke=false", self.classify(["README.md", "docs/guide.md"]))
        self.assertIn("smoke=false", self.classify(["engine.py"], draft=True))
        self.assertIn("smoke=true", self.classify(["engine.py"]))
        self.assertIn("smoke=true", self.classify([".github/workflows/ci.yml"]))
        self.assertIn("smoke=true", self.classify(["docs/unexpected.py"]))
        self.assertIn("smoke=true", self.classify(["README.md", "requirements.txt"]))

    def test_owner_branch_runs_the_same_gate_as_a_fork(self):
        self.assertIn("smoke=true", self.classify(["engine.py"], fork=False, author=41))
        self.assertIn("smoke=false", self.classify(["README.md"], fork=False, author=41))

    def test_reject_non_owner_branches_even_when_owner_triggers_run(self):
        for values in [{"fork": False}, {"base": "release"},
                       {"fork": False, "author": 41, "base": "release"}]:
            with self.subTest(values=values), self.assertRaises(SystemExit):
                self.classify(["README.md"], **values)

    def test_workflow_has_safe_required_check(self):
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("branches: [main]", text)
        self.assertIn("name: PR gate", text)
        self.assertIn("cancel-in-progress: true", text)
        self.assertIn("contents: read", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("ready_for_review", text)
        self.assertIn("workflow_dispatch:", text)
        self.assertNotRegex(text, r"(?m)^  (push|schedule|pull_request_target|workflow_run):")
        self.assertNotRegex(text, r"(?m)^    paths(?:-ignore)?:")
        self.assertNotIn("secrets.", text)
        self.assertNotIn("actions/cache", text)
        for action in re.findall(r"uses: (\S+)", text):
            self.assertRegex(action, r"^actions/(checkout|setup-python)@[0-9a-f]{40}$")
        for step in ["Classify pull request", "Validate manual request", "Verify reviewed head"]:
            ast.parse(workflow_script(step))

    def test_manual_download_is_versioned_and_checksum_pinned(self):
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("refs/heads/main", text)
        self.assertIn("expected_head", text)
        self.assertIn("releases/download/9.1/ffmpeg-9.1-essentials_build.zip", text)
        self.assertIn("b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd", text)
        self.assertIn("Get-FileHash", text)
        self.assertNotIn("/latest/", text)
        self.assertIn("python -B -m unittest discover -v", text)

    def test_community_files_have_no_contact_placeholders(self):
        for name in ["CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "SECURITY.md",
                     "docs/maintainers.md", ".github/PULL_REQUEST_TEMPLATE.md",
                     ".github/ISSUE_TEMPLATE/bug.yml", ".github/ISSUE_TEMPLATE/feature.yml",
                     ".github/ISSUE_TEMPLATE/config.yml"]:
            with self.subTest(name=name):
                content = (ROOT / name).read_text(encoding="utf-8")
                self.assertTrue(content.strip())
                self.assertNotRegex(content, r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
                self.assertNotRegex(content, r"[A-Z]:[/\\](?:Users|home)[/\\]")


if __name__ == "__main__":
    unittest.main()
