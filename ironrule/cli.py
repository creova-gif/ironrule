"""Command-line interface for ironrule.

The app shell sits outside ``src/`` so the core-runtime boundary
(``src/`` never references ``ee/``, ADR-001) stays airtight while the
CLI can reach both layers.

Subcommands:
  verify    Run rules over a source tree; exit 1 when a BLOCK gate blocks.
  inspect   Show the compiled spec behind each written rule.
  diff      Structural construct diff between two trees (native binary).
  packs     List enterprise vertical rulepacks.
  bundle    Check an export bundle's checksum.
  license   Mint and inspect signed license keys.
  init      Scaffold rules.json and a CI gate workflow.

Exit codes: 0 ok / pass, 1 blocked / failed check, 2 usage or IO error.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path

from ee.license_check import (
    EnterpriseFeatureUnavailable,
    inspect_license,
    mint_license,
)
from ee.rulepacks import AVAILABLE_PACKS as EE_PACKS
from ee.rulepacks import load_rulepack
from src.audit import AuditLog
from src.compiler import compile_rule_text
from src.exports import export_records, load_bundle, save_bundle, verify_bundle
from src.native import diff_binary, native_binary, native_diff, native_requested
from src.packs import AVAILABLE_PACKS as FREE_PACKS
from src.packs import UnknownRulepack, load_pack
from src.patch import verify_patch
from src.refs import (
    RefResolutionError,
    changed_files,
    materialize_tree,
)
from src.junit import junit_document
from src.sarif import sarif_document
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
  ironrule verify .                                  # built-in baseline pack
  ironrule verify . --rules rules.json
  ironrule verify src/ --rules rules.json --json
  cat rules.json | ironrule verify . --rules -
  ironrule verify . --pack baseline                  # free pack
  ironrule verify . --pack fintech --export bundle.json   # licensed pack
  ironrule verify patched/ --baseline original/ --rules rules.json
  ironrule verify . --baseline HEAD --diff            # vs committed state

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
    rules = verify.add_mutually_exclusive_group()
    rules.add_argument("--rules", metavar="FILE",
                       help="JSON rules file, or '-' for stdin")
    rules.add_argument("--pack", metavar="NAME",
                       help=f"rulepack: free ({', '.join(FREE_PACKS)}) or "
                            f"licensed ({', '.join(EE_PACKS)}); "
                            "default: baseline")
    verify.add_argument("--artifact-class",
                        choices=[a.value for a in ArtifactClass],
                        default=ArtifactClass.SYNTHETIC.value,
                        help="provenance tag for results (default: synthetic)")
    verify.add_argument("--exclude", metavar="GLOB", action="append",
                        default=[], help="skip files matching GLOB "
                        "(relative to the target tree); repeatable")
    scope = verify.add_mutually_exclusive_group()
    scope.add_argument("--staged", action="store_true",
                       help="scan only staged files (pre-commit gate)")
    scope.add_argument("--changed", metavar="REF",
                       help="scan only files changed vs git REF "
                       "(untracked included) — the PR-delta gate")
    verify.add_argument("--native", action="store_true",
                        help="use the native scanner (ironrule-scan) when "
                        "available; falls back to the python runner")
    verify.add_argument("--baseline", metavar="DIR|REF",
                        help="pre-patch tree: a directory or git ref "
                        "(HEAD, main, tag); compares verdicts and "
                        "blocks regressions")
    verify.add_argument("--diff", action="store_true",
                        help="with --baseline: attach the native structural "
                        "diff (construct-level changes) to the report")
    verify.add_argument("--export", metavar="FILE", type=Path,
                        help="write a checksum-verified export bundle of all records")
    verify.add_argument("--sarif", metavar="FILE", type=Path,
                        help="write SARIF 2.1.0 results for CI code-scanning "
                        "integrations (non-passed verdicts become results)")
    verify.add_argument("--junit", metavar="FILE", type=Path,
                        help="write JUnit XML for CI test-report viewers "
                        "(each spec verdict becomes a testcase)")
    verify.add_argument("--json", action="store_true",
                        help="emit a machine-readable JSON summary")

    inspect = sub.add_parser(
        "inspect",
        help="show the compiled spec behind each written rule",
        epilog="Examples:\n"
               "  ironrule inspect --rules rules.json\n"
               "  ironrule inspect --pack fintech --json\n\n"
               "The compiler is heuristic: every inference is reported as an\n"
               "assumption. Rules whose spec still needs a predicate print\n"
               "'needs authoring' — inconclusive specs block gates, so\n"
               "inspect exits 1 when any rule lacks a usable predicate.\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ispec = inspect.add_mutually_exclusive_group()
    ispec.add_argument("--rules", metavar="FILE",
                       help="JSON rules file, or '-' for stdin")
    ispec.add_argument("--pack", metavar="NAME",
                       help="rulepack to inspect (free or licensed); "
                            "default: baseline")
    inspect.add_argument("--json", action="store_true",
                         help="emit the compiled specs as JSON")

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

    license_ = sub.add_parser(
        "license", help="mint and inspect license keys",
        epilog="Examples:\n"
               "  ironrule license mint --licensee 'Acme' "
               "--features 'rulepack:*' --expires 2030-01-01\n"
               "  ironrule license inspect irl_eyJ...\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    license_.add_argument("action", choices=["mint", "inspect"])
    license_.add_argument("key", nargs="?",
                          help="key to inspect (inspect action)")
    license_.add_argument("--licensee", help="license holder name (mint)")
    license_.add_argument("--features",
                          help="comma-separated features, e.g. "
                          "rulepack:*,drift-monitoring,evidence-packs (mint)")
    license_.add_argument("--expires",
                          help="expiry date YYYY-MM-DD (mint)")

    diff = sub.add_parser(
        "diff", help="structural diff between two trees (native binary)",
        epilog="Examples:\n"
               "  ironrule diff original/ patched/ --json\n"
               "  ironrule diff v0.1.0 HEAD\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    diff.add_argument("baseline", help="baseline tree: directory or git ref")
    diff.add_argument("current", help="patched tree: directory or git ref")
    diff.add_argument("--json", action="store_true",
                      help="emit the raw JSON diff document")

    init = sub.add_parser(
        "init", help="scaffold rules.json and a CI gate workflow",
        epilog="Examples:\n"
               "  ironrule init\n"
               "  ironrule init --workflow\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    init.add_argument("--dir", metavar="DIR", type=Path, default=Path("."),
                      help="target directory (default: current)")
    init.add_argument("--workflow", action="store_true",
                      help="also write .github/workflows/ironrule.yml")
    init.add_argument("--force", action="store_true",
                      help="overwrite existing files")

    sub.add_parser(
        "doctor", help="check the ironrule environment "
        "(python, git, native binaries, license)")
    return parser


_STARTER_RULES = [
    {
        "title": "No private keys",
        "body": "Private keys must never be committed. Pattern: `PRIVATE KEY`",
        "source": "safety",
        "severity": "critical",
        "tags": ["secrets"],
    },
    {
        "title": "No eval()",
        "body": "eval() must never be invoked. Pattern: `\\beval\\(`",
        "source": "safety",
        "severity": "critical",
        "tags": ["injection"],
    },
    {
        "title": "No GitHub tokens",
        "body": "Personal access tokens must never be committed. "
                "Pattern: `ghp_[A-Za-z0-9]{36}`",
        "source": "safety",
        "severity": "critical",
        "tags": ["secrets"],
    },
    {
        "title": "Module docstrings required",
        "body": "Every file should carry a docstring. Pattern: `\"\"\"`",
        "source": "product",
        "severity": "warning",
        "tags": ["style"],
    },
]

_STARTER_WORKFLOW = """\
name: ironrule
on: [push, pull_request]
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0            # needed for --baseline origin/<base>
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install ironrule
        run: pip install "git+https://github.com/<owner>/ironrule.git@<ref>"
      - name: ironrule gate
        run: ironrule verify . --rules rules.json --artifact-class production
      # Patch gate on PRs — blocks verdict regressions vs the base branch:
      # - name: ironrule patch gate
      #   if: github.event_name == 'pull_request'
      #   run: ironrule verify . --rules rules.json --baseline "origin/${{ github.base_ref }}" --artifact-class production
"""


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


def _load_pack(name: str) -> list[Rule]:
    """Resolve a pack across the free tier first, then licensed ee packs."""
    try:
        return list(load_pack(name).rules)
    except UnknownRulepack:
        pass
    if name not in EE_PACKS:
        raise UnknownRulepack(
            f"unknown pack {name!r}; free: {', '.join(FREE_PACKS)}; "
            f"licensed: {', '.join(EE_PACKS)}")
    return list(load_rulepack(name).rules)


def _resolve_rules(args: argparse.Namespace, command: str) -> list[Rule] | int:
    """Load rules from --rules/--pack (default: baseline); returns rules or an error exit code."""
    try:
        if args.rules:
            return _load_rules(args.rules)
        if args.pack:
            return _load_pack(args.pack)
        rules = _load_pack("baseline")
        print(f"{command}: no --rules/--pack given, "
              "using built-in 'baseline' pack", file=sys.stderr)
        return rules
    except (OSError, json.JSONDecodeError, SchemaError, UnknownRulepack) as exc:
        return _error(str(exc))
    except EnterpriseFeatureUnavailable as exc:
        return _error(f"{exc}\n  set IRONRULE_LICENSE_KEY, or use --rules "
                      "with the open-source rule format")


def _cmd_verify(args: argparse.Namespace) -> int:
    if not args.path.is_dir():
        return _error(f"{args.path} is not a directory.\n"
                      f"  example: {PROG} verify . --rules rules.json")
    resolved = _resolve_rules(args, "verify")
    if isinstance(resolved, int):
        return resolved
    rules = resolved
    artifact_class = ArtifactClass(args.artifact_class)
    native = args.native or native_requested()
    if native and native_binary() is None:
        print(f"{PROG}: warning: native scanner not found "
              "(build rust/ or set IRONRULE_SCANNER); "
              "using the python runner", file=sys.stderr)
        native = False
    if (args.staged or args.changed) and args.baseline:
        return _error("--staged/--changed scope the working tree; "
                      "they can't combine with --baseline "
                      "(the patch gate compares full trees)")
    only = None
    if args.staged or args.changed:
        try:
            only = changed_files(
                args.path, ref=args.changed, staged=args.staged,
                subpath=args.path)
        except RefResolutionError as exc:
            return _error(str(exc))
        mode = "--staged" if args.staged else f"--changed {args.changed}"
        print(f"{PROG}: {mode} — scanning {len(only)} changed file(s) "
              f"under {args.path}", file=sys.stderr)
        if not only:
            print(f"{PROG}: nothing changed; gate passes vacuously",
                  file=sys.stderr)
    exclude = list(args.exclude)
    if args.rules and args.rules != "-":
        try:
            rel = (Path(args.rules).resolve()
                   .relative_to(args.path.resolve()))
        except ValueError:
            rel = None
        if rel is not None:
            exclude.append(rel.as_posix())
            print(f"{PROG}: rules file {rel} is inside the target tree; "
                  "excluding it from the scan", file=sys.stderr)
    if args.baseline:
        return _cmd_verify_patch(args, rules, artifact_class, native, exclude)
    report = verify_rules(rules, args.path, artifact_class=artifact_class,
                          exclude=exclude, only=only, native=native)
    audit_ok = AuditLog(report.events).verify()
    if args.export:
        bundle = export_records(report.records())
        save_bundle(bundle, args.export)
    if args.sarif:
        exit_code = EXIT_BLOCKED if report.blocked else 0
        args.sarif.write_text(
            json.dumps(
                sarif_document(report, rules, tool_version=_version(),
                               exit_code=exit_code),
                indent=2),
            encoding="utf-8")
    if args.junit:
        args.junit.write_text(junit_document(report, rules),
                              encoding="utf-8")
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
        if args.sarif:
            print(f"sarif: {args.sarif}")
        if args.junit:
            print(f"junit: {args.junit}")
    return EXIT_BLOCKED if report.blocked else 0


def _cmd_verify_patch(args: argparse.Namespace, rules: list[Rule],
                      artifact_class: ArtifactClass, native: bool,
                      exclude: list[str]) -> int:
    structural = args.diff
    if structural and diff_binary() is None:
        print(f"{PROG}: warning: ironrule-diff not found "
              "(build rust/ or set IRONRULE_DIFF); "
              "skipping structural evidence", file=sys.stderr)
        structural = False
    try:
        with materialize_tree(args.baseline, cwd=args.path,
                              subpath=args.path) as (baseline_root, desc):
            if desc != args.baseline:
                print(f"{PROG}: baseline resolved: {desc}",
                      file=sys.stderr)
            report = verify_patch(
                rules, baseline_root, args.path,
                artifact_class=artifact_class, exclude=exclude,
                native=native, structural=structural)
    except RefResolutionError as exc:
        return _error(f"{exc}\n  example: {PROG} verify patched/ "
                      "--baseline original/ --rules rules.json\n"
                      f"           {PROG} verify . --baseline HEAD")
    audit_ok = (AuditLog(report.baseline.events).verify()
                and AuditLog(report.current.events).verify())
    if args.export:
        save_bundle(export_records(report.records()), args.export)
    if args.sarif:
        exit_code = EXIT_BLOCKED if report.blocked else 0
        args.sarif.write_text(
            json.dumps(
                sarif_document(report.current, rules,
                               tool_version=_version(), exit_code=exit_code),
                indent=2),
            encoding="utf-8")
    if args.junit:
        args.junit.write_text(junit_document(report.current, rules),
                              encoding="utf-8")
    summary = report.summary()
    if args.json:
        print(json.dumps({**summary, "audit_verified": audit_ok},
                         indent=2, sort_keys=True))
    else:
        print(f"patch: baseline={args.baseline} "
              f"current={summary['current']} "
              f"artifact_class={summary['artifact_class']}")
        print(f"specs: {summary['specs']}  deltas: {len(summary['deltas'])}  "
              f"regressions: {summary['regressions']}")
        for d in summary["deltas"]:
            tag = "REGRESSION" if d["regression"] else "delta"
            print(f"  {d['spec_id']} {d['baseline']} -> {d['current']} {tag}")
        if summary.get("structural"):
            s = summary["structural"]
            c = s["constructs"]
            print(f"diff: {s['modified']} modified, {s['added']} added, "
                  f"{s['removed']} removed, {s['comments_only']} comments-only "
                  f"(constructs +{c['added']} -{c['removed']} "
                  f"sig~{c['signature_changed']} body~{c['body_changed']})")
        print(f"gate: {'BLOCKED' if report.blocked else 'allowed'}")
        n_events = len(report.baseline.events) + len(report.current.events)
        print(f"audit: {n_events} events, "
              f"chain {'verified' if audit_ok else 'BROKEN'}")
        if args.export:
            print(f"export: {args.export}")
        if args.sarif:
            print(f"sarif: {args.sarif}")
        if args.junit:
            print(f"junit: {args.junit}")
    return EXIT_BLOCKED if report.blocked else 0


def _write_scaffold(path: Path, content: str, force: bool) -> str:
    if path.exists() and not force:
        raise FileExistsError(str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return str(path)


def _cmd_init(args: argparse.Namespace) -> int:
    if not args.dir.is_dir():
        return _error(f"{args.dir} is not a directory.")
    written = []
    try:
        written.append(_write_scaffold(
            args.dir / "rules.json",
            json.dumps(_STARTER_RULES, indent=2) + "\n",
            args.force))
        if args.workflow:
            written.append(_write_scaffold(
                args.dir / ".github" / "workflows" / "ironrule.yml",
                _STARTER_WORKFLOW, args.force))
    except FileExistsError as exc:
        return _error(f"{exc} already exists; pass --force to overwrite")
    except OSError as exc:
        return _error(str(exc))
    for path in written:
        print(f"wrote {path}")
    print(f"next: {PROG} verify . --rules rules.json")
    return 0


def _cmd_doctor(_args: argparse.Namespace) -> int:
    ok = True
    print(f"ironrule {_version()} (python {platform.python_version()})")
    if shutil.which("git"):
        print("  git: found")
    else:
        print("  git: MISSING (needed for --baseline <ref>)")
        ok = False
    for name, find, env_var in (
            ("scanner", native_binary, "IRONRULE_SCANNER"),
            ("differ", diff_binary, "IRONRULE_DIFF")):
        path = find()
        if path:
            print(f"  native {name}: {path}")
        else:
            print(f"  native {name}: not found "
                  f"(cargo build --release --manifest-path rust/Cargo.toml, "
                  f"or set {env_var}) — optional, python fallback used")
    key = os.environ.get("IRONRULE_LICENSE_KEY", "").strip()
    if not key:
        print("  license: IRONRULE_LICENSE_KEY unset "
              "(free baseline pack only)")
    else:
        info = inspect_license(key)
        status = ("valid" if info.valid
                  else f"INVALID ({info.reason})")
        print(f"  license: {status}"
              + (f" — {info.licensee}, {', '.join(info.features)}"
                 if info.licensee else ""))
        ok = ok and info.valid
    return 0 if ok else EXIT_ERROR


def _cmd_inspect(args: argparse.Namespace) -> int:
    resolved = _resolve_rules(args, "inspect")
    if isinstance(resolved, int):
        return resolved
    rules = resolved
    compiled = [(rule, compile_rule_text(rule)) for rule in rules]
    if args.json:
        print(json.dumps({"rules": [{
            "rule_id": rule.rule_id,
            "title": rule.title,
            "source": rule.source.value,
            "severity": rule.severity.value,
            "spec": comp.spec.to_dict(),
            "assumptions": list(comp.assumptions),
            "needs_authoring": not comp.spec.predicate,
        } for rule, comp in compiled]}, indent=2, sort_keys=True))
    else:
        for rule, comp in compiled:
            spec = comp.spec
            print(f"{rule.title} [{rule.rule_id}] "
                  f"severity={rule.severity.value} source={rule.source.value}")
            print(f"  spec {spec.spec_id}: {spec.quantifier.value} "
                  f"{spec.subject!r} @ {spec.scope.value}")
            if spec.predicate:
                print(f"  predicate: {spec.predicate}")
            else:
                print("  predicate: (none — spec needs authoring)")
            if spec.bound is not None:
                print(f"  bound: {spec.bound} events")
            for note in comp.assumptions:
                print(f"  assumption: {note}")
        needs = sum(1 for _, c in compiled if not c.spec.predicate)
        print(f"inspect: {len(compiled)} rule(s), "
              f"{needs} need(s) manual predicate authoring")
    if any(not c.spec.predicate for _, c in compiled):
        return EXIT_BLOCKED
    return 0


def _cmd_packs(_args: argparse.Namespace) -> int:
    for name in FREE_PACKS:
        print(f"{name} (free)")
    for name in EE_PACKS:
        print(f"{name} (licensed)")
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


def _cmd_license(args: argparse.Namespace) -> int:
    if args.action == "mint":
        if not args.licensee or not args.features or not args.expires:
            return _error("mint requires --licensee, --features, --expires\n"
                          f"  example: {PROG} license mint --licensee 'Acme' "
                          "--features 'rulepack:*' --expires 2030-01-01")
        features = [f.strip() for f in args.features.split(",") if f.strip()]
        try:
            key = mint_license(args.licensee, features, args.expires)
        except ValueError as exc:
            return _error(str(exc))
        print(key)
        return 0
    if not args.key:
        return _error("inspect requires a key argument\n"
                      f"  example: {PROG} license inspect irl_eyJ...")
    info = inspect_license(args.key.strip())
    if not info.licensee:
        print(f"license: INVALID ({info.reason})")
        return EXIT_BLOCKED
    status = "valid" if info.valid else f"INVALID ({info.reason})"
    print(f"license: {status}")
    print(f"  licensee: {info.licensee}")
    print(f"  features: {', '.join(info.features)}")
    print(f"  expires: {info.expires}")
    return 0 if info.valid else EXIT_BLOCKED


def _cmd_diff(args: argparse.Namespace) -> int:
    if diff_binary() is None:
        return _error("ironrule-diff not found; build it with "
                      "cargo build --release --manifest-path rust/Cargo.toml")
    try:
        with materialize_tree(args.baseline, cwd=Path.cwd()) as (base, b_desc), \
             materialize_tree(args.current, cwd=Path.cwd()) as (curr, c_desc):
            for spec, desc in ((args.baseline, b_desc),
                               (args.current, c_desc)):
                if desc != spec:
                    print(f"{PROG}: resolved {spec} -> {desc}",
                          file=sys.stderr)
            report = native_diff(base, curr)
    except RefResolutionError as exc:
        return _error(str(exc))
    if report is None:
        return _error("ironrule-diff produced no usable output")
    s = report["summary"]
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"diff: {s['added']} added, {s['removed']} removed, "
              f"{s['modified']} modified, {s['comments_only']} comments-only, "
              f"{s['identical']} identical")
        c = s["constructs"]
        print(f"constructs: +{c['added']} -{c['removed']} "
              f"sig~{c['signature_changed']} body~{c['body_changed']}")
        for f in report["files"]:
            print(f"  {f['status']:>13} {f['path']}")
            for ch in f.get("changes", []):
                print(f"      {ch['change']:>9} {ch['kind']} {ch['name']}")
    changed = (s["added"] + s["removed"] + s["modified"]
               + s["comments_only"])
    return EXIT_BLOCKED if changed else 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.version:
        print(f"{PROG} {_version()}")
        return 0
    match args.command:
        case "verify":
            return _cmd_verify(args)
        case "inspect":
            return _cmd_inspect(args)
        case "packs":
            return _cmd_packs(args)
        case "bundle":
            return _cmd_bundle(args)
        case "license":
            return _cmd_license(args)
        case "diff":
            return _cmd_diff(args)
        case "init":
            return _cmd_init(args)
        case "doctor":
            return _cmd_doctor(args)
        case None:
            _parser().print_help()
            return EXIT_ERROR
        case other:
            raise AssertionError(f"unhandled command {other!r}")


if __name__ == "__main__":
    sys.exit(main())
