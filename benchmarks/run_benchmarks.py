"""Deterministic micro-benchmark for the static invariant runner (Day 3).

Generates a seeded synthetic corpus, runs a lint scan over it, and reports
corpus shape, hit counts, and elapsed wall time. Counts are reproducible;
elapsed_ms is informational only.

Run: ``python3 -m benchmarks.run_benchmarks`` (writes benchmarks/results.json).
"""
from __future__ import annotations

import json
import random
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from src.runner import scan, scannable_files
from src.schemas import ArtifactClass

RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

_FILE_COUNT = 200
_LINES_PER_FILE = 100
_PATTERN = re.compile(r"password|ssn|api_key")
_SEED = 0


def generate_corpus(root: Path) -> dict[str, Any]:
    """Write a deterministic synthetic tree; ~5% of files get a planted hit."""
    rng = random.Random(_SEED)
    lines = 0
    for i in range(_FILE_COUNT):
        path = root / f"pkg/mod_{i:03d}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        body = [
            f"def handler_{i}_{no}(): return {rng.randint(0, 999)}"
            for no in range(_LINES_PER_FILE)
        ]
        if rng.random() < 0.05:
            secret = rng.choice(["password", "ssn", "api_key"])
            body[rng.randrange(_LINES_PER_FILE)] = f"{secret} = 'x'"
        path.write_text("\n".join(body) + "\n", encoding="utf-8")
        lines += len(body)
    return {"files": _FILE_COUNT, "lines": lines, "seed": _SEED}


def run_benchmark() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        corpus = generate_corpus(root)
        started = time.perf_counter()
        hits = scan(_PATTERN, root)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        return {
            "schema": "ironrule.benchmark/1.0",
            "artifact_class": ArtifactClass.SYNTHETIC.value,
            "benchmark": "lint_scan",
            "pattern": _PATTERN.pattern,
            "corpus": corpus,
            "scanned_files": len(scannable_files(root)),
            "files_with_hits": len(hits),
            "total_hits": sum(len(v) for v in hits.values()),
            "elapsed_ms": elapsed_ms,
        }


def main() -> None:
    report = run_benchmark()
    RESULTS_PATH.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"benchmark: {report['scanned_files']} files, "
          f"{report['total_hits']} hits, {report['elapsed_ms']} ms -> {RESULTS_PATH}")


if __name__ == "__main__":
    main()
