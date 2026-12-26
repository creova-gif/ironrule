"""Baseline tests for the static invariant runner."""
import tempfile
import unittest
from pathlib import Path

from src.engine import VerificationEngine
from src.runner import evaluate_invariant, scannable_files
from src.schemas import (
    Invariant,
    InvariantKind,
    PropertySpec,
    Quantifier,
    Rule,
    RuleSource,
    Scope,
    Severity,
    Verdict,
)


def make_spec(quantifier: Quantifier, scope: Scope = Scope.REPO,
              predicate: str = "ssn") -> PropertySpec:
    rule = Rule.create("t", "b", RuleSource.SAFETY, Severity.CRITICAL)
    return PropertySpec.create(rule.rule_id, "s", quantifier, predicate, scope)


def write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


class TestScan(unittest.TestCase):
    def test_scannable_filters_extensions_and_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_tree(root, {
                "a.py": "x", "b.bin": "x", ".git/config": "x",
                "pkg/__pycache__/c.py": "x", "docs/d.md": "x",
            })
            names = {p.name for p in scannable_files(root)}
            self.assertEqual(names, {"a.py", "d.md"})


class TestEvaluate(unittest.TestCase):
    def test_never_hit_is_violated(self):
        spec = make_spec(Quantifier.NEVER)
        inv = Invariant.create(spec.spec_id, InvariantKind.LINT, "ssn", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"a.py": "ssn = 1\n"})
            verdict, evidence = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.VIOLATED)
        self.assertTrue(any("a.py:1" in e for e in evidence))

    def test_never_clean_passes(self):
        spec = make_spec(Quantifier.NEVER)
        inv = Invariant.create(spec.spec_id, InvariantKind.LINT, "ssn", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"a.py": "x = 1\n"})
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.PASSED)

    def test_always_file_scope_missing_fails(self):
        spec = make_spec(Quantifier.ALWAYS, Scope.FILE, "Copyright")
        inv = Invariant.create(spec.spec_id, InvariantKind.CONTRACT,
                               "Copyright", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"a.py": "# Copyright\n",
                                   "b.py": "x = 1\n"})
            verdict, evidence = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.FAILED)
        self.assertTrue(any("b.py" in e for e in evidence))

    def test_always_repo_scope_present_passes(self):
        spec = make_spec(Quantifier.ALWAYS, Scope.REPO, "Copyright")
        inv = Invariant.create(spec.spec_id, InvariantKind.CONTRACT,
                               "Copyright", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"a.py": "# Copyright\n", "b.py": "x\n"})
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.PASSED)

    def test_eventually_inconclusive(self):
        spec = make_spec(Quantifier.EVENTUALLY)
        inv = Invariant.create(spec.spec_id, InvariantKind.UNIT_TEST, "x", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"a.py": "x = 1\n"})
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.INCONCLUSIVE)

    def test_eventually_witnessed_passes(self):
        spec = make_spec(Quantifier.EVENTUALLY, predicate="charge\\.settled")
        inv = Invariant.create(spec.spec_id, InvariantKind.UNIT_TEST,
                               spec.predicate, "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"trace.jsonl":
                                   '{"e":"charge.created"}\n'
                                   '{"e":"charge.settled"}\n'})
            verdict, evidence = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.PASSED)
        self.assertTrue(any("event 2" in e for e in evidence))

    def test_eventually_beyond_bound_fails(self):
        spec = make_spec(Quantifier.EVENTUALLY, predicate="settled")
        spec = PropertySpec(spec.spec_id, spec.rule_id, spec.subject,
                            spec.quantifier, spec.predicate, spec.scope,
                            spec.rationale, bound=2)
        inv = Invariant.create(spec.spec_id, InvariantKind.UNIT_TEST,
                               "settled", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"trace.jsonl": "a\nb\nsettled\n"})
            verdict, evidence = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.FAILED)
        self.assertTrue(any("first 2" in e for e in evidence))

    def test_eventually_no_witness_fails(self):
        spec = make_spec(Quantifier.EVENTUALLY, predicate="settled")
        inv = Invariant.create(spec.spec_id, InvariantKind.UNIT_TEST,
                               "settled", "m")
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"trace.jsonl": "a\nb\n"})
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.FAILED)

    def test_unit_test_on_non_eventually_inconclusive(self):
        spec = make_spec(Quantifier.NEVER)
        inv = Invariant.create(spec.spec_id, InvariantKind.UNIT_TEST, "x", "m")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.INCONCLUSIVE)

    def test_unrunnable_kind_inconclusive(self):
        spec = make_spec(Quantifier.NEVER)
        inv = Invariant.create(spec.spec_id, InvariantKind.BUDGET, "x", "m")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, evidence = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.INCONCLUSIVE)
        self.assertTrue(any("no static runner" in e for e in evidence))

    def test_invalid_regex_inconclusive(self):
        spec = make_spec(Quantifier.NEVER, predicate="[bad")
        inv = Invariant.create(spec.spec_id, InvariantKind.LINT, "[bad", "m")
        with tempfile.TemporaryDirectory() as tmp:
            verdict, _ = evaluate_invariant(spec, inv, Path(tmp))
        self.assertEqual(verdict, Verdict.INCONCLUSIVE)


class TestEndToEnd(unittest.TestCase):
    def test_engine_run_spec(self):
        engine = VerificationEngine()
        rule = Rule.create(
            "No eval", "eval() must never be invoked. Pattern: `\\beval\\(`",
            RuleSource.SAFETY, Severity.CRITICAL)
        compilation = engine.compile_auto(rule)
        with tempfile.TemporaryDirectory() as tmp:
            write_tree(Path(tmp), {"bad.py": "eval('x')\n"})
            result = engine.run_spec(compilation.spec, Path(tmp),
                                     checked_at="2026-01-01T00:00:00+00:00")
        self.assertEqual(result.verdict, Verdict.VIOLATED)
        self.assertTrue(engine.audit.verify())


if __name__ == "__main__":
    unittest.main()
