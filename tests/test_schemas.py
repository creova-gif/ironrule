"""Baseline tests for ironrule core schemas."""
import unittest

from src.schemas import (
    RECORD_TYPES,
    ArtifactClass,
    AuditEvent,
    CheckResult,
    GuardAction,
    Invariant,
    InvariantKind,
    PropertySpec,
    Quantifier,
    Rule,
    RuleSource,
    RuntimeGuard,
    SchemaError,
    Scope,
    Severity,
    Verdict,
    record_from_dict,
)


def make_rule() -> Rule:
    return Rule.create(
        title="PII never logged",
        body="User PII must never appear in application logs.",
        source=RuleSource.COMPLIANCE,
        severity=Severity.CRITICAL,
        tags=("soc2", "pii"),
    )


def make_spec(rule: Rule) -> PropertySpec:
    return PropertySpec.create(
        rule_id=rule.rule_id,
        subject="logging callsites",
        quantifier=Quantifier.NEVER,
        predicate="log_call_contains(pii_field)",
        scope=Scope.REPO,
        rationale="SOC 2 CC6.1",
    )


class TestRecordRoundTrip(unittest.TestCase):
    def test_rule_round_trip(self):
        rule = make_rule()
        self.assertEqual(Rule.from_dict(rule.to_dict()), rule)

    def test_property_spec_round_trip(self):
        spec = make_spec(make_rule())
        self.assertEqual(PropertySpec.from_dict(spec.to_dict()), spec)
        bounded = PropertySpec.create(spec.rule_id, "s", Quantifier.EVENTUALLY,
                                      "p", Scope.RUNTIME, bound=3)
        self.assertEqual(PropertySpec.from_dict(bounded.to_dict()), bounded)
        self.assertEqual(bounded.to_dict()["bound"], 3)
        self.assertNotIn("bound", spec.to_dict())

    def test_invariant_round_trip(self):
        spec = make_spec(make_rule())
        inv = Invariant.create(spec.spec_id, InvariantKind.LINT,
                               "no_log(pii)", "PII in log statement")
        self.assertEqual(Invariant.from_dict(inv.to_dict()), inv)

    def test_runtime_guard_round_trip(self):
        spec = make_spec(make_rule())
        guard = RuntimeGuard.create(spec.spec_id, GuardAction.BLOCK, "pre-merge")
        self.assertEqual(RuntimeGuard.from_dict(guard.to_dict()), guard)

    def test_check_result_round_trip(self):
        spec = make_spec(make_rule())
        result = CheckResult.create(
            spec.spec_id, Verdict.PASSED, "ironrule-core",
            "2026-01-01T00:00:00+00:00", ArtifactClass.SYNTHETIC,
            evidence=("scan:0 violations",),
        )
        self.assertEqual(CheckResult.from_dict(result.to_dict()), result)

    def test_audit_event_round_trip(self):
        event = AuditEvent.create(1, "check.completed", "abc123",
                                  "2026-01-01T00:00:00+00:00",
                                  prev_event_id="event-0")
        self.assertEqual(AuditEvent.from_dict(event.to_dict()), event)


class TestDeterministicIds(unittest.TestCase):
    def test_same_content_same_id(self):
        self.assertEqual(make_rule().rule_id, make_rule().rule_id)

    def test_different_content_different_id(self):
        other = Rule.create("Other", "different body", RuleSource.PRODUCT,
                            Severity.INFO)
        self.assertNotEqual(make_rule().rule_id, other.rule_id)

    def test_id_prefix(self):
        self.assertTrue(make_rule().rule_id.startswith("rule-"))
        self.assertTrue(
            make_spec(make_rule()).spec_id.startswith("spec-"))


class TestSchemaValidation(unittest.TestCase):
    def test_missing_field_raises(self):
        with self.assertRaises(SchemaError):
            Rule.from_dict({"rule_id": "rule-x", "title": "t"})

    def test_bad_enum_raises(self):
        data = make_rule().to_dict()
        data["severity"] = "catastrophic"
        with self.assertRaises(SchemaError):
            Rule.from_dict(data)

    def test_bad_sequence_raises(self):
        event = AuditEvent.create(0, "k", "d", "t")
        data = event.to_dict()
        data["sequence"] = -1
        with self.assertRaises(SchemaError):
            AuditEvent.from_dict(data)

    def test_unknown_record_type_raises(self):
        with self.assertRaises(SchemaError):
            record_from_dict({"type": "bogus"})

    def test_dispatch_all_types(self):
        self.assertEqual(set(RECORD_TYPES), {
            "rule", "property_spec", "invariant",
            "runtime_guard", "check_result", "audit_event",
        })


if __name__ == "__main__":
    unittest.main()
