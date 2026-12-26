"""Post-release behavior drift monitoring (Enterprise tier).

Compares a baseline set of CheckResults against current results per spec:
verdict regressions (e.g. passed -> violated), specs that gained or lost
coverage, and an overall drifted flag for routine safety monitoring.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ee.license_check import require_enterprise
from src.schemas import CheckResult, Verdict

_REGRESSION = frozenset({
    (Verdict.PASSED, Verdict.FAILED),
    (Verdict.PASSED, Verdict.VIOLATED),
    (Verdict.PASSED, Verdict.INCONCLUSIVE),
    (Verdict.FAILED, Verdict.VIOLATED),
})


@dataclass(frozen=True)
class DriftSignal:
    spec_id: str
    baseline: Verdict
    current: Verdict
    regression: bool


@dataclass(frozen=True)
class DriftReport:
    signals: tuple[DriftSignal, ...]
    new_specs: tuple[str, ...]
    lost_specs: tuple[str, ...]
    drifted: bool


def detect_drift(
    baseline: Iterable[CheckResult],
    current: Iterable[CheckResult],
) -> DriftReport:
    """Compare baseline vs current results keyed by spec_id.

    For repeated checks on one spec, pass the latest result per spec;
    the latest per spec_id wins in both inputs.
    """
    require_enterprise("drift-monitoring")
    base = {r.spec_id: r for r in baseline}
    curr = {r.spec_id: r for r in current}
    signals: list[DriftSignal] = []
    for spec_id in sorted(base.keys() & curr.keys()):
        b, c = base[spec_id], curr[spec_id]
        if b.verdict is not c.verdict:
            signals.append(DriftSignal(
                spec_id=spec_id,
                baseline=b.verdict,
                current=c.verdict,
                regression=(b.verdict, c.verdict) in _REGRESSION,
            ))
    return DriftReport(
        signals=tuple(signals),
        new_specs=tuple(sorted(curr.keys() - base.keys())),
        lost_specs=tuple(sorted(base.keys() - curr.keys())),
        drifted=bool(signals) or bool(base.keys() - curr.keys()),
    )
