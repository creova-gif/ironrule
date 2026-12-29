# CLI Reference — ironrule

Generated against `main` (`ironrule --help` + per-subcommand help).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Passed / command succeeded |
| 1 | Gate BLOCKED (verify, `bundle check` failure, `inspect` un-authored specs) |
| 2 | Usage or environment error (bad args, missing git, invalid key) |

## `ironrule verify <path>`

Verify rules against a source tree.

| Flag | Behavior |
|---|---|
| `--rules FILE` | JSON rules file, or `-` for stdin |
| `--pack NAME` | `baseline` (free) or licensed `fintech`/`medtech`/`safety_critical` |
| `--artifact-class {synthetic,laboratory,pilot,production}` | Provenance tag (default `synthetic`) |
| `--exclude GLOB` | Skip matching files; repeatable |
| `--staged` | Scan only staged files (pre-commit gate) |
| `--changed REF` | Scan files changed vs git REF, untracked included (PR-delta gate) |
| `--native` | Use `ironrule-scan` when built; falls back to Python |
| `--baseline DIR\|REF` | Pre-patch tree (dir or git ref); compares verdicts, blocks regressions |
| `--diff` | With `--baseline`: attach native structural diff |
| `--export FILE` | Checksum-verified evidence bundle |
| `--sarif FILE` | SARIF 2.1.0 for code-scanning integrations |
| `--junit FILE` | JUnit XML for test-report viewers |
| `--json` | Machine-readable summary |

Rules file: JSON array of `{"title","body","source","severity","tags"?}`,
`source` ∈ `product|compliance|safety`, `severity` ∈ `info|warning|critical`.
The `` `backticked` `` text in `body` becomes the scan pattern; quantifier
phrasing ("never", "always", "eventually") compiles to NEVER/ALWAYS/
EVENTUALLY invariants. A `--rules` file inside the scanned tree is
auto-excluded.

Mutual exclusions: `--rules` vs `--pack`; `--staged` vs `--changed`;
`--staged`/`--changed` cannot combine with `--baseline`.

## `ironrule inspect [--rules FILE | --pack NAME] [--json]`

Show the compiled `PropertySpec` behind each written rule — quantifier,
scope, predicate, bound — plus every inference the heuristic compiler
made (`assumption:` lines) so the compilation can be audited before a
gate trusts it. Rules with no extractable predicate print
`needs authoring` (inconclusive specs block gates by design), and
`inspect` exits 1 when any rule lacks a usable predicate.

```text
$ ironrule inspect --rules rules.json
No eval() in core [rule-c1faa7ec...] severity=critical source=safety
  spec spec-e6cdf2f5...: never 'No eval() in core' @ repo
  predicate: \beval\(
  assumption: quantifier=never via 'never'
  assumption: scope defaulted to repo
  assumption: predicate extracted from backticked pattern
inspect: 4 rule(s), 0 need(s) manual predicate authoring
```

Defaults to the built-in `baseline` pack with no flag.

## `ironrule init [--dir DIR] [--workflow] [--force]`

Scaffold `rules.json`; `--workflow` also writes
`.github/workflows/ironrule.yml`. Refuses to overwrite without `--force`.

## `ironrule doctor`

Reports version, git, native binary resolution (with build hints), and
license validity. Never echoes the key. Exits 2 if git is missing or the
key is invalid.

## `ironrule diff <baseline> <current> [--json]`

Construct-level structural diff between two trees (dirs or git refs).
Requires the native `ironrule-diff` binary.

## `ironrule packs list`

List rulepacks: free baseline + licensed verticals with their license
requirement.

## `ironrule bundle check <file>`

Verify an export bundle's checksums. Exit 1 on integrity failure.

## `ironrule license {mint,inspect}`

`mint --licensee NAME --features 'rulepack:*,...' --expires YYYY-MM-DD`
writes a signed `irl_*` key. `inspect <key>` decodes scope and expiry
without revealing signing material. Licensing is HMAC obfuscation-grade —
see `docs/THREAT_MODEL.md`.
