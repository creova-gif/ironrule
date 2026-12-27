# Changelog

All notable changes to `ironrule` are documented in this file.

## [Unreleased]
### Added
- Core schemas and portable export bundles (Day 1): rule/spec/invariant/guard/result/event records with content-addressed IDs and checksum-verified JSON exports.
- Verification engine and hash-chained audit trail (Day 2).
- Spec-to-property compiler, static invariant runner, reproducible `evals/` and `benchmarks/` (Day 3).
- Enterprise boundary: license-gated rulepacks, drift monitoring, SOC 2 / ISO 27001 / FDA evidence packs; expanded `docs/THREAT_MODEL.md` controls (Day 4).
- End-to-end `verify_rules` orchestration with blocking gate decisions; moat register promoted M1 -> M2 (Day 5).
- `ironrule` CLI (`ironrule/cli.py` — outside `src/` to preserve the core/ee boundary): `verify`, `packs`, `bundle check` with JSON output, stdin rules, bundle export, and gate exit codes.
- Patch-equivalence verification (`src/patch.py`, `verify --baseline`): verifies rules over pre/post trees and gates on verdict regressions — the open-core "single-file patch checker" half of the legacy-repair wedge.
- EVENTUALLY liveness checks: `PropertySpec.bound` (`within N` extracted by the compiler) and trace replay over `.jsonl`/`.ndjson` event logs; all three quantifiers now have real executors.
- Self-verifying CI: `rules.json` at repo root holds ironrule's own rules (secrets, `eval()`, license-key boundary, docstrings); `.github/workflows/ci.yml` runs `verify src` on every push, regression-guarded by `tests/test_selfcheck.py`.
- Built-in `baseline` rulepack (`src/packs.py` + `src/rulepacks/baseline.json`): free secrets/injection rules, no license needed; `--pack` resolves free packs first then licensed verticals, and bare `ironrule verify PATH` defaults to baseline.
- `verify --exclude GLOB`: skip files by glob (relative to the target tree), repeatable — needed so specification data (rulepacks, rules files) inside a scanned tree doesn't self-flag.
- Signed license keys (`ee/license_check.py`): `irl_<payload>.<hmac-sha256>` keys with licensee, feature scope (`rulepack:*` wildcards, `*` full), and expiry; `mint_license`/`inspect_license` API + `ironrule license mint|inspect` CLI. Replaces the presence-check stub; unsigned keys are now rejected.
- Native scanner (`rust/ironrule-scan` + `src/native.py`, `verify --native`/`IRONRULE_NATIVE=1`): comment-aware Rust runner — masks `#`, `//`, `/* */`, `--` comments per language so predicates skip dead text, while string contents stay scannable (secrets rules need them). Optional accelerator; the Python regex path remains the fallback and reference. AST *diffing* proper stays on the roadmap.
- Structural differ (`rust/ironrule-diff` + `ironrule diff BASE CURRENT`): heuristic construct extraction (def/class/fn/struct/impl) diffs two trees at construct granularity — added/removed/signature/body — and classifies comment-only churn as `comments_only`. Exit 0 identical / 1 different; evidence layer for the patch gate.
- `verify --baseline --diff`: the patch gate attaches ironrule-diff's construct-level evidence to the report (and JSON output) — "what changed" alongside "did invariants hold". Degrades to a warning without the rust binary.
- Composite GitHub Action (`action.yml`): `uses: <owner>/ironrule@<ref>` installs ironrule from the pinned ref, optionally builds the Rust binaries (`native`/`diff` inputs), and runs the gate. Exercised by the repo's own CI via `uses: ./`.
- CI templates (`examples/`): `gitlab-ci.yml` (verify job + merge-request patch gate) and `github-pr-gate.yml` (patch gate with `--baseline` worktree snapshot + `--diff` evidence), completing the GitHub/GitLab CI surface.
- SARIF 2.1.0 export (`src/sarif.py`, `verify --sarif FILE`): non-passed verdicts become SARIF results with repo-relative `artifactLocation` URIs, line numbers, and snippets parsed from runner evidence; severities map to error/warning/note. Works for plain `verify` and `--baseline` patch gates (current run); `sarif` input on the composite action, upload example in `github-pr-gate.yml`.
- JUnit XML export (`src/junit.py`, `verify --junit FILE`): each spec verdict becomes a testcase — violated→failure, failed/inconclusive→error, passed→clean case — with evidence in the failure body, for CI test-report viewers that don't consume SARIF. `junit` input on the composite action. The export surface is now complete: bundle (audit), SARIF (code scanning), JUnit (test reports).
- `ironrule doctor` — environment diagnostics: version, git presence (needed for `--baseline <ref>`), native scanner/differ resolution with build hints, and `IRONRULE_LICENSE_KEY` validity (inspected via signed-key decode — never echoed). Exit 2 on missing git or an invalid key.
- `ironrule init` scaffolding: writes a starter `rules.json` (secrets/injection/docstring specs) and `--workflow` drops a GitHub Actions gate; `--force` overwrites, `--dir` targets a path. `verify` now auto-excludes a `--rules` file that sits inside the scanned tree — specification is not target code — so init-then-verify gates cleanly out of the box.
- Git-ref baselines (`src/refs.py`): `verify --baseline` and `diff` accept any revspec — `HEAD`, `origin/main`, tags, `HEAD~3` — materialized via `git archive` into a tempdir (no worktree, no `.git` mutation). The archive is sliced to the scanned subpath's repo prefix, so `verify src/ --baseline HEAD` compares the same subtree at the ref. CI templates simplified to `baseline: origin/<target>` — the worktree snapshot dance is gone.
- Build-ready repository scaffolding: `pyproject.toml`, `CONTRIBUTING.md`, `CHANGELOG.md`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `docs/adr/`, and unit-tested `src/core.py`.
- Full governance & moat pack (`README.md`, `PROJECT_SPEC.md`, `TASKS.md`, `docs/MOAT.md`, `docs/THREAT_MODEL.md`, `docs/strategy/moat_register.yaml`, and `docs/word/ironrule-build-spec.docx`).
