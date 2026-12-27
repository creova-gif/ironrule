"""Tests for JUnit XML export (src/junit.py) and `ironrule doctor`."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

from ironrule.cli import EXIT_BLOCKED, main
from src.junit import junit_document
from src.schemas import Rule, RuleSource, Severity
from src.verify import verify_rules

RULES = json.dumps([{
    "title": "no eval",
    "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
    "source": "safety",
    "severity": "critical",
}])


def run_cli(argv, env=None):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err), \
            patch.dict("os.environ", env or {}, clear=False):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def rule():
    return Rule.create(
        "no eval", "eval() must never be invoked. Pattern: `\\beval\\(`",
        RuleSource.SAFETY, Severity.CRITICAL)


class TestJunitDocument(unittest.TestCase):
    def test_violation_maps_to_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = eval('1')\n")
            xml = junit_document(
                verify_rules([rule()], root), [rule()])
        suite = fromstring(xml).find("testsuite")
        self.assertEqual(suite.get("tests"), "1")
        self.assertEqual(suite.get("failures"), "1")
        failure = suite.find("testcase/failure")
        self.assertEqual(failure.get("type"), "violated")
        self.assertIn("eval", failure.text)

    def test_passing_spec_is_clean_testcase(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n")
            xml = junit_document(
                verify_rules([rule()], root), [rule()])
        suite = fromstring(xml).find("testsuite")
        self.assertEqual(suite.get("failures"), "0")
        self.assertIsNone(suite.find("testcase/failure"))

    def test_cli_writes_junit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tgt = root / "code"
            tgt.mkdir()
            (tgt / "app.py").write_text("x = eval('1')\n")
            (root / "rules.json").write_text(RULES)
            out_file = root / "out.xml"
            code, out, _ = run_cli([
                "verify", str(tgt), "--rules", str(root / "rules.json"),
                "--junit", str(out_file)])
            self.assertEqual(code, EXIT_BLOCKED)
            self.assertIn("junit:", out)
            suite = fromstring(out_file.read_text()).find("testsuite")
            self.assertEqual(suite.get("failures"), "1")


class TestDoctor(unittest.TestCase):
    def test_doctor_reports_environment(self):
        code, out, _ = run_cli(["doctor"])
        self.assertEqual(code, 0)
        self.assertIn("ironrule", out)
        self.assertIn("git:", out)
        self.assertIn("scanner", out)
        self.assertIn("license", out)

    def test_doctor_reports_license_when_set(self):
        from ee.license_check import mint_license
        key = mint_license("Dr Test", ["rulepack:*"], "2099-01-01")
        code, out, _ = run_cli(
            ["doctor"], env={"IRONRULE_LICENSE_KEY": key})
        self.assertEqual(code, 0)
        self.assertIn("valid", out)
        self.assertIn("Dr Test", out)


if __name__ == "__main__":
    unittest.main()
