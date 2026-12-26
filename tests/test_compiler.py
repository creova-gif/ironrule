"""Baseline tests for the heuristic spec-to-property compiler."""
import unittest

from src.compiler import compile_rule_text
from src.schemas import Quantifier, Rule, RuleSource, Scope, Severity


def rule(body: str, title: str = "t") -> Rule:
    return Rule.create(title, body, RuleSource.PRODUCT, Severity.INFO)


class TestQuantifierDetection(unittest.TestCase):
    def test_never_markers(self):
        for body in ("PII never logged", "secrets must not be stored",
                     "root access shall not be granted"):
            spec = compile_rule_text(rule(body)).spec
            self.assertEqual(spec.quantifier, Quantifier.NEVER, body)

    def test_never_beats_always(self):
        spec = compile_rule_text(rule("PII must never be logged")).spec
        self.assertEqual(spec.quantifier, Quantifier.NEVER)

    def test_eventually_marker(self):
        spec = compile_rule_text(
            rule("the job eventually completes")).spec
        self.assertEqual(spec.quantifier, Quantifier.EVENTUALLY)

    def test_default_always(self):
        compilation = compile_rule_text(rule("headers carry a request id"))
        self.assertEqual(compilation.spec.quantifier, Quantifier.ALWAYS)
        self.assertTrue(any("defaulted" in a for a in compilation.assumptions))

    def test_bound_extracted_for_eventually(self):
        compilation = compile_rule_text(
            rule("the job eventually completes within 3 retries"))
        self.assertEqual(compilation.spec.bound, 3)
        self.assertTrue(any("bound=3" in a for a in compilation.assumptions))

    def test_unbounded_eventually(self):
        compilation = compile_rule_text(rule("the job eventually completes"))
        self.assertIsNone(compilation.spec.bound)


class TestScopeDetection(unittest.TestCase):
    def test_file_scope(self):
        spec = compile_rule_text(
            rule("Every file must contain a header")).spec
        self.assertEqual(spec.scope, Scope.FILE)

    def test_runtime_scope(self):
        spec = compile_rule_text(
            rule("agents must not drift in production")).spec
        self.assertEqual(spec.scope, Scope.RUNTIME)

    def test_default_repo(self):
        spec = compile_rule_text(rule("no secrets")).spec
        self.assertEqual(spec.scope, Scope.REPO)


class TestPredicateExtraction(unittest.TestCase):
    def test_backticked_pattern(self):
        spec = compile_rule_text(
            rule("never call `eval\\(`", title="no eval")).spec
        self.assertEqual(spec.predicate, "eval\\(")
        self.assertEqual(spec.subject, "no eval")

    def test_missing_predicate_flagged(self):
        compilation = compile_rule_text(rule("no secrets"))
        self.assertEqual(compilation.spec.predicate, "")
        self.assertTrue(
            any("manual authoring" in a for a in compilation.assumptions))


if __name__ == "__main__":
    unittest.main()
