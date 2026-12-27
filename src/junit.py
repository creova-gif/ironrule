"""JUnit XML export for ironrule verification reports.

Maps each CheckResult to a testcase so CI test-report viewers (GitLab
JUnit widget, Jenkins, GitHub test reporters that don't take SARIF)
surface verdicts as per-spec test outcomes. Evidence joins the failure
message; PASSED specs become passing cases so the suite shows full
coverage rather than only failures.
"""
from __future__ import annotations

from collections.abc import Iterable
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.sax.saxutils import escape

from src.schemas import Rule, Verdict
from src.verify import VerificationReport


def junit_document(
    report: VerificationReport,
    rules: Iterable[Rule],
    *,
    suite_name: str = "ironrule",
) -> str:
    """Serialize a verification report as a JUnit XML testsuite."""
    rules_by_id = {r.rule_id: r for r in rules}
    spec_by_id = {s.spec_id: s for s in report.specs}
    failures = sum(
        1 for r in report.results if r.verdict is not Verdict.PASSED)

    suite = Element("testsuite", {
        "name": suite_name,
        "tests": str(len(report.results)),
        "failures": str(failures),
        "errors": "0",
        "skipped": "0",
        "timestamp": report.verified_at,
    })
    for res in report.results:
        spec = spec_by_id.get(res.spec_id)
        rule = rules_by_id.get(spec.rule_id) if spec else None
        case = SubElement(suite, "testcase", {
            "classname": f"{suite_name}.{spec.scope.value if spec else 'repo'}",
            "name": rule.title if rule else res.spec_id,
            "file": report.target,
        })
        if res.verdict is Verdict.PASSED:
            continue
        tag = "failure" if res.verdict is Verdict.VIOLATED else "error"
        child = SubElement(case, tag, {
            "type": res.verdict.value,
            "message": f"{res.verdict.value}: {res.spec_id}",
        })
        if res.evidence:
            child.text = escape("\n".join(res.evidence[:20]))
    suites = Element("testsuites")
    suites.append(suite)
    return ("<?xml version='1.0' encoding='utf-8'?>\n"
            + tostring(suites, encoding="unicode"))
