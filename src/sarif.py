"""SARIF 2.1.0 export for ironrule verification reports.

Maps each non-passed CheckResult to a SARIF result so CI systems that
consume SARIF (GitHub code scanning, GitLab code-quality) surface verdict
evidence as annotations instead of log text. Evidence strings from the
runners are ``path:line: text``; paths are rewritten relative to the
scanned tree so artifactLocation URIs stay repo-relative.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import Any

from src.schemas import Rule, Severity, Verdict
from src.verify import VerificationReport

SARIF_VERSION = "2.1.0"
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"

_LEVEL = {
    Severity.CRITICAL: "error",
    Severity.WARNING: "warning",
    Severity.INFO: "note",
}
_EVIDENCE = re.compile(r"^(?P<path>.+?):(?P<line>\d+): ?(?P<text>.*)$")


def _artifact_uri(path_text: str, root: Path) -> str | None:
    p = Path(path_text)
    rel: Path | PurePosixPath
    try:
        rel = p.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        rel = p if not p.is_absolute() else PurePosixPath(p.name)
    uri = PurePosixPath(rel).as_posix()
    return uri.lstrip("./") or None


def sarif_run(
    report: VerificationReport,
    rules: Iterable[Rule],
    *,
    tool_version: str,
    exit_code: int | None = None,
) -> dict[str, Any]:
    """Build one SARIF run from a verification report."""
    rules_by_id = {r.rule_id: r for r in rules}
    spec_by_id = {s.spec_id: s for s in report.specs}
    root = Path(report.target)

    sarif_rules = []
    seen = set()
    for spec in report.specs:
        if spec.spec_id in seen:
            continue
        seen.add(spec.spec_id)
        rule = rules_by_id.get(spec.rule_id)
        level = _LEVEL.get(rule.severity, "warning") if rule else "warning"
        sarif_rules.append({
            "id": spec.spec_id,
            "name": spec.subject or spec.spec_id,
            "shortDescription": {
                "text": rule.title if rule else (spec.subject or spec.spec_id)
            },
            "fullDescription": {
                "text": rule.body if rule else spec.predicate
            },
            "defaultConfiguration": {"level": level},
            "properties": {
                "quantifier": spec.quantifier.value,
                "severity": rule.severity.value if rule else "warning",
            },
        })

    results = []
    for res in report.results:
        if res.verdict is Verdict.PASSED:
            continue
        res_spec = spec_by_id.get(res.spec_id)
        rule = rules_by_id.get(res_spec.rule_id) if res_spec else None
        level = _LEVEL.get(rule.severity, "error") if rule else "error"
        locations = []
        for item in res.evidence:
            m = _EVIDENCE.match(item)
            if not m:
                continue
            uri = _artifact_uri(m.group("path"), root)
            if uri is None:
                continue
            locations.append({
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {
                        "startLine": int(m.group("line")),
                        "snippet": {"text": m.group("text")},
                    },
                }
            })
        message = res.evidence[0] if res.evidence else res.verdict.value
        result: dict[str, Any] = {
            "ruleId": res.spec_id,
            "level": level,
            "message": {
                "text": f"{res.verdict.value}: {message}"
            },
            "locations": locations or [{
                "physicalLocation": {
                    "artifactLocation": {"uri": "."},
                }
            }],
            "properties": {"verdict": res.verdict.value},
        }
        results.append(result)

    run: dict[str, Any] = {
        "tool": {
            "driver": {
                "name": "ironrule",
                "version": tool_version,
                "rules": sarif_rules,
            }
        },
        "results": results,
        "invocations": [{
            "executionSuccessful": True,
            **({"exitCode": exit_code} if exit_code is not None else {}),
        }],
    }
    return run


def sarif_document(
    report: VerificationReport,
    rules: Iterable[Rule],
    *,
    tool_version: str,
    exit_code: int | None = None,
) -> dict[str, Any]:
    """Build a full SARIF log for a verification report."""
    return {
        "$schema": SARIF_SCHEMA,
        "version": SARIF_VERSION,
        "runs": [
            sarif_run(report, rules, tool_version=tool_version,
                      exit_code=exit_code)
        ],
    }
