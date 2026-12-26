"""Vertical compliance rulepacks (Enterprise tier).

Ships curated rules per regulated vertical — fintech, medtech,
safety-critical — gated behind ``IRONRULE_LICENSE_KEY``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ee.license_check import require_enterprise
from src.schemas import Rule, RuleSource, Severity

_PACK_DIR = Path(__file__).resolve().parent / "rulepacks"

AVAILABLE_PACKS = ("fintech", "medtech", "safety_critical")


@dataclass(frozen=True)
class Rulepack:
    name: str
    framework: str
    rules: tuple[Rule, ...]


class UnknownRulepack(ValueError):
    """Raised when a requested vertical rulepack does not exist."""


def load_rulepack(name: str) -> Rulepack:
    """Load a vertical rulepack by name. Requires an enterprise license."""
    require_enterprise(f"rulepack:{name}")
    path = _PACK_DIR / f"{name}.json"
    if not path.is_file():
        raise UnknownRulepack(
            f"unknown rulepack {name!r}; available: {', '.join(AVAILABLE_PACKS)}")
    data = json.loads(path.read_text(encoding="utf-8"))
    rules = tuple(
        Rule.create(
            title=r["title"],
            body=r["body"],
            source=RuleSource(r["source"]),
            severity=Severity(r["severity"]),
            tags=tuple(r.get("tags", ())),
        )
        for r in data["rules"]
    )
    return Rulepack(name=data["name"], framework=data["framework"], rules=rules)
