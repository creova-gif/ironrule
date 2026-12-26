"""End-to-end verification tests (Day 5)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ee.evidence import build_evidence_pack, pack_manifest
from ee.license_check import mint_license
from ee.rulepacks import load_rulepack
from src.audit import AuditLog
from src.exports import bundle_from_json, bundle_to_json, export_records
from src.schemas import ArtifactClass, Rule, RuleSource, Severity, Verdict
from src.verify import verify_rules

AT = "2026-01-01T00:00:00+00:00"


def write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def no_eval_rule() -> Rule:
    return Rule.create(
        "No eval", "eval() must never be invoked. Pattern: `\\beval\\(`",
        RuleSource.SAFETY, Severity.CRITICAL)


class TestEndToEnd(unittest.TestCase):
    def test_blocked_on_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"bad.py": "eval('x')\n"})
            report = verify_rules([no_eval_rule()], Path(tmp), verified_at=AT)
        self.assertTrue(report.blocked)
        self.assertEqual(report.results[0].verdict, Verdict.VIOLATED)
        self.assertEqual(report.decisions[0].action.value, "block")

    def test_clean_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            report = verify_rules([no_eval_rule()], Path(tmp), verified_at=AT)
        self.assertFalse(report.blocked)
        self.assertEqual(report.results[0].verdict, Verdict.PASSED)

    def test_inconclusive_blocks_critical_gate(self):
        rule = Rule.create("fuzzy", "stuff must be nice",
                           RuleSource.PRODUCT, Severity.CRITICAL)
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            report = verify_rules([rule], Path(tmp), verified_at=AT)
        self.assertEqual(report.results[0].verdict, Verdict.INCONCLUSIVE)
        self.assertTrue(report.blocked)

    def test_audit_trail_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            report = verify_rules([no_eval_rule()], Path(tmp), verified_at=AT)
        self.assertTrue(AuditLog(report.events).verify())
        kinds = [e.kind for e in report.events]
        self.assertEqual(kinds, ["spec.compiled", "guard.generated",
                                 "invariant.generated", "check.completed"])

    def test_report_records_export_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            report = verify_rules([no_eval_rule()], Path(tmp), verified_at=AT)
        bundle = export_records(report.records(), exported_at=AT)
        restored = bundle_from_json(bundle_to_json(bundle))
        self.assertEqual(len(restored.records), len(report.records()))

    def test_summary_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"ok.py": "x = 1\n"})
            report = verify_rules([no_eval_rule()], Path(tmp), verified_at=AT)
        summary = report.summary()
        self.assertEqual(summary["specs"], 1)
        self.assertEqual(summary["verdicts"], {"passed": 1})
        self.assertFalse(summary["blocked"])


class TestLicensedEndToEnd(unittest.TestCase):
    @patch.dict(os.environ, {"IRONRULE_LICENSE_KEY":
                             mint_license("Test", ["*"], "2099-01-01")})
    def test_rulepack_verify_and_evidence_pack(self):
        pack = load_rulepack("fintech")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"pay.py": "logging.info(cvv)\n"})
            report = verify_rules(
                pack.rules, Path(tmp),
                artifact_class=ArtifactClass.PILOT, verified_at=AT)
            evidence = build_evidence_pack(
                "SOC2", ["CC6.1"], report.records(),
                artifact_class=ArtifactClass.PILOT, generated_at=AT)
        self.assertTrue(report.blocked)
        self.assertEqual(report.artifact_class, ArtifactClass.PILOT)
        manifest = pack_manifest(evidence)
        self.assertEqual(manifest["framework"], "SOC2")
        self.assertGreater(manifest["record_count"], 0)
        self.assertTrue(manifest["checksum"])


if __name__ == "__main__":
    unittest.main()
