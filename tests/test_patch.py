"""Tests for patch-equivalence verification (legacy repair wedge)."""
import tempfile
import unittest
from pathlib import Path

from src.exports import bundle_from_json, bundle_to_json, export_records
from src.patch import verify_patch
from src.schemas import ArtifactClass, Rule, RuleSource, Severity, Verdict

AT = "2026-01-01T00:00:00+00:00"


def write_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return root


def no_eval_rule() -> Rule:
    return Rule.create(
        "No eval", "eval() must never be invoked. Pattern: `\\beval\\(`",
        RuleSource.SAFETY, Severity.CRITICAL)


def two_trees(tmp: str, baseline_files, current_files):
    root = Path(tmp)
    baseline = write_tree(root / "before", baseline_files)
    current = write_tree(root / "after", current_files)
    return baseline, current


class TestVerifyPatch(unittest.TestCase):
    def test_identical_trees_no_deltas(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(tmp, {"a.py": "x = 1\n"}, {"a.py": "x = 1\n"})
            report = verify_patch([no_eval_rule()], base, curr, verified_at=AT)
        self.assertEqual(report.deltas, ())
        self.assertFalse(report.blocked)

    def test_patch_introduces_violation_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(tmp, {"a.py": "x = 1\n"},
                                   {"a.py": "eval('x')\n"})
            report = verify_patch([no_eval_rule()], base, curr, verified_at=AT)
        self.assertTrue(report.blocked)
        delta = report.regressions[0]
        self.assertEqual(delta.baseline, Verdict.PASSED)
        self.assertEqual(delta.current, Verdict.VIOLATED)

    def test_patch_fixing_violation_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(tmp, {"a.py": "eval('x')\n"},
                                   {"a.py": "x = 1\n"})
            report = verify_patch([no_eval_rule()], base, curr, verified_at=AT)
        self.assertFalse(report.blocked)
        delta = report.deltas[0]
        self.assertFalse(delta.regression)

    def test_preexisting_violation_no_regression_but_gate_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(
                tmp, {"a.py": "eval('x')\n"},
                {"a.py": "eval('x')\n", "b.py": "y = 2\n"})
            report = verify_patch([no_eval_rule()], base, curr, verified_at=AT)
        # spec still violated and its guard is BLOCK -> current tree blocks,
        # but there is no regression delta.
        self.assertEqual(report.deltas, ())
        self.assertTrue(report.blocked)
        self.assertEqual(report.regressions, ())

    def test_summary_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(tmp, {"a.py": "x\n"}, {"a.py": "eval(1)\n"})
            report = verify_patch([no_eval_rule()], base, curr, verified_at=AT)
        summary = report.summary()
        self.assertEqual(summary["regressions"], 1)
        self.assertTrue(summary["blocked"])
        self.assertEqual(summary["deltas"][0]["current"], "violated")

    def test_records_exportable(self):
        with tempfile.TemporaryDirectory() as tmp:
            base, curr = two_trees(tmp, {"a.py": "x\n"}, {"a.py": "x\n"})
            report = verify_patch([no_eval_rule()], base, curr,
                                  artifact_class=ArtifactClass.PILOT,
                                  verified_at=AT)
        bundle = export_records(report.records(), exported_at=AT)
        restored = bundle_from_json(bundle_to_json(bundle))
        self.assertEqual(len(restored.records), len(report.records()))


if __name__ == "__main__":
    unittest.main()
