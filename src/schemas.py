"""Core domain schemas for ironrule spec-first verification.

Every record is a frozen dataclass with a deterministic, content-addressed ID
and a ``to_dict``/``from_dict`` pair so customer data stays portable
(see docs/THREAT_MODEL.md: open, portable exports for all customer records).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar

SCHEMA_VERSION = "ironrule/1.0"


class SchemaError(ValueError):
    """Raised when a record cannot be parsed or fails schema validation."""


class RuleSource(str, Enum):
    PRODUCT = "product"
    COMPLIANCE = "compliance"
    SAFETY = "safety"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Quantifier(str, Enum):
    ALWAYS = "always"
    NEVER = "never"
    EVENTUALLY = "eventually"


class Scope(str, Enum):
    FILE = "file"
    MODULE = "module"
    REPO = "repo"
    RUNTIME = "runtime"


class InvariantKind(str, Enum):
    TYPECHECK = "typecheck"
    LINT = "lint"
    UNIT_TEST = "unit_test"
    CONTRACT = "contract"
    BUDGET = "budget"
    CUSTOM = "custom"


class GuardAction(str, Enum):
    BLOCK = "block"
    WARN = "warn"
    LOG = "log"


class Verdict(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    VIOLATED = "violated"
    INCONCLUSIVE = "inconclusive"


class ArtifactClass(str, Enum):
    """Provenance tag required on eval/benchmark/research artifacts."""

    SYNTHETIC = "synthetic"
    LABORATORY = "laboratory"
    PILOT = "pilot"
    PRODUCTION = "production"


def canonical_json(obj: Any) -> str:
    """Deterministic JSON used for IDs and export checksums."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def stable_id(prefix: str, payload: dict[str, Any]) -> str:
    digest = hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}-{digest}"


def _enum(enum_type: type[Enum], value: Any, field_name: str) -> Any:
    try:
        return enum_type(value)
    except ValueError as exc:
        allowed = ", ".join(e.value for e in enum_type)
        raise SchemaError(f"{field_name}: {value!r} not in [{allowed}]") from exc


def _require(data: dict[str, Any], name: str) -> Any:
    if name not in data:
        raise SchemaError(f"missing required field: {name}")
    return data[name]


def _strings(value: Any, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) for v in value):
        raise SchemaError(f"{field_name}: expected list of strings")
    return tuple(value)


@dataclass(frozen=True)
class Rule:
    """A written product, compliance, or safety rule — the human-authored input."""

    rule_id: str
    title: str
    body: str
    source: RuleSource
    severity: Severity
    tags: tuple[str, ...] = ()

    RECORD_TYPE: ClassVar[str] = "rule"

    @classmethod
    def create(
        cls,
        title: str,
        body: str,
        source: RuleSource,
        severity: Severity,
        tags: tuple[str, ...] = (),
    ) -> Rule:
        payload = {"title": title, "body": body, "source": source.value,
                   "severity": severity.value, "tags": list(tags)}
        return cls(stable_id("rule", payload), title, body, source, severity, tuple(tags))

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.RECORD_TYPE,
            "rule_id": self.rule_id,
            "title": self.title,
            "body": self.body,
            "source": self.source.value,
            "severity": self.severity.value,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rule:
        return cls(
            rule_id=str(_require(data, "rule_id")),
            title=str(_require(data, "title")),
            body=str(_require(data, "body")),
            source=_enum(RuleSource, _require(data, "source"), "source"),
            severity=_enum(Severity, _require(data, "severity"), "severity"),
            tags=_strings(data.get("tags", ()), "tags"),
        )


@dataclass(frozen=True)
class PropertySpec:
    """A machine-checkable property compiled from a Rule.

    ``bound`` bounds EVENTUALLY specs to the first N trace events;
    ``None`` means unbounded. Additive field — records without it parse.
    """

    spec_id: str
    rule_id: str
    subject: str
    quantifier: Quantifier
    predicate: str
    scope: Scope
    rationale: str = ""
    bound: int | None = None

    RECORD_TYPE: ClassVar[str] = "property_spec"

    @classmethod
    def create(
        cls,
        rule_id: str,
        subject: str,
        quantifier: Quantifier,
        predicate: str,
        scope: Scope,
        rationale: str = "",
        bound: int | None = None,
    ) -> PropertySpec:
        if bound is not None and bound < 1:
            raise SchemaError("bound: expected positive int")
        payload: dict[str, Any] = {"rule_id": rule_id, "subject": subject,
                   "quantifier": quantifier.value, "predicate": predicate,
                   "scope": scope.value, "rationale": rationale}
        if bound is not None:
            payload["bound"] = bound
        return cls(stable_id("spec", payload), rule_id, subject, quantifier,
                   predicate, scope, rationale, bound)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "type": self.RECORD_TYPE,
            "spec_id": self.spec_id,
            "rule_id": self.rule_id,
            "subject": self.subject,
            "quantifier": self.quantifier.value,
            "predicate": self.predicate,
            "scope": self.scope.value,
            "rationale": self.rationale,
        }
        if self.bound is not None:
            data["bound"] = self.bound
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PropertySpec:
        bound = data.get("bound")
        if bound is not None and (
                not isinstance(bound, int) or isinstance(bound, bool) or bound < 1):
            raise SchemaError("bound: expected positive int")
        return cls(
            spec_id=str(_require(data, "spec_id")),
            rule_id=str(_require(data, "rule_id")),
            subject=str(_require(data, "subject")),
            quantifier=_enum(Quantifier, _require(data, "quantifier"), "quantifier"),
            predicate=str(_require(data, "predicate")),
            scope=_enum(Scope, _require(data, "scope"), "scope"),
            rationale=str(data.get("rationale", "")),
            bound=bound,
        )


@dataclass(frozen=True)
class Invariant:
    """An executable invariant generated from a PropertySpec."""

    invariant_id: str
    spec_id: str
    kind: InvariantKind
    expression: str
    message: str

    RECORD_TYPE: ClassVar[str] = "invariant"

    @classmethod
    def create(
        cls, spec_id: str, kind: InvariantKind, expression: str, message: str
    ) -> Invariant:
        payload = {"spec_id": spec_id, "kind": kind.value,
                   "expression": expression, "message": message}
        return cls(stable_id("inv", payload), spec_id, kind, expression, message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.RECORD_TYPE,
            "invariant_id": self.invariant_id,
            "spec_id": self.spec_id,
            "kind": self.kind.value,
            "expression": self.expression,
            "message": self.message,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Invariant:
        return cls(
            invariant_id=str(_require(data, "invariant_id")),
            spec_id=str(_require(data, "spec_id")),
            kind=_enum(InvariantKind, _require(data, "kind"), "kind"),
            expression=str(_require(data, "expression")),
            message=str(_require(data, "message")),
        )


@dataclass(frozen=True)
class RuntimeGuard:
    """An enforcement point binding a PropertySpec to an action on a surface."""

    guard_id: str
    spec_id: str
    action: GuardAction
    surface: str

    RECORD_TYPE: ClassVar[str] = "runtime_guard"

    @classmethod
    def create(cls, spec_id: str, action: GuardAction, surface: str) -> RuntimeGuard:
        payload = {"spec_id": spec_id, "action": action.value, "surface": surface}
        return cls(stable_id("guard", payload), spec_id, action, surface)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.RECORD_TYPE,
            "guard_id": self.guard_id,
            "spec_id": self.spec_id,
            "action": self.action.value,
            "surface": self.surface,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RuntimeGuard:
        return cls(
            guard_id=str(_require(data, "guard_id")),
            spec_id=str(_require(data, "spec_id")),
            action=_enum(GuardAction, _require(data, "action"), "action"),
            surface=str(_require(data, "surface")),
        )


@dataclass(frozen=True)
class CheckResult:
    """The recorded outcome of evaluating a spec against code or behavior."""

    result_id: str
    spec_id: str
    verdict: Verdict
    engine: str
    checked_at: str
    artifact_class: ArtifactClass
    evidence: tuple[str, ...] = ()

    RECORD_TYPE: ClassVar[str] = "check_result"

    @classmethod
    def create(
        cls,
        spec_id: str,
        verdict: Verdict,
        engine: str,
        checked_at: str,
        artifact_class: ArtifactClass,
        evidence: tuple[str, ...] = (),
    ) -> CheckResult:
        payload = {"spec_id": spec_id, "verdict": verdict.value, "engine": engine,
                   "checked_at": checked_at, "artifact_class": artifact_class.value,
                   "evidence": list(evidence)}
        return cls(stable_id("result", payload), spec_id, verdict, engine,
                   checked_at, artifact_class, tuple(evidence))

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.RECORD_TYPE,
            "result_id": self.result_id,
            "spec_id": self.spec_id,
            "verdict": self.verdict.value,
            "engine": self.engine,
            "checked_at": self.checked_at,
            "artifact_class": self.artifact_class.value,
            "evidence": list(self.evidence),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CheckResult:
        return cls(
            result_id=str(_require(data, "result_id")),
            spec_id=str(_require(data, "spec_id")),
            verdict=_enum(Verdict, _require(data, "verdict"), "verdict"),
            engine=str(_require(data, "engine")),
            checked_at=str(_require(data, "checked_at")),
            artifact_class=_enum(
                ArtifactClass, _require(data, "artifact_class"), "artifact_class"),
            evidence=_strings(data.get("evidence", ()), "evidence"),
        )


@dataclass(frozen=True)
class AuditEvent:
    """An append-only audit record; ``prev_event_id`` chains events (Day 2 engine)."""

    event_id: str
    sequence: int
    kind: str
    payload_digest: str
    occurred_at: str
    prev_event_id: str = ""

    RECORD_TYPE: ClassVar[str] = "audit_event"

    @classmethod
    def create(
        cls,
        sequence: int,
        kind: str,
        payload_digest: str,
        occurred_at: str,
        prev_event_id: str = "",
    ) -> AuditEvent:
        payload = {"sequence": sequence, "kind": kind,
                   "payload_digest": payload_digest, "occurred_at": occurred_at,
                   "prev_event_id": prev_event_id}
        return cls(stable_id("event", payload), sequence, kind,
                   payload_digest, occurred_at, prev_event_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.RECORD_TYPE,
            "event_id": self.event_id,
            "sequence": self.sequence,
            "kind": self.kind,
            "payload_digest": self.payload_digest,
            "occurred_at": self.occurred_at,
            "prev_event_id": self.prev_event_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AuditEvent:
        sequence = _require(data, "sequence")
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 0:
            raise SchemaError("sequence: expected non-negative int")
        return cls(
            event_id=str(_require(data, "event_id")),
            sequence=sequence,
            kind=str(_require(data, "kind")),
            payload_digest=str(_require(data, "payload_digest")),
            occurred_at=str(_require(data, "occurred_at")),
            prev_event_id=str(data.get("prev_event_id", "")),
        )


Record = Rule | PropertySpec | Invariant | RuntimeGuard | CheckResult | AuditEvent

RECORD_TYPES: dict[str, type[Record]] = {
    cls.RECORD_TYPE: cls
    for cls in (Rule, PropertySpec, Invariant, RuntimeGuard, CheckResult, AuditEvent)
}


def record_from_dict(data: dict[str, Any]) -> Record:
    record_type = data.get("type")
    cls = RECORD_TYPES.get(str(record_type))
    if cls is None:
        raise SchemaError(f"unknown record type: {record_type!r}")
    return cls.from_dict(data)
