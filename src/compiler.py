"""Heuristic spec-to-property compiler (frontier core, Day 3).

Best-effort extraction of a :class:`PropertySpec` from a written rule. The
compiler is deterministic and reports every inference it makes as an
``assumption`` so humans can audit or override each compiled field.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from src.schemas import PropertySpec, Quantifier, Rule, Scope

_NEVER = (
    r"\bnever\b", r"\bmust not\b", r"\bshall not\b", r"\bdo not\b",
    r"\bforbidden\b", r"\bprohibited\b",
)
_ALWAYS = (
    r"\balways\b", r"\bmust\b", r"\bshall\b", r"\brequired\b",
)
_EVENTUALLY = (
    r"\beventually\b", r"\bwithin\s+\d+\b", r"\bdeadline\b", r"\bresponds? in\b",
)
_SCOPE_PATTERNS = (
    (Scope.FILE, (r"\bevery file\b", r"\beach file\b", r"\bper[- ]file\b")),
    (Scope.MODULE, (r"\bmodule\b", r"\bpackage\b")),
    (Scope.RUNTIME, (r"\bruntime\b", r"\bproduction\b", r"\bdeployed\b",
                     r"\bpost[- ]release\b")),
)
_BACKTICKED = re.compile(r"`([^`]+)`")
_WITHIN = re.compile(r"\bwithin\s+(\d+)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Compilation:
    """A compiled spec plus the human-auditable assumptions behind it."""

    spec: PropertySpec
    assumptions: tuple[str, ...]


def _detect(body: str, patterns: tuple[str, ...]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            return match.group(0)
    return None


def _detect_quantifier(body: str, notes: list[str]) -> Quantifier:
    if hit := _detect(body, _NEVER):
        notes.append(f"quantifier=never via {hit!r}")
        return Quantifier.NEVER
    if hit := _detect(body, _EVENTUALLY):
        notes.append(f"quantifier=eventually via {hit!r}")
        return Quantifier.EVENTUALLY
    if hit := _detect(body, _ALWAYS):
        notes.append(f"quantifier=always via {hit!r}")
        return Quantifier.ALWAYS
    notes.append("quantifier defaulted to always (no marker found)")
    return Quantifier.ALWAYS


def _detect_scope(body: str, notes: list[str]) -> Scope:
    for scope, patterns in _SCOPE_PATTERNS:
        if hit := _detect(body, patterns):
            notes.append(f"scope={scope.value} via {hit!r}")
            return scope
    notes.append("scope defaulted to repo")
    return Scope.REPO


def compile_rule_text(rule: Rule) -> Compilation:
    """Compile a written rule into a PropertySpec with explicit assumptions."""
    notes: list[str] = []
    quantifier = _detect_quantifier(rule.body, notes)
    scope = _detect_scope(rule.body, notes)
    backticked = _BACKTICKED.findall(rule.body)
    if backticked:
        predicate = backticked[0]
        notes.append("predicate extracted from backticked pattern")
    else:
        predicate = ""
        notes.append("no backticked predicate; manual authoring required")
    bound: int | None = None
    if quantifier is Quantifier.EVENTUALLY and (
            match := _WITHIN.search(rule.body)):
        bound = int(match.group(1))
        notes.append(f"bound={bound} events via 'within {bound}'")
    spec = PropertySpec.create(
        rule_id=rule.rule_id,
        subject=rule.title,
        quantifier=quantifier,
        predicate=predicate,
        scope=scope,
        rationale="; ".join(notes),
        bound=bound,
    )
    return Compilation(spec=spec, assumptions=tuple(notes))
