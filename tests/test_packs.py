"""Tests for the built-in OSS rulepacks (src/packs.py) and CLI tier resolution."""
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ironrule.cli import EXIT_BLOCKED, EXIT_ERROR, main
from src.packs import AVAILABLE_PACKS, UnknownRulepack, load_pack
from src.verify import verify_rules


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestBaselinePack(unittest.TestCase):
    def test_baseline_loads_valid_rules(self):
        pack = load_pack("baseline")
        self.assertEqual(pack.name, "baseline")
        self.assertGreaterEqual(len(pack.rules), 4)
        for rule in pack.rules:
            self.assertIn("`", rule.body)  # every rule carries a predicate

    def test_unknown_pack_raises(self):
        with self.assertRaises(UnknownRulepack):
            load_pack("does-not-exist")

    def test_baseline_blocks_planted_aws_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "creds.py").write_text(
                "KEY = 'AKIA1234567890ABCDEF'\n")
            rules = list(load_pack("baseline").rules)
            report = verify_rules(rules, root)
        self.assertTrue(report.blocked)

    def test_baseline_allows_clean_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text("\"\"\"clean.\"\"\"\nx = 1\n")
            rules = list(load_pack("baseline").rules)
            report = verify_rules(rules, root)
        self.assertFalse(report.blocked)


class TestPackResolution(unittest.TestCase):
    def test_free_pack_via_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text("x = 1\n")
            code, out, _ = run_cli(["verify", str(root), "--pack", "baseline"])
        self.assertEqual(code, 0, out)

    def test_no_flags_defaults_to_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text("x = 1\n")
            code, out, err = run_cli(["verify", str(root)])
        self.assertEqual(code, 0, out + err)
        self.assertIn("baseline", err)

    def test_default_baseline_blocks_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "leak.txt").write_text(
                "token=ghp_0123456789abcdefghijklmnopqrstuvwxyz\n")
            code, _, _ = run_cli(["verify", str(root)])
        self.assertEqual(code, EXIT_BLOCKED)

    def test_unknown_pack_is_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text("x = 1\n")
            code, _, err = run_cli(["verify", str(root), "--pack", "nope"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("unknown pack", err)

    def test_licensed_pack_without_key_is_actionable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.py").write_text("x = 1\n")
            code, _, err = run_cli(["verify", str(root), "--pack", "fintech"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("IRONRULE_LICENSE_KEY", err)

    def test_packs_list_shows_tiers(self):
        code, out, _ = run_cli(["packs", "list"])
        self.assertEqual(code, 0)
        self.assertIn("baseline (free)", out)
        self.assertIn("fintech (licensed)", out)

    def test_exclude_glob_skips_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "vendored").mkdir()
            (root / "vendored" / "leak.txt").write_text(
                "token=ghp_0123456789abcdefghijklmnopqrstuvwxyz\n")
            (root / "ok.py").write_text("x = 1\n")
            code, _, _ = run_cli(["verify", str(root), "--pack", "baseline",
                                  "--exclude", "vendored/*"])
        self.assertEqual(code, 0)

    def test_available_packs_matches_disk(self):
        for name in AVAILABLE_PACKS:
            self.assertEqual(load_pack(name).name, name)


if __name__ == "__main__":
    unittest.main()
