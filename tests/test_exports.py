"""Baseline tests for portable export bundles."""
import tempfile
import unittest
from pathlib import Path

from src.exports import (
    bundle_from_json,
    bundle_to_json,
    export_records,
    load_bundle,
    save_bundle,
    verify_bundle,
)
from src.schemas import (
    ArtifactClass,
    CheckResult,
    PropertySpec,
    Quantifier,
    Rule,
    RuleSource,
    Scope,
    Severity,
    Verdict,
)


def sample_records():
    rule = Rule.create("PII never logged", "No PII in logs.",
                       RuleSource.COMPLIANCE, Severity.CRITICAL)
    spec = PropertySpec.create(rule.rule_id, "logging callsites",
                               Quantifier.NEVER, "log_call_contains(pii)",
                               Scope.REPO)
    result = CheckResult.create(spec.spec_id, Verdict.PASSED, "ironrule-core",
                                "2026-01-01T00:00:00+00:00",
                                ArtifactClass.SYNTHETIC)
    return (rule, spec, result)


class TestExportBundle(unittest.TestCase):
    def test_round_trip_json(self):
        bundle = export_records(sample_records(),
                                exported_at="2026-01-01T00:00:00+00:00")
        restored = bundle_from_json(bundle_to_json(bundle))
        self.assertEqual(restored, bundle)
        self.assertEqual(set(restored.iter_records()), set(sample_records()))

    def test_checksum_verifies(self):
        bundle = export_records(sample_records())
        self.assertTrue(verify_bundle(bundle))

    def test_tampered_record_detected(self):
        bundle = export_records(sample_records())
        tampered = dict(bundle.records[0])
        tampered["title"] = "attacker-controlled title"
        bad = type(bundle)(bundle.schema_version, bundle.exported_at,
                           (tampered,) + bundle.records[1:], bundle.checksum)
        self.assertFalse(verify_bundle(bad))

    def test_deterministic_ordering(self):
        records = sample_records()
        forward = export_records(records, exported_at="t")
        reverse = export_records(tuple(reversed(records)), exported_at="t")
        self.assertEqual(forward, reverse)

    def test_save_and_load(self):
        bundle = export_records(sample_records())
        with tempfile.TemporaryDirectory() as tmp:
            path = save_bundle(bundle, Path(tmp) / "export" / "bundle.json")
            loaded = load_bundle(path)
        self.assertEqual(loaded, bundle)
        self.assertTrue(verify_bundle(loaded))


if __name__ == "__main__":
    unittest.main()
