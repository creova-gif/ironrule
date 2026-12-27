# Ironrule — Spec-First Code Verification & Routine AI Safety

**Slug:** `ironrule`  
**Cluster:** Agentic Coordination, Marketplaces & Cyber Defense  
**a16z Big Ideas 2027:** #23 (AI safety becomes routine), #25 (AI repairs old code), #27 (Programmers define the rules)  
**YC / Program Fit:** Own Your Intelligence, The $15-an-Hour Expert  
**License Model:** `open-core`

## Primary Wedge
Turns written product, compliance, and safety rules into executable property specs, invariant tests, and runtime guards—so engineers define what must hold while AI writes, patches legacy code, and proves conformance before and after release.

## Frontier Research Core (2025–2026)
Directly operationalizes the shift toward spec-first engineering (#27), routine pre/post-release agent safety monitoring (#23), and requirement-checked automated legacy code patching (#25).

## Secondary Markets Unlocked
- Regulated fintech, medtech, and aerospace software engineering teams
- Enterprise AI coding-agent QA and governance
- Continuous SOC 2, ISO 27001, and FDA software audit automation

## Usage

```bash
python3 -m ironrule.cli init --workflow                  # scaffold rules.json + CI gate
python3 -m ironrule.cli verify .                        # built-in baseline pack (free)
python3 -m ironrule.cli verify . --rules rules.json      # exit 1 if a BLOCK gate blocks
python3 -m ironrule.cli verify . --pack fintech          # enterprise (IRONRULE_LICENSE_KEY)
python3 -m ironrule.cli verify . --rules rules.json --export bundle.json
python3 -m ironrule.cli verify . --rules rules.json --sarif results.sarif   # code-scanning annotations
python3 -m ironrule.cli verify . --rules rules.json --junit results.xml     # CI test reports
python3 -m ironrule.cli doctor                                            # environment check
python3 -m ironrule.cli bundle check bundle.json         # verify checksum anchor
python3 -m ironrule.cli verify patched/ --baseline original/ --rules rules.json   # patch gate
python3 -m ironrule.cli verify . --baseline HEAD --diff        # patch gate vs committed state
python3 -m ironrule.cli verify . --staged                      # pre-commit gate (staged files only)
python3 -m ironrule.cli verify . --changed origin/main         # PR-delta gate (untracked included)
python3 -m ironrule.cli verify . --rules rules.json --native   # rust scanner (cargo build --release --manifest-path rust/Cargo.toml)
python3 -m ironrule.cli diff original/ patched/                # structural construct-level diff
python3 -m ironrule.cli diff v0.1.0 HEAD                       # refs work too
python3 -m evals.run_evals && python3 -m benchmarks.run_benchmarks
```

`pip install -e .` exposes the `ironrule` command.

### GitHub Action

The composite action at the repo root gates PRs with one step:

```yaml
- uses: <owner>/ironrule@v1
  with:
    path: src
    rules: rules.json          # or `pack: baseline` (free) / `pack: fintech`
    exclude: 'rulepacks/*'
    # baseline: origin/main            # patch gate: directory or git ref
    # sarif: ironrule.sarif            # SARIF for codeql-action/upload-sarif
    # diff: 'true'                       # structural construct evidence
    # native: 'true'                     # build rust scanner + differ (needs cargo)
    # license-key: ${{ secrets.IRONRULE_LICENSE_KEY }}
```

The action installs ironrule from the pinned ref, optionally builds the Rust binaries, and fails the job on a blocked gate. Ironrule's own CI calls it via `uses: ./`, so the wrapper itself is exercised on every push.

Copy-paste templates for both CI systems — including merge-request patch gates — live in `examples/` (`gitlab-ci.yml`, `github-pr-gate.yml`). `--baseline` accepts a directory or a git ref (`HEAD`, `origin/main`, a tag): refs are materialized with `git archive`, so the committed tree at the ref is compared — no worktree or second checkout needed.

Ironrule verifies itself: the committed `rules.json` holds the project's own rules (no secrets, no `eval()`, no `IRONRULE_LICENSE_KEY` in core, docstrings required), and CI runs `verify src` on every push. A `--rules` file inside the scanned tree is auto-excluded — specification, not target code — so `init` then `verify` gates cleanly. The same reason CI passes `--exclude 'rulepacks/*'` (pack data is specification, not target code).

## Key Docs
- `PROJECT_SPEC.md`, `TASKS.md`, `AGENTS.md`, `CLAUDE.md`, `SECURITY.md`
- `docs/MOAT.md`, `docs/THREAT_MODEL.md`, `docs/strategy/moat_register.yaml`
- `docs/word/ironrule-build-spec.docx`
