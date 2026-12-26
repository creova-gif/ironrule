"""Audit evidence pack generation (Enterprise tier).

Bundles rules, specs, check results, and audit events into a portable,
checksum-verified pack mapped to a named compliance framework — the export
format for SOC 2 / ISO 27001 / FDA audit automation.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ee.license_check import require_enterprise
from src.exports import ExportBundle, bundle_to_json, export_records
from src.schemas import ArtifactClass, Record

SUPPORTED_FRAMEWORKS = ("SOC2", "ISO27001", "FDA-21CFR820")

PACK_TYPE = "ironrule.evidence_pack"


@dataclass(frozen=True)
class EvidencePack:
    framework: str
    generated_at: str
    artifact_class: ArtifactClass
    controls: tuple[str, ...]
    bundle: ExportBundle

    def to_json(self) -> str:
        return json.dumps(
            {
                "type": PACK_TYPE,
                "framework": self.framework,
                "generated_at": self.generated_at,
                "artifact_class": self.artifact_class.value,
                "controls": list(self.controls),
                "bundle": json.loads(bundle_to_json(self.bundle)),
            },
            indent=2,
            sort_keys=True,
        ) + "\n"


def build_evidence_pack(
    framework: str,
    controls: Iterable[str],
    records: Iterable[Record],
    *,
    artifact_class: ArtifactClass = ArtifactClass.SYNTHETIC,
    generated_at: str | None = None,
) -> EvidencePack:
    """Assemble a framework-tagged evidence pack from verification records."""
    require_enterprise("evidence-packs")
    if framework not in SUPPORTED_FRAMEWORKS:
        raise ValueError(
            f"unsupported framework {framework!r}; "
            f"expected one of {', '.join(SUPPORTED_FRAMEWORKS)}")
    at = generated_at or datetime.now(UTC).isoformat()
    return EvidencePack(
        framework=framework,
        generated_at=at,
        artifact_class=artifact_class,
        controls=tuple(controls),
        bundle=export_records(records, exported_at=at),
    )


def pack_manifest(pack: EvidencePack) -> dict[str, Any]:
    """Summary manifest for an evidence pack."""
    types: dict[str, int] = {}
    for raw in pack.bundle.records:
        t = str(raw.get("type", "unknown"))
        types[t] = types.get(t, 0) + 1
    return {
        "framework": pack.framework,
        "generated_at": pack.generated_at,
        "controls": list(pack.controls),
        "record_count": len(pack.bundle.records),
        "record_types": types,
        "checksum": pack.bundle.checksum,
    }
