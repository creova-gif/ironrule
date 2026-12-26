"""Reproducible eval harness for ironrule's spec-first pipeline (Day 3).

Each case in ``cases.json`` supplies a written rule, a synthetic source tree,
and an expected verdict. The harness compiles the rule, runs the spec's
invariants over the tree, and scores predicted vs expected verdicts. All
artifacts are tagged ``synthetic`` per evals/README.md.

Run: ``python3 -m evals.run_evals`` (writes evals/results.json deterministically).
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from src.engine import VerificationEngine
from src.schemas import (
    ArtifactClass,
    Rule,
    RuleSource,
    Severity,
    Verdict,
)

CASES_PATH = Path(__file__).resolve().parent / "cases.json"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

# Fixed timestamp so results.json is byte-for-byte reproducible.
EVAL_TIMESTAMP = "2026-01-01T00:00:00+00:00"


def _write_tree(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    rule_data = case["rule"]
    rule = Rule.create(
        title=rule_data["title"],
        body=rule_data["body"],
        source=RuleSource(rule_data["source"]),
        severity=Severity(rule_data["severity"]),
        tags=tuple(rule_data.get("tags", ())),
    )
    engine = VerificationEngine()
    compilation = engine.compile_auto(rule)
    with tempfile.TemporaryDirectory() as tmp:
        _write_tree(Path(tmp), case["files"])
        result = engine.run_spec(
            compilation.spec,
            Path(tmp),
            artifact_class=ArtifactClass.SYNTHETIC,
            checked_at=EVAL_TIMESTAMP,
        )
    expected = Verdict(case["expected_verdict"])
    return {
        "id": case["id"],
        "expected": expected.value,
        "actual": result.verdict.value,
        "correct": result.verdict is expected,
        "assumptions": list(compilation.assumptions),
    }


def run_evals(cases_path: Path = CASES_PATH) -> dict[str, Any]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    details = [run_case(case) for case in cases]
    correct = sum(1 for d in details if d["correct"])
    return {
        "schema": "ironrule.eval_report/1.0",
        "artifact_class": ArtifactClass.SYNTHETIC.value,
        "evaluated_at": EVAL_TIMESTAMP,
        "cases": len(details),
        "correct": correct,
        "accuracy": correct / len(details) if details else 0.0,
        "details": details,
    }


def main() -> None:
    report = run_evals()
    RESULTS_PATH.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"evals: {report['correct']}/{report['cases']} "
          f"correct (accuracy={report['accuracy']:.2f}) -> {RESULTS_PATH}")


if __name__ == "__main__":
    main()
