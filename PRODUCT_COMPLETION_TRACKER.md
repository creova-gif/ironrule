# PRODUCT_COMPLETION_TRACKER — ironrule

Statuses: not started · investigating · in progress · implemented ·
testing · PR open · merged · verified · blocked(external)

## Core product

| Feature | Status | Evidence |
|---|---|---|
| Rule→spec compiler | verified | tests/test_compiler.py |
| Verification engine + gates | verified | tests/test_verify.py |
| Runner (NEVER/ALWAYS/EVENTUALLY) | verified | tests/test_runner.py |
| Audit chain | verified | tests/test_audit.py |
| Export bundles | verified | tests/test_patch.py |
| SARIF / JUnit exports | verified | tests/test_sarif.py, test_junit.py |
| Patch gate (--baseline, --diff) | verified | tests/test_patch.py, test_refs.py |
| Git-ref baselines | verified | tests/test_refs.py |
| Change-scoped verify (--staged/--changed) | verified | tests/test_changed.py |
| Native scanner / differ | verified | tests/test_native.py (CI builds rust) |
| Rulepacks + licensing | verified | tests/test_license*, ee/ |
| CLI (all subcommands) | verified | tests/test_cli*, test_init.py |
| CI surface (action + templates + pre-commit) | verified | action.yml dogfooded in CI |

## Marketing & docs

| Item | Status | Notes |
|---|---|---|
| Paper brand kit | implemented | 15 boards, tokens, components |
| Marketing site | implemented | `site/` — hero + gate report + sections, Paper 04a implemented; deploy pending remote |
| Early-traction plan | implemented | docs/strategy + moat register |
| Repo docs (README/CONTRIBUTING/CHANGELOG/THREAT_MODEL/ADRs) | verified | present, current |

## Blocked on externals

| Item | Status | Next action |
|---|---|---|
| Git remote + PR governance | blocked(external) | `git remote add origin <url>` — no remote exists, so PR workflow is local-only |
| PyPI publish | blocked(external) | needs account/credentials; `pip wheel .` verified |
| `v1` floating action tag | blocked(external) | create at first stable release push |
| Ed25519 license keys | not started | roadmap — needs crypto dep decision |
| Tree-sitter AST | not started | depth item; heuristic differ is honest baseline |
