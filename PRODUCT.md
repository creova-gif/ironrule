# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Marketing surface: static HTML/CSS/JS in `site/` (delegated — the product
itself is a Python/Rust CLI with no web app; a zero-dependency static site
matches the product's own no-network, no-infra ethos and hosts anywhere).

## Users

Primary: software engineers and platform/DevEx teams at companies shipping
agent-written or regulated code — they write rules and need those rules
enforced in pre-commit, PR, and CI. Secondary (confirmed in PROJECT_SPEC):
regulated fintech/medtech/aerospace teams and AI coding-agent governance.

## Product Purpose

Turns written product, compliance, and safety rules into executable
property specs, invariant checks, and gate decisions — so engineers define
what must hold while AI writes and patches code, with a verifiable record
before and after release. Success = a rule violation or regression blocks
a merge in under a minute, locally, with evidence.

## Positioning

Spec-first enforcement, not lint and not a policy SaaS: the rule text the
engineer wrote compiles to a property spec, executes against the actual
tree or patch, and produces a verdict + hash-chained audit record — fully
local, zero runtime dependencies, no code leaves the machine.

## Operating Context

Runs in terminal (author-time), pre-commit (`--staged`), PR review
(`--changed`, `--baseline`, `--diff`), and CI (composite action, GitHub/
GitLab templates). Exports consumed by code scanning (SARIF), test-report
viewers (JUnit), and audit workflows (checksum bundles). License-gated
`/ee` verticals via `IRONRULE_LICENSE_KEY`.

## Capabilities and Constraints

Confirmed: rule→spec compiler; NEVER/ALWAYS/EVENTUALLY runners; gate
decisions; patch gate vs files or git refs; change-scoped verify; native
Rust accelerators with Python fallback; SARIF 2.1.0 / JUnit / bundle
exports; signed license keys (HMAC); `init`/`doctor` onboarding; 185
tests. Constraints: stdlib-only core, no network at runtime, git required
for ref/delta features. Undecided: Ed25519 keys, tree-sitter depth,
hosted/SaaS surface.

## Brand Commitments

Paper kit `ironrule — Brand Identity & Product Kit` is the binding visual
source of truth: concrete `#E8E7E1`, iron `#1A1917`, gate orange `#E8510F`,
hazard `#F5B800`; Barlow Condensed / Inter / JetBrains Mono; GateMark,
verdict stamps, hazard stripe. Voice: industrial, exact, verdict-driven —
the product says PASSED/BLOCKED and means it.

## Evidence on Hand

Real: 185-test suite; self-verifying dogfood run in CI; actual CLI output
for terminal previews (`ironrule verify` on fixtures); benchmarks
(`benchmarks/`); eval harness (`evals/`). Absent — do not fabricate:
customer logos, testimonials, production metrics, deployed site URL.

## Product Principles

- Verdicts, not vibes: every gate decision carries evidence.
- Zero dependency, zero network: runs anywhere Python runs.
- Honest limits in the open: heuristic diff, HMAC licensing documented.
- Open core boundary enforced: `src/` never imports `ee/`.
- Dogfood or it didn't happen: CI gates this repo with its own rules.
