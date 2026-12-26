"""Command-line interface for ironrule.

The app shell sits outside ``src/`` so the core-runtime boundary
(``src/`` never references ``ee/``, ADR-001) stays airtight while the
CLI can reach both layers.

Subcommands:
  verify   Run rules over a source tree; exit 1 when a BLOCK gate blocks.
  packs    List enterprise vertical rulepacks.
  bundle   Check an export bundle's checksum.

Exit codes: 0 ok / pass, 1 blocked / failed check, 2 usage or IO error.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ee.license_check import EnterpriseFeatureUnavailable
from ee.rulepacks import AVAILABLE_PACKS, load_rulepack
from src.audit import AuditLog
from src.exports import export_records, load_bundle, save_bundle, verify_bundle
from src.schemas import (
    ArtifactClass,
    Rule,
    RuleSource,
    SchemaError,
    Severity,
)
from src.verify import verify_rules

PROG = "ironrule"
EXIT_BLOCKED = 1
EXIT_ERROR = 2

_VERIFY_EPILOG = """\
Examples:
  ironrule verify . --rules rules.json
  ironrule verify src/ --rules rules.json --json
  cat rules.json | ironrule verify . --rules -
  ironrule verify . --pack fintech --export bundle.json

Rules file: JSON array of {"title","body","source","severity","tags"?}
where source is product|compliance|safety and severity is info|warning|critical.
"""


def _version() -> str:
    try:
        return importlib.metadata.version("ironrule")
    except importlib.metadata.PackageNotFoundError:
        return "0.1.0"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PROG)
    parser.add_argument("--version", action="store_true",
                        help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    verify = sub.add_parser(
        "verify",
        help="verify rules against a source tree",
        epilog=_VERIFY_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    verify.add_argument("path", type=Path, help="source tree to verify")
    rules = verify.add_mutually_exclusive_group(required=True)
    rules.add_argument("--rules", metavar="FILE",
                       help="JSON rules file, or '-' for stdin")
    rules.add_argument("--pack", metavar="NAME",
                       help=f"enterprise rulepack ({', '.join(AVAILABLE_PACKS)})")
    verify.add_argument("--artifact-class",
                        choices=[a.value for a in ArtifactClass],
                        default=ArtifactClass.SYNTHETIC.value,
                        help="provenance tag for results (default: synthetic)")
    verify.add_argument("--export", metavar="FILE", type=Path,
                        help="write a checksum-verified export bundle of all records")
    verify.add_argument("--json", action="store_true",
                        help="emit a machine-readable JSON summary")

    packs = sub.add_parser(
        "packs", help="list enterprise vertical rulepacks",
        epilog="Examples:\n  ironrule packs list\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    packs.add_argument("action", choices=["list"])

    bundle = sub.add_parser(
        "bundle", help="inspect export bundles",
        epilog="Examples:\n  ironrule bundle check bundle.json\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    bundle.add_argument("action", choices=["check"])
    bundle.add_argument("file", type=Path, help="bundle JSON file to check")
    return parser


def _error(message: str) -> int:
    print(f"{PROG}: error: {message}", file=sys.stderr)
    return EXIT_ERROR


def _load_rules(spec: str) -> list[Rule]:
    if spec == "-":
        text = sys.stdin.read()
    else:
        text = Path(spec).read_text(encoding="utf-8")
    data = json.loads(text)
    if not isinstance(data, list):
        raise SchemaError("rules file must be a JSON array of rule objects")
    rules = []
    for i, entry in enumerate(data):
        try:
            rules.append(Rule.create(
                title=entry["title"],
                body=entry["body"],
                source=RuleSource(entry["source"]),
                severity=Severity(entry["severity"]),
                tags=tuple(entry.get("tags", ())),
            ))
        except (KeyError, TypeError, ValueError) as exc:
            raise SchemaError(f"rules[{i}]: {exc}") from exc
    return rules


def _cmd_verify(args: argparse.Namespace) -> int:
    if not args.path.is_dir():
        return _error(f"{args.path} is not a directory.\n"
                      f"  example: {PROG} verify . --rules rules.json")
    try:
        if args.rules:
            rules = _load_rules(args.rules)
        else:
            rules = list(load_rulepack(args.pack).rules)
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        return _error(str(exc))
    except EnterpriseFeatureUnavailable as exc:
        return _error(f"{exc}\n  set IRONRULE_LICENSE_KEY, or use --rules "
                      "with the open-source rule format")
    report = verify_rules(rules, args.path,
                          artifact_class=ArtifactClass(args.artifact_class))
    audit_ok = AuditLog(report.events).verify()
    if args.export:
        bundle = export_records(report.records())
        save_bundle(bundle, args.export)
    summary = report.summary()
    if args.json:
        print(json.dumps({**summary, "audit_verified": audit_ok},
                         indent=2, sort_keys=True))
    else:
        print(f"verify: target={summary['target']} "
              f"artifact_class={summary['artifact_class']}")
        print(f"specs: {summary['specs']}  "
              f"verdicts: {json.dumps(summary['verdicts'], sort_keys=True)}")
        if report.blocked:
            print("gate: BLOCKED")
            for d in summary["decisions"]:
                if d["blocked"]:
                    print(f"  {d['spec_id']} action={d['action']} "
                          f"verdict={d['verdict']}")
        else:
            print("gate: allowed")
        print(f"audit: {len(report.events)} events, "
              f"chain {'verified' if audit_ok else 'BROKEN'}")
        if args.export:
            print(f"export: {args.export}")
    return EXIT_BLOCKED if report.blocked else 0


def _cmd_packs(_args: argparse.Namespace) -> int:
    for name in AVAILABLE_PACKS:
        print(name)
    return 0


def _cmd_bundle(args: argparse.Namespace) -> int:
    try:
        bundle = load_bundle(args.file)
    except (OSError, SchemaError) as exc:
        return _error(str(exc))
    ok = verify_bundle(bundle)
    status = "ok" if ok else "CHECKSUM MISMATCH"
    print(f"bundle: {status} records={len(bundle.records)} "
          f"schema_version={bundle.schema_version} "
          f"checksum={bundle.checksum[:16]}")
    return 0 if ok else EXIT_BLOCKED


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.version:
        print(f"{PROG} {_version()}")
        return 0
    match args.command:
        case "verify":
            return _cmd_verify(args)
        case "packs":
            return _cmd_packs(args)
        case "bundle":
            return _cmd_bundle(args)
        case None:
            _parser().print_help()
            return EXIT_ERROR
        case other:
            raise AssertionError(f"unhandled command {other!r}")


if __name__ == "__main__":
    sys.exit(main())
