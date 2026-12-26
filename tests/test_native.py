"""Tests for the optional native scanner bridge (src/native.py)."""
import io
import os
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ironrule.cli import EXIT_BLOCKED, main
from src.native import diff_binary, native_binary, native_diff, native_scan
from src.packs import load_pack
from src.runner import evaluate_invariant, scan
from src.schemas import (
    Invariant,
    InvariantKind,
    PropertySpec,
    Quantifier,
    Scope,
    Verdict,
)

HAS_BINARY = native_binary() is not None


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def spec_and_inv(quantifier: Quantifier = Quantifier.NEVER,
                 expr: str = r"\beval\("):
    spec = PropertySpec.create(
        rule_id="rule-test", subject="test", quantifier=quantifier,
        predicate=expr, scope=Scope.FILE)
    inv = Invariant.create(spec.spec_id, InvariantKind.LINT, expr,
                           "no eval calls")
    return spec, inv


class TestNativeScan(unittest.TestCase):
    def setUp(self):
        if not HAS_BINARY:
            self.skipTest("ironrule-scan binary not built "
                          "(cargo build --release --manifest-path rust/Cargo.toml)")

    def test_scan_returns_runner_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("x = eval('1')\n")
            hits = native_scan(re.compile(r"\beval\("), root)
        self.assertIsNotNone(hits)
        self.assertEqual(len(hits), 1)
        path = next(iter(hits))
        self.assertEqual(path.name, "a.py")
        self.assertEqual(hits[path][0][0], 1)

    def test_masking_skips_comments_not_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "t.py").write_text(
                "# eval('commented')\n"
                "s = 'eval() in a string'\n"
                "y = eval('real')\n")
            pattern = re.compile(r"\beval\(")
            native = native_scan(pattern, root)
            naive = scan(pattern, root)
        # python path flags all three lines; native drops the comment but
        # keeps string contents — secrets live in strings
        self.assertEqual(len(next(iter(naive.values()))), 3)
        self.assertEqual(len(next(iter(native.values()))), 2)

    def test_evaluate_native_matches_on_real_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "t.py").write_text("y = eval('1')\n")
            spec, inv = spec_and_inv()
            verdict, ev = evaluate_invariant(spec, inv, root, native=True)
        self.assertEqual(verdict, Verdict.VIOLATED)
        self.assertTrue(any("eval" in e for e in ev))

    def test_evaluate_native_passes_masked_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "t.py").write_text("# eval('only in a comment')\n")
            spec, inv = spec_and_inv()
            verdict_native, _ = evaluate_invariant(spec, inv, root, native=True)
            verdict_py, _ = evaluate_invariant(spec, inv, root)
        self.assertEqual(verdict_native, Verdict.PASSED)
        self.assertEqual(verdict_py, Verdict.VIOLATED)

    def test_cli_native_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "t.py").write_text("# eval('dead code')\nx = 1\n")
            code, out, err = run_cli(["verify", str(root), "--native"])
        self.assertEqual(code, 0, out + err)
        self.assertIn("allowed", out)

    def test_cli_native_blocks_real_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # secrets inside string literals must still flag under native
            (root / "t.py").write_text(
                "KEY = 'ghp_0123456789abcdefghijklmnopqrstuvwxyz'\n")
            code, _, _ = run_cli(["verify", str(root), "--native"])
        self.assertEqual(code, EXIT_BLOCKED)


class TestNativeDiff(unittest.TestCase):
    def setUp(self):
        if diff_binary() is None:
            self.skipTest("ironrule-diff binary not built")

    def _trees(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        base, curr = root / "base", root / "curr"
        base.mkdir(); curr.mkdir()
        (base / "calc.py").write_text(
            "def add(a, b):\n    return a + b\n")
        (curr / "calc.py").write_text(
            "def add(a, b):\n    return a * b\n"
            "def mul(x, y):\n    return x * y\n")
        return tmp, base, curr

    def test_construct_level_diff(self):
        tmp, base, curr = self._trees()
        with tmp:
            report = native_diff(base, curr)
        self.assertIsNotNone(report)
        s = report["summary"]
        self.assertEqual(s["constructs"]["added"], 1)
        self.assertEqual(s["constructs"]["body_changed"], 1)
        names = [ch["name"] for f in report["files"]
                 for ch in f.get("changes", [])]
        self.assertIn("mul", names)

    def test_identical_trees(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "x.py").write_text("def f():\n    return 1\n")
            report = native_diff(root, root)
        self.assertEqual(report["summary"]["identical"], 1)

    def test_comments_only_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            b, c = Path(tmp) / "b", Path(tmp) / "c"
            b.mkdir(); c.mkdir()
            (b / "m.py").write_text("x = 1\n# old\n")
            (c / "m.py").write_text("x = 1\n# new\n")
            report = native_diff(b, c)
        self.assertEqual(report["summary"]["comments_only"], 1)
        self.assertEqual(report["files"][0]["status"], "comments_only")

    def test_cli_diff_exits_1_on_changes(self):
        tmp, base, curr = self._trees()
        with tmp:
            code, out, _ = run_cli(["diff", str(base), str(curr)])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("mul", out)

    def test_cli_diff_exits_0_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "x.py").write_text("x = 1\n")
            code, _, _ = run_cli(["diff", str(root), str(root)])
        self.assertEqual(code, 0)

    def test_verify_baseline_attaches_structural(self):
        tmp, base, curr = self._trees()
        with tmp:
            _, out, _ = run_cli(
                ["verify", str(curr), "--baseline", str(base), "--diff"])
        self.assertIn("diff:", out)
        self.assertIn("constructs", out)

    def test_patch_report_structural_field(self):
        from src.patch import verify_patch
        tmp, base, curr = self._trees()
        rules = list(load_pack("baseline").rules)
        with tmp:
            report = verify_patch(rules, base, curr, structural=True)
        self.assertIsNotNone(report.structural)
        self.assertEqual(
            report.summary()["structural"]["constructs"]["added"], 1)


class TestNativeFallback(unittest.TestCase):
    def test_missing_binary_falls_back_with_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "t.py").write_text("x = 1\n")
            with patch.dict(os.environ,
                            {"IRONRULE_SCANNER": "/nonexistent/ironrule-scan"}):
                code, out, err = run_cli(["verify", str(root), "--native"])
        self.assertEqual(code, 0, out + err)
        self.assertIn("native scanner not found", err)

    def test_native_scan_none_when_absent(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                        {"IRONRULE_SCANNER": "/nonexistent/ironrule-scan"}):
            result = native_scan(re.compile("x"), Path(tmp))
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
