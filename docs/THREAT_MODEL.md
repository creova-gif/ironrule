# Threat Model — Ironrule — Spec-First Code Verification & Routine AI Safety (`ironrule`)

## Controls

| Control | Mechanism | Implementation | Verified by |
| :--- | :--- | :--- | :--- |
| Zero unauthorized customer data reuse for model training | No telemetry or outbound calls in core; records stay local and tagged by `ArtifactClass` provenance | `src/schemas.py` | `tests/test_schemas.py`, `tests/test_evals.py` |
| Open, portable exports for all customer records | Canonical-JSON export bundles with sha256 checksum over sorted records; round-trip import; tamper detection | `src/exports.py` | `tests/test_exports.py` |
| Strict tenant/device isolation | Local-first, single-process execution; all records schema-validated on load | `src/schemas.py` | `tests/test_schemas.py` (see Residual Risks) |
| Zero hardcoded secrets | Automated scan of shipped code/data for key/token patterns; signed license keys only via env/KMS | `ee/license_check.py` | `tests/test_boundary.py` |
| Deterministic verification gates on high-stakes actions | Content-addressed record IDs, canonical JSON, deterministic verdict folding, seeded eval/benchmark artifacts | `src/schemas.py`, `src/engine.py`, `evals/`, `benchmarks/` | `tests/test_engine.py`, `tests/test_evals.py` |
| Tamper-evident audit trail | Append-only hash-chained `AuditLog`; every engine action emits a chained `AuditEvent` | `src/audit.py` | `tests/test_audit.py` |
| Commercial boundary | `src/` never imports `ee/`; every `ee/` entry point calls `require_enterprise` | `ee/license_check.py`, `ee/*` | `tests/test_boundary.py`, `tests/test_ee.py` (runs in CI) |

## Audit-chain anchoring

`AuditLog.verify()` anchors each event through its successor's `prev_event_id`
link plus content-addressed IDs. A *self-consistent* forgery of the **tail**
event is therefore undetectable internally; the external anchor is the export
bundle checksum (`src/exports.py`) — witness the tail hash or bundle checksum
at release time to pin the whole chain.

## Residual risks

- **License keys are symmetric (HMAC-SHA256).** Keys are signed, feature-scoped,
  and expiring (`irl_<payload>.<sig>`), but the issuer secret ships in source —
  obfuscation-grade: a determined party can mint keys. Asymmetric signing
  (Ed25519 with a shipped public key) is roadmap, gated on admitting a crypto
  dependency to the OSS core.
- **Tenant isolation is single-tenant local today.** Multi-tenant deployments
  need a real isolation story before hosting shared infrastructure.
- **Heuristic compiler is advisory.** `src/compiler.py` inferences are recorded
  in `spec.rationale` / `Compilation.assumptions` and must be human-reviewed
  before a spec gates a release.
- **`EVENTUALLY` specs check recorded traces, not live runtime.** UNIT_TEST
  invariants replay `.jsonl`/`.ndjson` event logs with optional `within N`
  bounds; continuous live monitoring lands with the drift-monitoring tier.
