<p align="center">
  <img src="docs/assets/readme-hero.png" alt="ironrule — written rules, enforced" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-E8510F" alt="Apache-2.0"></a>
  <img src="https://img.shields.io/badge/python-%E2%89%A53.11-1A1917" alt="Python ≥3.11">
  <img src="https://img.shields.io/badge/runtime%20deps-0-1A1917" alt="zero runtime dependencies">
  <img src="https://img.shields.io/badge/tests-185%20passing-1D7A4D" alt="185 tests passing">
</p>

**ironrule** compiles written product, compliance, and safety rules into
executable property specs, invariant checks, and gate decisions — so
engineers define what must hold while AI writes and patches code, with a
verifiable record before and after release. Fully local, stdlib-only, no
network calls: your code never leaves the machine.

```console
$ ironrule verify . --baseline main --diff
patch: baseline=main current=. artifact_class=synthetic
specs: 3  deltas: 2  regressions: 2
  spec-6fb0 passed -> violated REGRESSION
  spec-af3c passed -> violated REGRESSION
diff: 1 modified (constructs body~1) · audit: 24 events, chain verified
gate: BLOCKED
```

## Get started

```bash
pip install "git+https://github.com/creova-gif/ironrule"
ironrule init --workflow      # scaffold rules.json + a CI gate
ironrule verify .             # first gate in about a minute
```

The rule you write is the gate that runs — plain-language rules in
`rules.json`; the `` `backticked` `` text is the pattern, the sentence is
the intent:

```json
{ "title": "No hardcoded secrets",
  "body": "The codebase must never contain `password =`",
  "source": "safety", "severity": "critical" }
```

## Every moment a rule can be crossed

```bash
ironrule verify . --staged                        # pre-commit: staged files only
ironrule verify . --changed origin/main           # PR delta: what you touched
ironrule verify . --baseline origin/main --diff   # patch gate + structural evidence
ironrule verify . --rules rules.json --native     # rust scanner (optional)
ironrule inspect --rules rules.json               # audit what each rule compiled to
```

A `--rules` file inside the scanned tree is auto-excluded — specification
is not target code — so `init` then `verify` gates cleanly.

## Verdicts that travel

```bash
ironrule verify . --export bundle.json   # checksum-verified evidence bundle
ironrule verify . --sarif results.sarif  # SARIF 2.1.0 → code scanning
ironrule verify . --junit results.xml    # JUnit XML → test-report viewers
ironrule bundle check bundle.json        # re-verify integrity offline
```

## GitHub Action

```yaml
- uses: creova-gif/ironrule@v1
  with:
    path: src
    rules: rules.json          # or `pack: baseline` (free) / `pack: fintech`
    # baseline: origin/main    # patch gate: directory or git ref
    # sarif: ironrule.sarif    # for codeql-action/upload-sarif
    # diff: 'true'             # structural construct evidence
    # native: 'true'           # build rust binaries (needs cargo)
    # license-key: ${{ secrets.IRONRULE_LICENSE_KEY }}
```

Templates for GitHub PR gates, GitLab CI, and pre-commit live in
`examples/`. Ironrule verifies itself: CI runs `verify src` against this
repo's own `rules.json` on every push, and invokes the composite action
via `uses: ./`.

## Open core, hard boundary

| | Community — Apache-2.0 | Team & Enterprise (`/ee`) |
|---|---|---|
| | Compiler · engine · gates · audit | Vertical rulepacks (fintech, medtech, safety-critical) |
| | Patch gate + git-ref baselines | Signed `irl_*` license keys |
| | Pre-commit · PR · CI surfaces | Drift monitoring & evidence packs |
| | SARIF · JUnit · bundles | Priority spec coverage |
| Get | `pip install "git+https://github.com/creova-gif/ironrule"` | `IRONRULE_LICENSE_KEY=irl_…` |

`src/` never imports `ee/` — the boundary is a rule enforced in our own
CI ([ADR-001](docs/adr/001-core-architecture.md)).

## Docs

- [Documentation index](docs/README.md) · [CLI reference](docs/api/CLI.md)
- [Dev setup](docs/development/SETUP.md) · [Release runbook](docs/deployment/RELEASE.md)
- [Threat model](docs/THREAT_MODEL.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Honest limits

- Structural diff is heuristic construct extraction, not a full
  per-language AST (tree-sitter is the roadmap).
- License keys are HMAC obfuscation-grade, not piracy-proof — see the
  [threat model](docs/THREAT_MODEL.md).
- A spec with no usable executor reports INCONCLUSIVE and blocks a BLOCK
  gate. We'd rather stop the merge than pretend a rule was checked.

---
Apache-2.0 · zero dependencies · `pip install "git+https://github.com/creova-gif/ironrule"`
