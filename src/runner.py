"""Static invariant runner for ironrule (Day 3).

Executes LINT and CONTRACT invariants by scanning a source tree with the
invariant's regex expression, then maps hits to a verdict using the parent
spec's quantifier and scope:

- NEVER: any hit -> VIOLATED; no hits -> PASSED
- ALWAYS + scope file: every scanned file must contain a hit, else FAILED
- ALWAYS + wider scope: at least one hit -> PASSED, else FAILED
- EVENTUALLY (UNIT_TEST kind): replay .jsonl/.ndjson trace events; a
  witness within spec.bound events (or anywhere when unbounded) -> PASSED,
  else FAILED; no trace files -> INCONCLUSIVE
- TYPECHECK / BUDGET / CUSTOM kinds: INCONCLUSIVE (no static runner yet)
"""
from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable
from pathlib import Path

from src.native import native_scan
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

TRACE_EXTENSIONS = frozenset({".jsonl", ".ndjson"})

_MAX_EVIDENCE = 50


def _excluded(path: Path, root: Path, exclude: Iterable[str]) -> bool:
    """True when the path (relative to root) matches any exclude glob."""
    rel = path.relative_to(root).as_posix()
    return any(fnmatch.fnmatch(rel, glob) for glob in exclude)


def trace_files(root: Path, *, exclude: Iterable[str] = ()) -> list[Path]:
    files = [
        path for path in root.rglob("*")
        if path.is_file()
        and path.suffix in TRACE_EXTENSIONS
        and not any(part in _SKIP_DIRS for part in path.parts)
        and not _excluded(path, root, exclude)
    ]
    return sorted(files)


def _iter_events(
    root: Path, *, exclude: Iterable[str] = ()
) -> list[tuple[str, str]]:
    """All trace events as (file:line, text), in deterministic order."""
    events: list[tuple[str, str]] = []
    for path in trace_files(root, exclude=exclude):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for no, line in enumerate(lines, start=1):
            if line.strip():
                events.append((f"{path}:{no}", line.strip()))
    return events


def scannable_files(
    root: Path,
    *,
    exclude: Iterable[str] = (),
    only: Iterable[str] | None = None,
) -> list[Path]:
    scope = frozenset(only) if only is not None else None
    files = [
        path for path in root.rglob("*")
        if path.is_file()
        and path.suffix in SCANNABLE_EXTENSIONS
        and not any(part in _SKIP_DIRS for part in path.parts)
        and not _excluded(path, root, exclude)
        and (scope is None
             or path.relative_to(root).as_posix() in scope)
    ]
    return sorted(files)


def scan(
    pattern: re.Pattern[str],
    root: Path,
    *,
    exclude: Iterable[str] = (),
    only: Iterable[str] | None = None,
) -> dict[Path, list[tuple[int, str]]]:
    """Return {file: [(line_no, line_text), ...]} for every file with a hit."""
    hits: dict[Path, list[tuple[int, str]]] = {}
    for path in scannable_files(root, exclude=exclude, only=only):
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
    *,
    exclude: Iterable[str] = (),
    only: Iterable[str] | None = None,
    native: bool = False,
) -> tuple[Verdict, tuple[str, ...]]:
    """Run one invariant against a tree and return (verdict, evidence)."""
    if invariant.kind is InvariantKind.UNIT_TEST:
        return _evaluate_trace(spec, invariant, root, exclude=exclude)
    if invariant.kind not in (InvariantKind.LINT, InvariantKind.CONTRACT):
        return Verdict.INCONCLUSIVE, (f"{invariant.kind.value}: no static runner",)
    if not invariant.expression:
        return Verdict.INCONCLUSIVE, ("empty predicate; spec needs authoring",)
    try:
        pattern = re.compile(invariant.expression)
    except re.error as exc:
        return Verdict.INCONCLUSIVE, (f"invalid expression: {exc}",)

    hits = (native_scan(pattern, root, exclude=exclude, only=only)
            if native else None)
    if hits is None:
        hits = scan(pattern, root, exclude=exclude, only=only)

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
                str(p) for p in scannable_files(
                    root, exclude=exclude, only=only)
                if p not in hits
            ]
            if missing:
                return Verdict.FAILED, tuple(
                    f"missing pattern in {m}" for m in missing[:_MAX_EVIDENCE])
            return Verdict.PASSED, (f"pattern present in {len(hits)} file(s)",)
        if hits:
            return Verdict.PASSED, (f"pattern present in {len(hits)} file(s)",)
        return Verdict.FAILED, ("required pattern absent from tree",)

    return Verdict.INCONCLUSIVE, (
        "eventually specs need a UNIT_TEST invariant over trace files",)


def _evaluate_trace(
    spec: PropertySpec,
    invariant: Invariant,
    root: Path,
    *,
    exclude: Iterable[str] = (),
) -> tuple[Verdict, tuple[str, ...]]:
    if spec.quantifier is not Quantifier.EVENTUALLY:
        return Verdict.INCONCLUSIVE, (
            (f"unit_test invariant needs an eventually spec, got "
             f"{spec.quantifier.value}"),)
    if not invariant.expression:
        return Verdict.INCONCLUSIVE, ("empty predicate; spec needs authoring",)
    try:
        pattern = re.compile(invariant.expression)
    except re.error as exc:
        return Verdict.INCONCLUSIVE, (f"invalid expression: {exc}",)

    events = _iter_events(root, exclude=exclude)
    if not events:
        return Verdict.INCONCLUSIVE, (
            "no .jsonl/.ndjson trace files found",)

    bound = spec.bound
    window = events[:bound] if bound is not None else events
    for i, (loc, line) in enumerate(window, start=1):
        if pattern.search(line):
            return Verdict.PASSED, (
                f"witnessed at event {i}: {loc} {line[:120]}",)
    limit = f"first {bound}" if bound is not None else "all"
    return Verdict.FAILED, (
        f"no witness in {limit} event(s) ({len(events)} total)",)
