"""Static invariant runner for ironrule (Day 3).

Executes LINT and CONTRACT invariants by scanning a source tree with the
invariant's regex expression, then maps hits to a verdict using the parent
spec's quantifier and scope:

- NEVER: any hit -> VIOLATED; no hits -> PASSED
- ALWAYS + scope file: every scanned file must contain a hit, else FAILED
- ALWAYS + wider scope: at least one hit -> PASSED, else FAILED
- EVENTUALLY: INCONCLUSIVE (liveness cannot be proven statically)
- TYPECHECK / BUDGET / CUSTOM kinds: INCONCLUSIVE (no static runner yet)
"""
from __future__ import annotations

import re
from pathlib import Path

from src.schemas import (
    Invariant,
    InvariantKind,
    PropertySpec,
    Quantifier,
    Scope,
    Verdict,
)

SCANNABLE_EXTENSIONS = frozenset({
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".c",
    ".cpp", ".h", ".hpp", ".rb", ".txt", ".md", ".toml", ".yaml", ".yml",
    ".json", ".sql", ".sh",
})

_SKIP_DIRS = frozenset({".git", "__pycache__", "node_modules", ".venv", "venv"})

_MAX_EVIDENCE = 50


def scannable_files(root: Path) -> list[Path]:
    files = [
        path for path in root.rglob("*")
        if path.is_file()
        and path.suffix in SCANNABLE_EXTENSIONS
        and not any(part in _SKIP_DIRS for part in path.parts)
    ]
    return sorted(files)


def scan(pattern: re.Pattern[str], root: Path) -> dict[Path, list[tuple[int, str]]]:
    """Return {file: [(line_no, line_text), ...]} for every file with a hit."""
    hits: dict[Path, list[tuple[int, str]]] = {}
    for path in scannable_files(root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        file_hits = [
            (no, line.strip()[:120])
            for no, line in enumerate(text.splitlines(), start=1)
            if pattern.search(line)
        ]
        if file_hits:
            hits[path] = file_hits
    return hits


def evaluate_invariant(
    spec: PropertySpec,
    invariant: Invariant,
    root: Path,
) -> tuple[Verdict, tuple[str, ...]]:
    """Run one invariant against a tree and return (verdict, evidence)."""
    if invariant.kind not in (InvariantKind.LINT, InvariantKind.CONTRACT):
        return Verdict.INCONCLUSIVE, (f"{invariant.kind.value}: no static runner",)
    if not invariant.expression:
        return Verdict.INCONCLUSIVE, ("empty predicate; spec needs authoring",)
    try:
        pattern = re.compile(invariant.expression)
    except re.error as exc:
        return Verdict.INCONCLUSIVE, (f"invalid expression: {exc}",)

    hits = scan(pattern, root)

    if spec.quantifier is Quantifier.NEVER:
        if hits:
            evidence = tuple(
                f"{path}:{no}: {line}"
                for path, file_hits in sorted(hits.items())
                for no, line in file_hits
            )[:_MAX_EVIDENCE]
            return Verdict.VIOLATED, evidence
        return Verdict.PASSED, ("no matching lines found",)

    if spec.quantifier is Quantifier.ALWAYS:
        if spec.scope is Scope.FILE:
            missing = [
                str(p) for p in scannable_files(root) if p not in hits
            ]
            if missing:
                return Verdict.FAILED, tuple(
                    f"missing pattern in {m}" for m in missing[:_MAX_EVIDENCE])
            return Verdict.PASSED, (f"pattern present in {len(hits)} file(s)",)
        if hits:
            return Verdict.PASSED, (f"pattern present in {len(hits)} file(s)",)
        return Verdict.FAILED, ("required pattern absent from tree",)

    return Verdict.INCONCLUSIVE, (
        "eventually/liveness cannot be proven by static scan",)
