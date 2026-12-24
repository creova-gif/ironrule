# Ironrule — Spec-First Code Verification & Routine AI Safety — Product & Architecture Specification

**Slug:** `ironrule`  
**a16z 2027:** #23 (AI safety becomes routine), #25 (AI repairs old code), #27 (Programmers define the rules)  
**YC Fit:** Own Your Intelligence, The $15-an-Hour Expert  
**License:** `open-core`

## 1. Primary Wedge
Turns written product, compliance, and safety rules into executable property specs, invariant tests, and runtime guards—so engineers define what must hold while AI writes, patches legacy code, and proves conformance before and after release.

## 2. Frontier Research (2025–2026)
Directly operationalizes the shift toward spec-first engineering (#27), routine pre/post-release agent safety monitoring (#23), and requirement-checked automated legacy code patching (#25).

## 3. Secondary Markets
- Regulated fintech, medtech, and aerospace software engineering teams
- Enterprise AI coding-agent QA and governance
- Continuous SOC 2, ISO 27001, and FDA software audit automation

## 4. Architecture & Commercial Split
- **Stack:** Rust (AST diffing & invariant runner), Python (spec-to-property compiler, eval harness), GitHub/GitLab CI.
- **Pricing:** Community (Apache-2.0); Team ($600/mo); Enterprise ($3,500/mo)

| Subsystem | Open-Source / Base | Enterprise / Commercial (`/ee`) |
| :--- | :--- | :--- |
| **Spec DSL** | Open property-spec DSL & local invariant test generator | Vertical compliance rulepacks (fintech, medtech, safety-critical) & proof caching |
| **Legacy Repair** | Single-file patch checker | Automated legacy patch-to-spec equivalence proofs & PR-blocking gates |
| **Runtime Safety** | Static CI reports | Post-release agent behavior drift monitoring & SOC 2 / ISO / FDA evidence packs |
