"""Built-in open-source rulepacks.

Free packs ship in ``src/rulepacks/`` and load without a license; the
CLI falls back to the licensed tier for vertical packs. Mirrors the
licensed JSON shape: {"name", "framework", "rules": [...]}.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from src.schemas import Rule, RuleSource, Severity

_PACK_DIR = Path(__file__).resolve().parent / "rulepacks"

AVAILABLE_PACKS = ("baseline",)


@dataclass(frozen=True)
class Rulepack:
    name: str
    framework: str
    rules: tuple[Rule, ...]


class UnknownRulepack(ValueError):
    """Raised when a requested built-in rulepack does not exist."""


def load_pack(name: str) -> Rulepack:
    """Load a built-in rulepack by name. No license required."""
    path = _PACK_DIR / f"{name}.json"
    if not path.is_file():
        raise UnknownRulepack(
            f"unknown built-in rulepack {name!r}; "
            f"available: {', '.join(AVAILABLE_PACKS)}")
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
