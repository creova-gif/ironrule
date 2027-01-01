"""Patch-equivalence verification for ironrule (the legacy-repair wedge).

Verifies the same rules against a baseline tree and a patched tree, then
compares per-spec verdicts. The patch gate blocks when:

- any spec regressed (e.g. passed -> violated / failed / inconclusive), or
- the patched tree carries any blocking gate decision.

A spec violated before and still violated does not block the patch itself —
the repair flow is allowed to converge legacy code incrementally.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.native import native_diff
from src.schemas import ArtifactClass, Record, Rule, Verdict
from src.verify import VerificationReport, verify_rules

_REGRESSION = frozenset({
    (Verdict.PASSED, Verdict.FAILED),
    (Verdict.PASSED, Verdict.VIOLATED),
    (Verdict.PASSED, Verdict.INCONCLUSIVE),
    (Verdict.FAILED, Verdict.VIOLATED),
})


@dataclass(frozen=True)
class SpecDelta:
    spec_id: str
    baseline: Verdict
    current: Verdict
    regression: bool


@dataclass(frozen=True)
class PatchReport:
    baseline: VerificationReport
    current: VerificationReport
    deltas: tuple[SpecDelta, ...]
    # Construct-level diff evidence from the native differ, when requested.
    structural: dict[str, Any] | None = None

    @property
    def regressions(self) -> tuple[SpecDelta, ...]:
        return tuple(d for d in self.deltas if d.regression)

    @property
    def blocked(self) -> bool:
        return bool(self.regressions) or self.current.blocked

    def records(self) -> tuple[Record, ...]:
        return self.baseline.records() + self.current.records()

    def summary(self) -> dict[str, Any]:
        return {
            "baseline": self.baseline.target,
            "current": self.current.target,
            "artifact_class": self.current.artifact_class.value,
            "verified_at": self.current.verified_at,
            "specs": len(self.current.specs),
            "deltas": [
                {
                    "spec_id": d.spec_id,
                    "baseline": d.baseline.value,
                    "current": d.current.value,
                    "regression": d.regression,
                }
                for d in self.deltas
            ],
            "regressions": len(self.regressions),
            "blocked": self.blocked,
            "structural": (self.structural or {}).get("summary"),
        }


def verify_patch(
    rules: Iterable[Rule],
    baseline_root: Path,
    current_root: Path,
    *,
    artifact_class: ArtifactClass = ArtifactClass.SYNTHETIC,
    verified_at: str | None = None,
    exclude: Iterable[str] = (),
    native: bool = False,
    structural: bool = False,
) -> PatchReport:
    """Verify rules against baseline and patched trees and diff the verdicts."""
    rule_list = list(rules)
    baseline = verify_rules(rule_list, baseline_root,
                            artifact_class=artifact_class,
                            verified_at=verified_at, exclude=exclude,
                            native=native)
    current = verify_rules(rule_list, current_root,
                           artifact_class=artifact_class,
                           verified_at=verified_at, exclude=exclude,
                           native=native)
    base_by_spec = {r.spec_id: r for r in baseline.results}
    curr_by_spec = {r.spec_id: r for r in current.results}
    deltas = tuple(
        SpecDelta(
            spec_id=spec_id,
            baseline=base_by_spec[spec_id].verdict,
            current=curr_by_spec[spec_id].verdict,
            regression=(base_by_spec[spec_id].verdict,
                        curr_by_spec[spec_id].verdict) in _REGRESSION,
        )
        for spec_id in sorted(base_by_spec.keys() & curr_by_spec.keys())
        if base_by_spec[spec_id].verdict is not curr_by_spec[spec_id].verdict
    )
    structural_doc = (
        native_diff(baseline_root, current_root) if structural else None)
    return PatchReport(
        baseline=baseline,
        current=current,
        deltas=deltas,
        structural=structural_doc,
    )
