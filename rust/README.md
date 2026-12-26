# ironrule-scan — native scanner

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
