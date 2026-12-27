"""Tests for git-ref baseline resolution (src/refs.py + CLI wiring)."""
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
from src.refs import RefResolutionError, materialize_tree

HAS_GIT = shutil.which("git") is not None

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "ironrule-test",
    "GIT_AUTHOR_EMAIL": "test@ironrule.dev",
    "GIT_COMMITTER_NAME": "ironrule-test",
    "GIT_COMMITTER_EMAIL": "test@ironrule.dev",
}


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


RULES = json.dumps([{
    "title": "no eval",
    "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
    "source": "safety",
    "severity": "critical",
}])


@unittest.skipUnless(HAS_GIT, "git binary not on PATH")
class TestMaterializeTree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-b", "main")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "app.py").write_text("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "clean")

    def tearDown(self):
        self.tmp.cleanup()

    def test_directory_passthrough(self):
        src = self.repo / "src"
        with materialize_tree(str(src), cwd=self.repo,
                              subpath=src) as (tree, desc):
            self.assertEqual(tree, src)
            self.assertEqual(desc, str(src))

    def test_ref_resolves_and_describes(self):
        with materialize_tree("HEAD", cwd=self.repo,
                              subpath=self.repo) as (tree, desc):
            self.assertTrue((tree / "src" / "app.py").exists())
            self.assertRegex(desc, r"HEAD \([0-9a-f]{7}\)")

    def test_ref_slices_to_subpath(self):
        (self.repo / "other.py").write_text("y = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "root file")
        with materialize_tree("HEAD", cwd=self.repo / "src",
                              subpath=self.repo / "src") as (tree, _):
            self.assertTrue((tree / "app.py").exists())
            self.assertFalse((tree / "other.py").exists())

    def test_missing_subpath_at_ref_raises(self):
        (self.repo / "newdir").mkdir()
        with self.assertRaises(RefResolutionError):
            with materialize_tree("HEAD", cwd=self.repo,
                                  subpath=self.repo / "newdir"):
                pass

    def test_bad_spec_raises(self):
        with self.assertRaises(RefResolutionError):
            with materialize_tree("not-a-ref", cwd=self.repo):
                pass

    def test_old_ref_shows_committed_state_not_worktree(self):
        (self.repo / "src" / "app.py").write_text("x = eval('1')\n")
        with materialize_tree("HEAD", cwd=self.repo,
                              subpath=self.repo / "src") as (tree, _):
            self.assertEqual((tree / "app.py").read_text(), "x = 1\n")


@unittest.skipUnless(HAS_GIT, "git binary not on PATH")
class TestRefBaselineCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        (self.repo / "app.py").write_text("x = 1\n")
        # Keep the rules file outside the scanned tree — its own pattern
        # text would otherwise self-match the NEVER eval( spec.
        self.rules = Path(self.tmp.name) / "rules.json"
        self.rules.write_text(RULES)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "clean")

    def tearDown(self):
        self.tmp.cleanup()

    def test_verify_against_head_clean(self):
        code, out, err = run_cli([
            "verify", str(self.repo), "--baseline", "HEAD",
            "--rules", str(self.rules)])
        self.assertEqual(code, 0, err)
        self.assertIn("baseline resolved: HEAD", err)
        self.assertIn("gate: allowed", out)

    def test_verify_against_head_blocks_regression(self):
        (self.repo / "app.py").write_text("x = eval('1')\n")
        code, out, err = run_cli([
            "verify", str(self.repo), "--baseline", "HEAD",
            "--rules", str(self.rules)])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("REGRESSION", out)
        self.assertIn("gate: BLOCKED", out)

    def test_verify_bad_ref_errors(self):
        code, _out, err = run_cli([
            "verify", str(self.repo), "--baseline", "no-such-ref",
            "--rules", str(self.rules)])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("does not resolve to a commit", err)

    def test_diff_accepts_refs(self):
        (self.repo / "app.py").write_text("x = 2\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "change")
        old_cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            code, out, err = run_cli(["diff", "HEAD~1", "HEAD"])
        finally:
            os.chdir(old_cwd)
        if code == EXIT_ERROR and "ironrule-diff not found" in err:
            self.skipTest("ironrule-diff binary not built")
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("modified", out)


if __name__ == "__main__":
    unittest.main()
