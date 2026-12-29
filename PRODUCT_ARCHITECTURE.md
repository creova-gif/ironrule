# PRODUCT_ARCHITECTURE — ironrule

## Boundary (ADR-001)

```
ironrule/cli.py        app shell — arg parsing, exit codes, reaches both layers
        │
        ▼
src/  (open core, stdlib-only)            ee/  (license-gated)
  compiler.py   rule → PropertySpec         license_check.py  HMAC keys
  engine.py     spec → invariants, checks   rulepacks.py      vertical packs
  runner.py     static scan + trace replay  drift.py          monitoring helpers
  verify.py     orchestration → report      evidence.py       evidence bundles
  patch.py      baseline vs current deltas
  refs.py       git ref → tree materialization, change sets
  native.py     subprocess bridge to rust binaries
  audit.py      hash-chained event log
  exports.py    checksum bundles
  sarif.py      SARIF 2.1.0     junit.py  JUnit XML
  packs.py      free baseline pack         src/rulepacks/*.json

rust/  (optional accelerators, single-dep: regex)
  ironrule-scan   comment-masked scanner (--exclude, --files-from, --raw)
  ironrule-diff   construct-level structural differ
```

Invariant: `src/` never imports `ee/` — enforced by review + the
`IRONRULE_LICENSE_KEY` self-check rule in `rules.json` (dogfooded in CI).

## Data flow

```
Rule (human-written) ──compile──▶ PropertySpec ──generate──▶ Invariant/Guard
                                       │
   tree ──scan──▶ evidence ──evaluate──▶ Verdict ──guard──▶ GateDecision
                                       │
                    every step recorded in AuditLog (hash-chained)
```

- `NEVER` — any hit → VIOLATED; none → PASSED
- `ALWAYS` — FILE scope: any scannable file without a hit → FAILED
- `EVENTUALLY` — replayed against `.jsonl` trace events within `bound`
- `INCONCLUSIVE` — no executor or invalid spec; blocks a BLOCK gate by design

Patch gate: verdicts compared across baseline/current trees; regressions
(passed→failed/violated/inconclusive, failed→violated) + any blocking
decision → gate BLOCKED. A pre-existing violation does not block the patch.

## Process boundaries

- Everything local: no network, no daemons, no DB. Records are
  content-addressed JSON; export bundles are checksum-verified files.
- Native binaries are subprocess accelerators over JSONL; the Python path
  is the reference implementation and fallback.

## Key decisions (ADR trail)

| Decision | Choice | Why |
|---|---|---|
| Core deps | stdlib-only | pip-installable anywhere, no supply-chain surface |
| Native acceleration | separate binaries, not PyO3 | zero-dep install preserved; cargo optional |
| Comment masking | comments only, not strings | secrets rules target string contents |
| Baseline refs | `git archive`, not worktree | no `.git` mutation, disposable tempdir |
| Licensing | HMAC signed keys | zero-dep core; Ed25519 documented as roadmap |

## Operations

- CI: self-verifying dogfood (verify `src` with own rules.json) +
  composite-action self-invocation + rust build + 185 tests.
- No state, so backup/DR = repository + export bundle integrity.
