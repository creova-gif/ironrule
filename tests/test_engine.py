"""Baseline tests for the primary verification engine."""
import unittest

from src.engine import (
    DEFAULT_GUARD_ACTION,
    DEFAULT_INVARIANT_KIND,
    VerificationEngine,
    fold_verdicts,
)
from src.schemas import (
    ArtifactClass,
    GuardAction,
    Quantifier,
    Rule,
    RuleSource,
    Scope,
    Severity,
    Verdict,
)


def make_engine() -> VerificationEngine:
    return VerificationEngine()


def make_rule() -> Rule:
    return Rule.create("PII never logged", "No PII in logs.",
                       RuleSource.COMPLIANCE, Severity.CRITICAL)


def make_spec(engine: VerificationEngine, rule: Rule):
    return engine.compile_rule(
        rule, subject="logging callsites", quantifier=Quantifier.NEVER,
        predicate="log_call_contains(pii)", scope=Scope.REPO,
        rationale="SOC 2 CC6.1")


class TestPipeline(unittest.TestCase):
    def test_compile_links_spec_to_rule(self):
        engine, rule = make_engine(), make_rule()
        spec = make_spec(engine, rule)
        self.assertEqual(spec.rule_id, rule.rule_id)
        self.assertEqual(engine.audit.events[-1].kind, "spec.compiled")

    def test_invariant_kind_defaults_by_quantifier(self):
        engine, rule = make_engine(), make_rule()
        for quantifier, kind in DEFAULT_INVARIANT_KIND.items():
            spec = engine.compile_rule(rule, subject="s", quantifier=quantifier,
                                       predicate="p", scope=Scope.FILE)
            invariants = engine.generate_invariants(spec)
            self.assertEqual(invariants[0].kind, kind)
            self.assertEqual(invariants[0].spec_id, spec.spec_id)

    def test_guard_action_defaults_by_severity(self):
        engine, rule = make_engine(), make_rule()
        spec = make_spec(engine, rule)
        for severity, action in DEFAULT_GUARD_ACTION.items():
            guard = engine.generate_guard(spec, severity)
            self.assertEqual(guard.action, action)
            self.assertEqual(guard.spec_id, spec.spec_id)
        self.assertEqual(engine.generate_guard(spec, Severity.CRITICAL).action,
                         GuardAction.BLOCK)

    def test_record_check_folds_and_audits(self):
        engine, rule = make_engine(), make_rule()
        spec = make_spec(engine, rule)
        result = engine.record_check(spec, [Verdict.PASSED],
                                     evidence=("scan:clean",),
                                     artifact_class=ArtifactClass.SYNTHETIC,
                                     checked_at="2026-01-01T00:00:00+00:00")
        self.assertEqual(result.verdict, Verdict.PASSED)
        self.assertEqual(result.engine, engine.name)
        self.assertEqual(engine.audit.events[-1].kind, "check.completed")
        self.assertTrue(engine.audit.verify())

    def test_full_pipeline_audit_trail(self):
        engine, rule = make_engine(), make_rule()
        spec = make_spec(engine, rule)
        engine.generate_invariants(spec)
        engine.generate_guard(spec, rule.severity)
        engine.record_check(spec, [Verdict.PASSED])
        kinds = [e.kind for e in engine.audit.events]
        self.assertEqual(kinds, ["spec.compiled", "invariant.generated",
                                 "guard.generated", "check.completed"])
        self.assertTrue(engine.audit.verify())


class TestFoldVerdicts(unittest.TestCase):
    def test_empty_inconclusive(self):
        self.assertEqual(fold_verdicts([]), Verdict.INCONCLUSIVE)

    def test_all_passed(self):
        self.assertEqual(fold_verdicts([Verdict.PASSED, Verdict.PASSED]),
                         Verdict.PASSED)

    def test_violated_dominates(self):
        self.assertEqual(
            fold_verdicts([Verdict.PASSED, Verdict.VIOLATED, Verdict.FAILED]),
            Verdict.VIOLATED)

    def test_failed_beats_inconclusive(self):
        self.assertEqual(
            fold_verdicts([Verdict.PASSED, Verdict.FAILED,
                           Verdict.INCONCLUSIVE]),
            Verdict.FAILED)

    def test_mixed_passed_inconclusive(self):
        self.assertEqual(fold_verdicts([Verdict.PASSED, Verdict.INCONCLUSIVE]),
                         Verdict.INCONCLUSIVE)


if __name__ == "__main__":
    unittest.main()
