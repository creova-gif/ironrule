"""Portable export bundles for ironrule customer records.

Bundles serialize to canonical JSON with a sha256 checksum over the record
payload, so exports are verifiable, diffable, and re-importable without any
proprietary dependency (docs/THREAT_MODEL.md: open, portable exports).
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.schemas import (
    SCHEMA_VERSION,
    Record,
    SchemaError,
    canonical_json,
    record_from_dict,
)

BUNDLE_TYPE = "ironrule.export_bundle"


@dataclass(frozen=True)
class ExportBundle:
    schema_version: str
    exported_at: str
    records: tuple[dict[str, Any], ...]
    checksum: str

    def iter_records(self) -> Iterable[Record]:
        for raw in self.records:
            yield record_from_dict(raw)


def _records_checksum(records: tuple[dict[str, Any], ...]) -> str:
    return hashlib.sha256(canonical_json(list(records)).encode("utf-8")).hexdigest()


def export_records(
    records: Iterable[Record],
    exported_at: str | None = None,
    schema_version: str = SCHEMA_VERSION,
) -> ExportBundle:
    raws = tuple(sorted((r.to_dict() for r in records), key=canonical_json))
    return ExportBundle(
        schema_version=schema_version,
        exported_at=exported_at or datetime.now(UTC).isoformat(),
        records=raws,
        checksum=_records_checksum(raws),
    )


def bundle_to_json(bundle: ExportBundle) -> str:
    return canonical_json(
        {
            "type": BUNDLE_TYPE,
            "schema_version": bundle.schema_version,
            "exported_at": bundle.exported_at,
            "checksum": bundle.checksum,
            "records": list(bundle.records),
        }
    )


def bundle_from_dict(data: dict[str, Any]) -> ExportBundle:
    if data.get("type") != BUNDLE_TYPE:
        raise SchemaError(f"expected bundle type {BUNDLE_TYPE!r}")
    records_raw = data.get("records")
    if not isinstance(records_raw, list):
        raise SchemaError("records: expected list")
    records: list[dict[str, Any]] = []
    for raw in records_raw:
        if not isinstance(raw, dict):
            raise SchemaError("records: entries must be objects")
        record_from_dict(raw)
        records.append(raw)
    return ExportBundle(
        schema_version=str(data.get("schema_version", "")),
        exported_at=str(data.get("exported_at", "")),
        records=tuple(records),
        checksum=str(data.get("checksum", "")),
    )


def bundle_from_json(text: str) -> ExportBundle:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"invalid bundle JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SchemaError("bundle must be a JSON object")
    return bundle_from_dict(data)


def verify_bundle(bundle: ExportBundle) -> bool:
    return bool(bundle.checksum) and bundle.checksum == _records_checksum(bundle.records)


def save_bundle(bundle: ExportBundle, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(bundle_to_json(bundle), encoding="utf-8")
    return path


def load_bundle(path: Path) -> ExportBundle:
    return bundle_from_json(path.read_text(encoding="utf-8"))
