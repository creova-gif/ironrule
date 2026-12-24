# ADR-001: Core Architecture & Licensing Boundary for Ironrule

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
`ironrule` starts as a greenfield build mapped to a16z Big Ideas 2027. It requires a clear licensing boundary, deterministic verification gates, and portable customer exports from Day 1.

## Decision
- **License model:** `open-core`
- **Target stack:** Rust (AST diffing & invariant runner), Python (spec-to-property compiler, eval harness), GitHub/GitLab CI
- Enforce strict separation between core runtime (`src/`) and commercial/enterprise features (`ee/` where applicable), verified by CI.

## Consequences
- Teams can run and test core logic locally without external credentials or proprietary dependencies.
- Enterprise deployments layer behind explicit configuration and license gates.
