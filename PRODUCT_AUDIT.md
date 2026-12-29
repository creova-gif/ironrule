# PRODUCT_AUDIT — ironrule

Audit of actual repository state as of `main` (22 commits, v0.1.0 tag).
Everything listed exists in code and is covered by the 185-test suite;
nothing here is aspirational.

## Product

Spec-first code verification CLI. Written rules (product/compliance/safety)
compile to property specs → invariants → real verdicts → gate decisions
with a hash-chained audit trail. Open core: `src/` zero-dependency OSS,
`ee/` license-gated verticals, `ironrule/` app shell (ADR-001 boundary).

## Feature inventory (verified)

| Feature | Module | State | Evidence |
|---|---|---|---|
| Rule → spec compiler | `src/compiler.py` | Complete | quantifier/scope/predicate extraction + assumption notes |
| Verification engine | `src/engine.py`, `src/verify.py` | Complete | `verify_rules` e2e, guards, gate decisions |
| Static runner (NEVER/ALWAYS) | `src/runner.py` | Complete | regex scan, per-file missing-pattern checks |
| EVENTUALLY trace replay | `src/runner.py` | Complete | `.jsonl`/`.ndjson` bounded replay |
| Audit chain | `src/audit.py` | Complete | hash-chained, verified each run |
| Export bundles | `src/exports.py` | Complete | checksum-verified JSON, `bundle check` |
| SARIF export | `src/sarif.py` | Complete | SARIF 2.1.0, repo-relative URIs |
| JUnit export | `src/junit.py` | Complete | testcase-per-spec mapping |
| Patch gate | `src/patch.py`, `verify --baseline` | Complete | verdict deltas + regression blocking |
| Git-ref baselines | `src/refs.py` | Complete | `git archive` materialization, subpath slicing |
| Change-scoped verify | `--staged`, `--changed` | Complete | git delta → `only` file set |
| Native scanner | `rust/ironrule-scan` | Complete | comment-masked scan, `--files-from` |
| Structural differ | `rust/ironrule-diff` | Complete | construct-level, `comments_only` class |
| Rulepacks | `src/packs.py` + `ee/rulepacks.py` | Complete | baseline free; fintech/medtech/safety_critical licensed |
| Signed licensing | `ee/license_check.py` | Complete | HMAC keys, feature scope, expiry (obfuscation-grade — see THREAT_MODEL) |
| CLI | `ironrule/cli.py` | Complete | verify/diff/packs/bundle/license/init/doctor |
| CI surface | `action.yml`, `examples/` | Complete | composite action (dogfooded), GitLab/GitHub templates, pre-commit hook |
| Scaffolding | `init` | Complete | starter rules + workflow, self-exclusion |

## Fake/placeholder sweep

Searched for TODO/FIXME/MOCK/DEMO/PLACEHOLDER/SIMULATED/HARDCODED in
production paths (`src/`, `ee/`, `ironrule/`, `rust/`):

- No mock API responses, demo accounts, or simulated results — every
  verdict derives from a real scan of the target tree.
- Test fixtures (`tests/`, `evals/cases.json`) hold synthetic data by
  design; clearly separated from production paths.
- Known honest limitations (documented, not hidden):
  - `ee/drift.py`, `ee/evidence.py` — post-release monitoring and
    evidence-pack helpers exist but are minimal by design.
  - Structural diff extraction is heuristic (signature + extent), not a
    full tree-sitter AST — flagged in README/CHANGELOG.
  - License verification is HMAC obfuscation-grade, not piracy-proof —
    documented in `docs/THREAT_MODEL.md`.

## Defects found & fixed during audit

None open. Recently closed DX defect: a `--rules` file inside the scanned
tree self-flagged; now auto-excluded (test_init.py).

## External dependencies

- git binary — required for `--baseline <ref>` / `--changed` / `--staged`
- cargo — only to build the optional native binaries (graceful fallback)
- `IRONRULE_LICENSE_KEY` — only for `/ee` packs
- Network: none at runtime (fully local, stdlib-only core)
