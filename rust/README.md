# rust/ — native binaries

Two optional Rust accelerators sharing `src/lib.rs` helpers. Neither is
required — the Python runner is the fallback and reference.

## ironrule-scan (scanner)

Optional Rust accelerator for the invariant runner. Walks a tree like the
Python `src.runner` path but masks comments per language before matching,
so predicates skip dead text (`//`, `/* */`, `#`, `--`). String contents
are deliberately kept scannable — secret-detection rules target them.

## Build

```bash
cargo build --release --manifest-path rust/Cargo.toml
```

## Usage

```bash
./target/release/ironrule-scan <root> <pattern> [--exclude glob]... [--raw]
```

Prints one JSON object per file with hits:
`{"path":"rel/posix","hits":[[lineno,"line"],...]}`. `--raw` disables
masking (regex-over-text parity with the Python path).

The Python bridge (`src/native.py`) resolves the binary via
`IRONRULE_SCANNER`, then PATH, then `rust/target/release/`. Enable per-run
with `ironrule verify --native` or `IRONRULE_NATIVE=1`; absent the binary,
the Python runner is used unchanged.

## ironrule-diff (structural differ)

```bash
./target/release/ironrule-diff <baseline_root> <current_root>
ironrule diff original/ patched/   # via the CLI
```

Diffs two trees at construct granularity: per-file status
(added/removed/modified/comments_only) plus per-construct changes
(`def`/`class`/`fn`/`struct`/`impl` — added, removed, signature-changed,
body-changed). Comment-only churn classifies as `comments_only` since
masking makes it semantically inert. Extraction is heuristic (signature
patterns + brace/indent extent), not a full AST — documented as such.
Exit 0 identical / 1 different. Resolved via `IRONRULE_DIFF`, PATH, or
`rust/target/release/`.
