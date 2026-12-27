"""Tests for `ironrule init` scaffolding and rules-file auto-exclusion."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ironrule.cli import EXIT_BLOCKED, EXIT_ERROR, main


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestInit(unittest.TestCase):
    def test_scaffolds_rules_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run_cli(["init", "--dir", tmp])
            self.assertEqual(code, 0)
            rules = json.loads((Path(tmp) / "rules.json").read_text())
            self.assertGreaterEqual(len(rules), 3)
            self.assertIn("wrote", out)
            code, _out, err = run_cli(["init", "--dir", tmp])
            self.assertEqual(code, EXIT_ERROR)
            self.assertIn("--force", err)

    def test_force_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_cli(["init", "--dir", tmp])
            code, _out, _ = run_cli(["init", "--dir", tmp, "--force"])
            self.assertEqual(code, 0)

    def test_workflow_scaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _out, _ = run_cli(["init", "--dir", tmp, "--workflow"])
            self.assertEqual(code, 0)
            wf = Path(tmp) / ".github" / "workflows" / "ironrule.yml"
            self.assertTrue(wf.exists())
            self.assertIn("ironrule verify", wf.read_text())

    def test_init_then_verify_passes(self):
        """The scaffolded tree must gate cleanly out of the box — the
        rules file inside it is excluded, not self-flagged."""
        with tempfile.TemporaryDirectory() as tmp:
            run_cli(["init", "--dir", tmp])
            (Path(tmp) / "app.py").write_text("x = 1\n")
            code, out, err = run_cli([
                "verify", tmp, "--rules",
                str(Path(tmp) / "rules.json")])
            self.assertEqual(code, 0, f"{out}\n{err}")
            self.assertIn("excluding it from the scan", err)


class TestRulesFileExclusion(unittest.TestCase):
    def test_rules_inside_tree_excluded(self):
        """A rules file inside the scanned tree is specification, not
        target code — its own pattern literals must not self-flag."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n")
            (root / "rules.json").write_text(json.dumps([{
                "title": "no eval",
                "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
                "source": "safety", "severity": "critical",
            }]))
            code, _out, _ = run_cli([
                "verify", str(root), "--rules", str(root / "rules.json")])
            self.assertEqual(code, 0)

    def test_real_violation_still_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = eval('1')\n")
            (root / "rules.json").write_text(json.dumps([{
                "title": "no eval",
                "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
                "source": "safety", "severity": "critical",
            }]))
            code, _out, _ = run_cli([
                "verify", str(root), "--rules", str(root / "rules.json")])
            self.assertEqual(code, EXIT_BLOCKED)


if __name__ == "__main__":
    unittest.main()
