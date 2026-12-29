"""Tests for the ironrule CLI."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ee.license_check import mint_license
from ironrule.cli import EXIT_BLOCKED, EXIT_ERROR, main


def run_cli(argv, stdin_text=None):
    out, err = io.StringIO(), io.StringIO()
    stdin = io.StringIO(stdin_text) if stdin_text is not None else sys_stdin_default()
    with patch("sys.stdin", stdin), redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def sys_stdin_default():
    return io.StringIO("")


def write_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return root


RULES = json.dumps([
    {
        "title": "No eval",
        "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
        "source": "safety",
        "severity": "critical",
    }
])


class TestVerify(unittest.TestCase):
    def test_blocked_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_tree(Path(tmp), {"bad.py": "eval('x')\n",
                                          "rules.json": RULES})
            code, out, _ = run_cli(["verify", str(root),
                                    "--rules", str(root / "rules.json")])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("BLOCKED", out)

    def test_clean_tree_exits_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            write_tree(root, {"ok.py": "x = 1\n"})
            rules_path = write_tree(Path(tmp), {"rules.json": RULES}) / "rules.json"
            code, out, _ = run_cli(["verify", str(root),
                                    "--rules", str(rules_path)])
        self.assertEqual(code, 0)
        self.assertIn("allowed", out)

    def test_json_output_parseable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            write_tree(root, {"ok.py": "x = 1\n"})
            rules_path = write_tree(Path(tmp), {"rules.json": RULES}) / "rules.json"
            code, out, _ = run_cli(["verify", str(root), "--json",
                                    "--rules", str(rules_path)])
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(summary["verdicts"], {"passed": 1})
        self.assertTrue(summary["audit_verified"])
        self.assertFalse(summary["blocked"])

    def test_stdin_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"bad.py": "eval('x')\n"})
            code, _, _ = run_cli(["verify", tmp, "--rules", "-"],
                                   stdin_text=RULES)
        self.assertEqual(code, EXIT_BLOCKED)

    def test_missing_path_errors_2(self):
        code, _, err = run_cli(["verify", "/nonexistent-dir",
                                "--rules", "whatever.json"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("example:", err)

    def test_bad_rules_file_errors_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_tree(Path(tmp), {"ok.py": "x\n",
                                          "rules.json": "{ not json"})
            code, _, err = run_cli(["verify", str(root),
                                    "--rules", str(root / "rules.json")])
        self.assertEqual(code, EXIT_ERROR)
        self.assertTrue(err)

    def test_export_writes_verifiable_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tree"
            write_tree(root, {"ok.py": "x = 1\n"})
            rules_path = write_tree(Path(tmp), {"rules.json": RULES}) / "rules.json"
            bundle_path = root / "out" / "bundle.json"
            code, _out, _ = run_cli([
                "verify", str(root), "--rules", str(rules_path),
                "--export", str(bundle_path)])
            self.assertEqual(code, 0)
            check_code, check_out, _ = run_cli(
                ["bundle", "check", str(bundle_path)])
        self.assertEqual(check_code, 0)
        self.assertIn("ok", check_out)

    def test_baseline_regression_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = write_tree(root / "before", {"a.py": "x = 1\n"})
            after = write_tree(root / "after", {"a.py": "eval('x')\n"})
            rules_path = write_tree(root, {"rules.json": RULES}) / "rules.json"
            code, out, _ = run_cli([
                "verify", str(after), "--baseline", str(before),
                "--rules", str(rules_path)])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("REGRESSION", out)
        self.assertIn("BLOCKED", out)

    def test_baseline_clean_patch_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = write_tree(root / "before", {"a.py": "eval('x')\n"})
            after = write_tree(root / "after", {"a.py": "x = 1\n"})
            rules_path = write_tree(root, {"rules.json": RULES}) / "rules.json"
            code, out, _ = run_cli([
                "verify", str(after), "--baseline", str(before),
                "--rules", str(rules_path), "--json"])
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(summary["regressions"], 0)
        self.assertEqual(summary["deltas"][0]["current"], "passed")
        self.assertFalse(summary["blocked"])

    def test_baseline_missing_dir_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tree(root / "after", {"a.py": "x\n"})
            rules_path = write_tree(root, {"rules.json": RULES}) / "rules.json"
            code, _, err = run_cli([
                "verify", str(root / "after"), "--baseline",
                str(root / "nope"), "--rules", str(rules_path)])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("example:", err)

    @patch.dict(os.environ, {"IRONRULE_LICENSE_KEY":
                             mint_license("Test", ["*"], "2099-01-01")})
    def test_licensed_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"pay.py": "log(cvv)\n"})
            code, out, _ = run_cli(["verify", tmp, "--pack", "fintech"])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("BLOCKED", out)

    @patch.dict(os.environ, {}, clear=True)
    def test_pack_without_license_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            code, _, err = run_cli(["verify", tmp, "--pack", "fintech"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("IRONRULE_LICENSE_KEY", err)


class TestInspect(unittest.TestCase):
    def test_inspect_rules_shows_compiled_specs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(RULES)
            code, out, _ = run_cli(["inspect", "--rules", str(path)])
        self.assertEqual(code, 0)
        self.assertIn("No eval", out)
        self.assertIn("quantifier=never", out)
        self.assertIn("assumption", out)

    def test_inspect_needs_authoring_exits_1(self):
        rules = json.dumps([{
            "title": "Something vague",
            "body": "Things should be reasonable.",
            "source": "product",
            "severity": "warning",
        }])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(rules)
            code, out, _ = run_cli(["inspect", "--rules", str(path)])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("needs authoring", out)
        self.assertIn("1 need(s)", out)

    def test_inspect_json_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(RULES)
            code, out, _ = run_cli(["inspect", "--rules", str(path), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        spec = data["rules"][0]["spec"]
        self.assertEqual(spec["quantifier"], "never")
        self.assertEqual(spec["predicate"], "\\beval\\(")
        self.assertFalse(data["rules"][0]["needs_authoring"])

    def test_inspect_default_pack(self):
        code, out, _ = run_cli(["inspect"])
        self.assertEqual(code, 0)
        self.assertIn("spec spec-", out)  # baseline pack compiled specs


class TestPacks(unittest.TestCase):
    def test_packs_list_no_license_needed(self):
        code, out, _ = run_cli(["packs", "list"])
        self.assertEqual(code, 0)
        for name in ("fintech", "medtech", "safety_critical"):
            self.assertIn(name, out)


class TestBundleCheck(unittest.TestCase):
    def test_tampered_bundle_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bundle.json"
            path.write_text(json.dumps({
                "type": "ironrule.export_bundle",
                "schema_version": "ironrule/1.0",
                "exported_at": "t",
                "checksum": "deadbeef",
                "records": [],
            }))
            code, out, _ = run_cli(["bundle", "check", str(path)])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("MISMATCH", out)


class TestMisc(unittest.TestCase):
    def test_version(self):
        code, out, _ = run_cli(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("ironrule", out)

    def test_no_command_shows_help(self):
        code, out, _ = run_cli([])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("verify", out)


if __name__ == "__main__":
    unittest.main()
