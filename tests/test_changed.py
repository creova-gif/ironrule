"""Tests for change-scoped verification (--staged / --changed REF)."""
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ironrule.cli import EXIT_BLOCKED, EXIT_ERROR, main
from src.refs import changed_files

HAS_GIT = shutil.which("git") is not None

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "ironrule-test",
    "GIT_AUTHOR_EMAIL": "test@ironrule.dev",
    "GIT_COMMITTER_NAME": "ironrule-test",
    "GIT_COMMITTER_EMAIL": "test@ironrule.dev",
}

RULES = json.dumps([{
    "title": "no eval",
    "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
    "source": "safety",
    "severity": "critical",
}])


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def git(repo: Path, *args: str) -> None:
    proc = subprocess.run(["git", "-C", str(repo), *args],
                          env=GIT_ENV, capture_output=True, check=False)
    assert proc.returncode == 0, proc.stderr.decode()


@unittest.skipUnless(HAS_GIT, "git binary not on PATH")
class TestChangedScope(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        (self.repo / "clean.py").write_text("x = 1\n")
        self.rules = Path(self.tmp.name) / "rules.json"
        self.rules.write_text(RULES)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "clean")

    def tearDown(self):
        self.tmp.cleanup()

    def test_changed_detects_violation_in_touched_file(self):
        (self.repo / "clean.py").write_text("x = eval('1')\n")
        code, _out, err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "HEAD"])
        self.assertEqual(code, EXIT_BLOCKED, err)
        self.assertIn("1 changed file", err)

    def test_changed_skips_untouched_violation(self):
        """A committed violation the patch didn't touch is out of scope —
        the delta gate checks the change, not the world."""
        (self.repo / "old.py").write_text("x = eval('1')\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "legacy violation")
        (self.repo / "clean.py").write_text("x = 2\n")
        code, out, err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "HEAD~1"])
        self.assertEqual(code, EXIT_BLOCKED)
        # now scope to just the touching commit: clean.py only
        code, out, err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "HEAD"])
        self.assertEqual(code, 0, f"{out}\n{err}")

    def test_changed_includes_untracked(self):
        (self.repo / "new.py").write_text("x = eval('1')\n")
        files = changed_files(self.repo, ref="HEAD")
        self.assertIn("new.py", files)

    def test_staged_scopes_to_index(self):
        (self.repo / "clean.py").write_text("x = eval('1')\n")
        # unstaged — not in the staged set
        self.assertNotIn("clean.py", changed_files(self.repo, staged=True))
        git(self.repo, "add", "clean.py")
        self.assertIn("clean.py", changed_files(self.repo, staged=True))
        code, _out, _ = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--staged"])
        self.assertEqual(code, EXIT_BLOCKED)

    def test_changed_clean_tree_passes_vacuously(self):
        code, _out, err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "HEAD"])
        self.assertEqual(code, 0)
        self.assertIn("nothing changed", err)

    def test_changed_rejects_baseline_combo(self):
        code, _out, err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "HEAD", "--baseline", "HEAD"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("can't combine", err)

    def test_changed_bad_ref_errors(self):
        code, _out, _err = run_cli([
            "verify", str(self.repo), "--rules", str(self.rules),
            "--changed", "no-such-ref"])
        self.assertEqual(code, EXIT_ERROR)


if __name__ == "__main__":
    unittest.main()
