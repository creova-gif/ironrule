"""Bridge to the optional native scanner (``rust/ironrule-scan``).

The Rust binary performs the same tree scan as ``runner.scan`` but masks
comments and string literals first, eliminating false positives inside
dead text. It is an accelerator, never a requirement: when the binary is
absent the Python regex path is used and results are unchanged.

Resolution order for the binary: ``IRONRULE_SCANNER`` env var, then
``ironrule-scan`` on PATH, then ``rust/target/release/ironrule-scan``
relative to the repo root. Opt in per-run via ``verify --native`` or
``IRONRULE_NATIVE=1``.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve(name: str, env_var: str) -> Path | None:
    env = os.environ.get(env_var, "").strip()
    if env:
        path = Path(env)
        return path if path.is_file() else None
    on_path = shutil.which(name)
    if on_path:
        return Path(on_path)
    candidate = _REPO_ROOT / "rust" / "target" / "release" / name
    return candidate if candidate.is_file() else None


def native_binary() -> Path | None:
    """Locate the ironrule-scan binary, or None when unavailable."""
    return _resolve("ironrule-scan", "IRONRULE_SCANNER")


def diff_binary() -> Path | None:
    """Locate the ironrule-diff binary, or None when unavailable."""
    return _resolve("ironrule-diff", "IRONRULE_DIFF")


def native_requested() -> bool:
    return os.environ.get("IRONRULE_NATIVE", "").strip().lower() in (
        "1", "true", "yes", "on")


def native_scan(
    pattern: re.Pattern[str],
    root: Path,
    *,
    exclude: Iterable[str] = (),
    only: Iterable[str] | None = None,
) -> dict[Path, list[tuple[int, str]]] | None:
    """Run the native scanner; None when the binary is unavailable.

    Returns the same shape as ``runner.scan``:
    {file: [(line_no, line_text), ...]} for files with hits.
    ``only`` restricts the walk to root-relative paths (--files-from).
    """
    binary = native_binary()
    if binary is None:
        return None
    cmd = [str(binary), str(root), pattern.pattern]
    for glob in exclude:
        cmd += ["--exclude", glob]
    list_path = None
    if only is not None:
        fd, name = tempfile.mkstemp(prefix="ironrule-files-", text=True)
        list_path = name
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(sorted(only)))
        cmd += ["--files-from", name]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        if list_path is not None:
            Path(list_path).unlink(missing_ok=True)
    if proc.returncode != 0:
        return None
    hits: dict[Path, list[tuple[int, str]]] = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        path = root / record["path"]
        hits[path] = [(int(no), str(text)) for no, text in record["hits"]]
    return hits


def native_diff(baseline: Path, current: Path) -> dict[str, Any] | None:
    """Run the structural differ; None when the binary is unavailable.

    Returns the parsed JSON document: {"files": [...], "summary": {...}}.
    """
    binary = diff_binary()
    if binary is None:
        return None
    try:
        proc = subprocess.run(
            [str(binary), str(baseline), str(current)],
            capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode not in (0, 1):
        return None
    try:
        report: dict[str, Any] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    return report
