# Development setup — ironrule

## Requirements

- Python ≥3.11 (stdlib only — no pip deps for the core)
- git (for `--baseline <ref>`, `--changed`, `--staged`)
- Rust toolchain — optional, for the native accelerators
- Dev extras: `pip install -e ".[dev]"` (pytest, ruff, mypy)

## Layout

```
ironrule/cli.py   app shell — argparse, exit codes; reaches src/ + ee/
src/              open core (compiler, engine, runner, verify, patch,
                  refs, audit, exports, sarif, junit, packs, native)
ee/               license-gated: keys, vertical rulepacks, drift/evidence
rust/             ironrule-scan + ironrule-diff binaries
tests/            unittest-style classes, run under pytest
evals/            compiler eval harness + cases.json
benchmarks/       scan benchmarks
site/             marketing site (static, Paper-kit tokens)
```

Boundary rule: `src/` never imports `ee/` (ADR-001). `ironrule/cli.py`
sits above both.

## Common tasks

```bash
python3 -m pytest -q                    # 185 tests
ruff check .                            # lint
PYTHONPATH=. python3 -c "from ironrule.cli import main; main()" -- verify .
cargo build --release --manifest-path rust/Cargo.toml   # native binaries
python3 evals/run_evals.py              # compiler eval harness
python3 benchmarks/run_benchmarks.py    # scan benchmarks
```

Run the CLI during dev via the tests' `run_cli(argv)` pattern or
`pip install -e .` for the `ironrule` entry point.

## Conventions

- Imports at top of module only — no inline imports.
- Rules DSL: the `` `backticked` `` text in a rule's `body` is the
  pattern; quantifier comes from phrasing — NEVER rules need "never"
  in the body (bare `Pattern:` bodies compile wrong; see
  `tests/test_patch.py::no_eval_rule` for the proven fixture).
- A `--rules` file inside the scanned tree is auto-excluded —
  specification is not target code.
- Rust changes: keep the single `regex` dependency; binaries are
  subprocess accelerators over JSONL, never linked into the core.
- New verify paths thread an `only` file-set through
  `verify_rules → run_spec → evaluate_invariant → scannable_files`,
  and `--files-from` on the native side.
