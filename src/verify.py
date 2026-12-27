"""End-to-end verification orchestration for ironrule (Day 5).

Runs the full pipeline over a target tree — compile every rule, generate
its guard and invariants, evaluate, and fold each guard action against the
verdict into a :class:`GateDecision`. A BLOCK guard blocks unless the spec
is proven PASSED; inconclusive evidence blocks a blocking gate by design.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.engine import VerificationEngine
from src.schemas import (
    ArtifactClass,
    AuditEvent,
    CheckResult,
    GuardAction,
    PropertySpec,
    Record,
    Rule,
    RuntimeGuard,
    Verdict,
)


@dataclass(frozen=True)
class GateDecision:
    spec_id: str
    guard_id: str
    action: GuardAction
    verdict: Verdict
    blocked: bool


@dataclass(frozen=True)
class VerificationReport:
    schema_version: str
    artifact_class: ArtifactClass
    verified_at: str
    target: str
    specs: tuple[PropertySpec, ...]
    guards: tuple[RuntimeGuard, ...]
    results: tuple[CheckResult, ...]
    events: tuple[AuditEvent, ...]
    decisions: tuple[GateDecision, ...]

    @property
    def blocked(self) -> bool:
        return any(d.blocked for d in self.decisions)

    def records(self) -> tuple[Record, ...]:
        return self.specs + self.guards + self.results + self.events

    def summary(self) -> dict[str, Any]:
        verdict_counts: dict[str, int] = {}
        for result in self.results:
            v = result.verdict.value
            verdict_counts[v] = verdict_counts.get(v, 0) + 1
        return {
            "target": self.target,
            "artifact_class": self.artifact_class.value,
            "verified_at": self.verified_at,
            "specs": len(self.specs),
            "verdicts": verdict_counts,
            "blocked": self.blocked,
            "decisions": [
                {
                    "spec_id": d.spec_id,
                    "action": d.action.value,
                    "verdict": d.verdict.value,
                    "blocked": d.blocked,
                }
                for d in self.decisions
            ],
        }


def verify_rules(
    rules: Iterable[Rule],
    root: Path,
    *,
    engine: VerificationEngine | None = None,
    artifact_class: ArtifactClass = ArtifactClass.SYNTHETIC,
    verified_at: str | None = None,
    exclude: Iterable[str] = (),
    only: Iterable[str] | None = None,
    native: bool = False,
) -> VerificationReport:
    """Verify a set of rules against a source tree, end to end."""
    engine = engine if engine is not None else VerificationEngine()
    at = verified_at or datetime.now(UTC).isoformat()
    specs: list[PropertySpec] = []
    guards: list[RuntimeGuard] = []
    results: list[CheckResult] = []
    for rule in rules:
        spec = engine.compile_auto(rule).spec
        guard = engine.generate_guard(spec, rule.severity)
        result = engine.run_spec(
            spec, root, artifact_class=artifact_class, checked_at=at,
            exclude=exclude, only=only, native=native)
        specs.append(spec)
        guards.append(guard)
        results.append(result)
    decisions = tuple(
        GateDecision(
            spec_id=guard.spec_id,
            guard_id=guard.guard_id,
            action=guard.action,
            verdict=result.verdict,
            blocked=guard.action is GuardAction.BLOCK
            and result.verdict is not Verdict.PASSED,
        )
        for guard, result in zip(guards, results, strict=True)
    )
    return VerificationReport(
        schema_version="ironrule.report/1.0",
        artifact_class=artifact_class,
        verified_at=at,
        target=str(root),
        specs=tuple(specs),
        guards=tuple(guards),
        results=tuple(results),
        events=engine.audit.events,
        decisions=decisions,
    )
