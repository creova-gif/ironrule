"""Regression guard for the repo's own rules.json (self-verifying CI)."""

import json
import unittest
from pathlib import Path

from src.schemas import Rule, RuleSource, Severity
from src.verify import verify_rules

ROOT = Path(__file__).resolve().parent.parent


class TestSelfCheck(unittest.TestCase):
    def test_rules_json_parses_and_holds_over_src(self) -> None:
        raw = json.loads((ROOT / "rules.json").read_text())
        rules = [
            Rule.create(
                title=r["title"],
                body=r["body"],
                source=RuleSource(r["source"]),
                severity=Severity(r["severity"]),
                tags=list(r.get("tags", [])),
            )
            for r in raw
        ]
        # rulepack data files are specifications — they legitimately
        # contain pattern literals, so the self-check excludes them.
        report = verify_rules(rules, ROOT / "src", exclude=("rulepacks/*",))
        self.assertFalse(report.blocked, "repo rules.json must hold over src/")
        self.assertEqual(len(report.results), len(rules))

    def test_rules_file_is_outside_scanned_tree(self) -> None:
        # rules.json contains its own pattern literals; keeping it at repo
        # root (outside src/) is what prevents self-flagging.
        self.assertFalse((ROOT / "rules.json").is_relative_to(ROOT / "src"))


if __name__ == "__main__":
    unittest.main()
