"""Primary verification engine for ironrule (Day 2).

Drives the spec-first pipeline — Rule -> PropertySpec -> Invariant /
RuntimeGuard -> CheckResult — and records every action on a hash-chained
:class:`AuditLog` so verification history is tamper-evident.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.audit import AuditLog
from src.compiler import Compilation, compile_rule_text
from src.runner import evaluate_invariant
from src.schemas import (
    ArtifactClass,
    CheckResult,
    GuardAction,
    Invariant,
    InvariantKind,
    PropertySpec,
    Quantifier,
    Rule,
    RuntimeGuard,
    Scope,
    Severity,
    Verdict,
)

DEFAULT_INVARIANT_KIND: dict[Quantifier, InvariantKind] = {
    Quantifier.NEVER: InvariantKind.LINT,
    Quantifier.ALWAYS: InvariantKind.CONTRACT,
    Quantifier.EVENTUALLY: InvariantKind.UNIT_TEST,
}

DEFAULT_GUARD_ACTION: dict[Severity, GuardAction] = {
    Severity.CRITICAL: GuardAction.BLOCK,
    Severity.WARNING: GuardAction.WARN,
    Severity.INFO: GuardAction.LOG,
}

DEFAULT_SURFACE = "pre-merge"


def fold_verdicts(verdicts: Iterable[Verdict]) -> Verdict:
    """Aggregate per-invariant verdicts into a single spec verdict."""
    vs = set(verdicts)
    if not vs:
        return Verdict.INCONCLUSIVE
    if Verdict.VIOLATED in vs:
        return Verdict.VIOLATED
    if Verdict.FAILED in vs:
        return Verdict.FAILED
    if vs == {Verdict.PASSED}:
        return Verdict.PASSED
    return Verdict.INCONCLUSIVE


class VerificationEngine:
    """Compiles rules into executable specs and records check outcomes."""

    def __init__(self, audit: AuditLog | None = None, name: str = "ironrule-core") -> None:
        self.audit = audit if audit is not None else AuditLog()
        self.name = name

    def _audit(self, kind: str, payload: dict[str, Any]) -> None:
        self.audit.append(kind, payload)

    def compile_rule(
        self,
        rule: Rule,
        *,
        subject: str,
        quantifier: Quantifier,
        predicate: str,
        scope: Scope,
        rationale: str = "",
        bound: int | None = None,
    ) -> PropertySpec:
        spec = PropertySpec.create(
            rule_id=rule.rule_id,
            subject=subject,
            quantifier=quantifier,
            predicate=predicate,
            scope=scope,
            rationale=rationale,
            bound=bound,
        )
        self._audit("spec.compiled", spec.to_dict())
        return spec

    def compile_auto(self, rule: Rule) -> Compilation:
        """Heuristically compile a written rule (see src/compiler.py)."""
        compilation = compile_rule_text(rule)
        self._audit("spec.compiled", compilation.spec.to_dict())
        return compilation

    def generate_invariants(self, spec: PropertySpec) -> tuple[Invariant, ...]:
        kind = DEFAULT_INVARIANT_KIND[spec.quantifier]
        invariant = Invariant.create(
            spec_id=spec.spec_id,
            kind=kind,
            expression=spec.predicate,
            message=f"{spec.quantifier.value}: {spec.subject}",
        )
        self._audit("invariant.generated", invariant.to_dict())
        return (invariant,)

    def generate_guard(
        self,
        spec: PropertySpec,
        severity: Severity,
        surface: str = DEFAULT_SURFACE,
    ) -> RuntimeGuard:
        guard = RuntimeGuard.create(
            spec_id=spec.spec_id,
            action=DEFAULT_GUARD_ACTION[severity],
            surface=surface,
        )
        self._audit("guard.generated", guard.to_dict())
        return guard

    def record_check(
        self,
        spec: PropertySpec,
        verdicts: Iterable[Verdict],
        *,
        evidence: tuple[str, ...] = (),
        artifact_class: ArtifactClass = ArtifactClass.SYNTHETIC,
        checked_at: str | None = None,
    ) -> CheckResult:
        result = CheckResult.create(
            spec_id=spec.spec_id,
            verdict=fold_verdicts(verdicts),
            engine=self.name,
            checked_at=checked_at or datetime.now(UTC).isoformat(),
            artifact_class=artifact_class,
            evidence=evidence,
        )
        self._audit("check.completed", result.to_dict())
        return result

    def run_spec(
        self,
        spec: PropertySpec,
        root: Path,
        *,
        invariants: tuple[Invariant, ...] | None = None,
        artifact_class: ArtifactClass = ArtifactClass.SYNTHETIC,
        checked_at: str | None = None,
        exclude: Iterable[str] = (),
        only: Iterable[str] | None = None,
        native: bool = False,
    ) -> CheckResult:
        """End-to-end: run a spec's invariants over a tree, record the verdict."""
        invs = invariants if invariants is not None else self.generate_invariants(spec)
        verdicts: list[Verdict] = []
        evidence: list[str] = []
        for invariant in invs:
            verdict, ev = evaluate_invariant(
                spec, invariant, root, exclude=exclude, only=only,
                native=native)
            verdicts.append(verdict)
            evidence.extend(ev)
        return self.record_check(
            spec,
            verdicts,
            evidence=tuple(evidence),
            artifact_class=artifact_class,
            checked_at=checked_at,
        )
