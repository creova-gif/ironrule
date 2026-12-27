"""Tests for SARIF 2.1.0 export (src/sarif.py + verify --sarif)."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ironrule.cli import EXIT_BLOCKED, main
from src.sarif import sarif_document
from src.schemas import ArtifactClass, Rule, RuleSource, Severity, Verdict
from src.verify import verify_rules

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


def rule():
    return Rule.create(
        "no eval", "eval() must never be invoked. Pattern: `\\beval\\(`",
        RuleSource.SAFETY, Severity.CRITICAL)


class TestSarifDocument(unittest.TestCase):
    def test_violation_maps_to_error_result_with_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = eval('1')\n")
            report = verify_rules([rule()], root)
            doc = sarif_document(report, [rule()], tool_version="0.0.0")
        self.assertEqual(doc["version"], "2.1.0")
        run = doc["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "ironrule")
        self.assertEqual(len(run["tool"]["driver"]["rules"]), 1)
        self.assertEqual(run["tool"]["driver"]["rules"][0]
                         ["defaultConfiguration"]["level"], "error")
        (res,) = run["results"]
        self.assertEqual(res["level"], "error")
        loc = res["locations"][0]["physicalLocation"]
        self.assertEqual(loc["artifactLocation"]["uri"], "app.py")
        self.assertEqual(loc["region"]["startLine"], 1)
        self.assertIn("eval", loc["region"]["snippet"]["text"])

    def test_clean_report_has_no_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n")
            report = verify_rules([rule()], root)
            doc = sarif_document(report, [rule()], tool_version="0.0.0")
        self.assertEqual(doc["runs"][0]["results"], [])
        self.assertEqual(len(doc["runs"][0]["tool"]["driver"]["rules"]), 1)

    def test_relative_uri_for_nested_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sub").mkdir()
            (root / "sub" / "a.py").write_text("eval('x')\n")
            report = verify_rules([rule()], root)
            doc = sarif_document(report, [rule()], tool_version="0.0.0")
        uri = (doc["runs"][0]["results"][0]["locations"][0]
               ["physicalLocation"]["artifactLocation"]["uri"])
        self.assertEqual(uri, "sub/a.py")


class TestSarifCli(unittest.TestCase):
    def test_verify_writes_sarif_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tgt = root / "code"
            tgt.mkdir()
            (tgt / "app.py").write_text("x = eval('1')\n")
            rules = root / "rules.json"
            rules.write_text(RULES)
            out_file = root / "out.sarif"
            code, out, _ = run_cli([
                "verify", str(tgt), "--rules", str(rules),
                "--sarif", str(out_file)])
            self.assertEqual(code, EXIT_BLOCKED)
            self.assertIn("sarif:", out)
            doc = json.loads(out_file.read_text())
            self.assertEqual(doc["version"], "2.1.0")
            self.assertEqual(len(doc["runs"][0]["results"]), 1)
            self.assertEqual(
                doc["runs"][0]["invocations"][0]["exitCode"], EXIT_BLOCKED)

    def test_verify_clean_sarif_exit_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tgt = root / "code"
            tgt.mkdir()
            (tgt / "app.py").write_text("x = 1\n")
            rules = root / "rules.json"
            rules.write_text(RULES)
            out_file = root / "out.sarif"
            code, _out, _ = run_cli([
                "verify", str(tgt), "--rules", str(rules),
                "--sarif", str(out_file)])
            self.assertEqual(code, 0)
            doc = json.loads(out_file.read_text())
            self.assertEqual(doc["runs"][0]["results"], [])


if __name__ == "__main__":
    unittest.main()
