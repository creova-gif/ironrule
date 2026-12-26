"""Tests for the commercial /ee boundary and gated features."""
import os
import unittest
from unittest.mock import patch

from ee.drift import detect_drift
from ee.evidence import build_evidence_pack, pack_manifest
from ee.license_check import EnterpriseFeatureUnavailable, mint_license
from ee.rulepacks import UnknownRulepack, load_rulepack
from src.schemas import (
    ArtifactClass,
    CheckResult,
    Rule,
    RuleSource,
    Severity,
    Verdict,
)

LICENSE_ENV = {
    "IRONRULE_LICENSE_KEY": mint_license("Test Co", ["*"], "2099-01-01")
}


def make_result(spec_id: str, verdict: Verdict) -> CheckResult:
    return CheckResult.create(spec_id, verdict, "ironrule-core",
                              "2026-01-01T00:00:00+00:00",
                              ArtifactClass.PILOT)


class TestLicenseGate(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_rulepack_requires_license(self):
        with self.assertRaises(EnterpriseFeatureUnavailable):
            load_rulepack("fintech")

    @patch.dict(os.environ, {}, clear=True)
    def test_drift_requires_license(self):
        with self.assertRaises(EnterpriseFeatureUnavailable):
            detect_drift([], [])

    @patch.dict(os.environ, {}, clear=True)
    def test_evidence_requires_license(self):
        with self.assertRaises(EnterpriseFeatureUnavailable):
            build_evidence_pack("SOC2", [], [])


class TestRulepacks(unittest.TestCase):
    @patch.dict(os.environ, LICENSE_ENV)
    def test_loads_all_packs(self):
        for name in ("fintech", "medtech", "safety_critical"):
            pack = load_rulepack(name)
            self.assertGreaterEqual(len(pack.rules), 3)
            for rule in pack.rules:
                self.assertIsInstance(rule, Rule)
                self.assertTrue(rule.rule_id.startswith("rule-"))

    @patch.dict(os.environ, LICENSE_ENV)
    def test_fintech_framework(self):
        self.assertIn("PCI", load_rulepack("fintech").framework)

    @patch.dict(os.environ, LICENSE_ENV)
    def test_unknown_pack(self):
        with self.assertRaises(UnknownRulepack):
            load_rulepack("aerospace")


class TestDrift(unittest.TestCase):
    @patch.dict(os.environ, LICENSE_ENV)
    def test_no_drift_when_identical(self):
        results = [make_result("spec-a", Verdict.PASSED)]
        report = detect_drift(results, list(results))
        self.assertFalse(report.drifted)
        self.assertEqual(report.signals, ())

    @patch.dict(os.environ, LICENSE_ENV)
    def test_regression_detected(self):
        report = detect_drift([make_result("spec-a", Verdict.PASSED)],
                              [make_result("spec-a", Verdict.VIOLATED)])
        self.assertTrue(report.drifted)
        self.assertTrue(report.signals[0].regression)

    @patch.dict(os.environ, LICENSE_ENV)
    def test_lost_spec_is_drift(self):
        report = detect_drift([make_result("spec-gone", Verdict.PASSED)], [])
        self.assertTrue(report.drifted)
        self.assertEqual(report.lost_specs, ("spec-gone",))

    @patch.dict(os.environ, LICENSE_ENV)
    def test_new_spec_noted(self):
        report = detect_drift([], [make_result("spec-new", Verdict.PASSED)])
        self.assertEqual(report.new_specs, ("spec-new",))


class TestEvidencePack(unittest.TestCase):
    @patch.dict(os.environ, LICENSE_ENV)
    def test_pack_serializes_with_checksum(self):
        rule = Rule.create("t", "b", RuleSource.COMPLIANCE, Severity.CRITICAL)
        pack = build_evidence_pack(
            "SOC2", ["CC6.1"], [rule], artifact_class=ArtifactClass.PILOT,
            generated_at="2026-01-01T00:00:00+00:00")
        text = pack.to_json()
        self.assertIn('"framework": "SOC2"', text)
        self.assertEqual(pack_manifest(pack)["record_count"], 1)
        self.assertEqual(pack_manifest(pack)["record_types"], {"rule": 1})

    @patch.dict(os.environ, LICENSE_ENV)
    def test_unsupported_framework_rejected(self):
        with self.assertRaises(ValueError):
            build_evidence_pack("HIPAA-9000", [], [])


if __name__ == "__main__":
    unittest.main()
