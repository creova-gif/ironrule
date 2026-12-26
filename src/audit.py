"""Append-only audit trail for ironrule verification actions.

Events form a hash chain: each ``AuditEvent`` records its position and the ID
of its predecessor, and every ID is content-addressed, so ``verify`` detects
dropped, reordered, or tampered entries (docs/THREAT_MODEL.md: deterministic
verification gates on high-stakes actions).
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from src.schemas import AuditEvent, canonical_json


class AuditLog:
    """Ordered, chain-verified collection of :class:`AuditEvent` records."""

    def __init__(self, events: Iterable[AuditEvent] = ()) -> None:
        self._events: list[AuditEvent] = list(events)

    @property
    def events(self) -> tuple[AuditEvent, ...]:
        return tuple(self._events)

    def append(
        self,
        kind: str,
        payload: dict[str, Any],
        occurred_at: str | None = None,
    ) -> AuditEvent:
        digest = hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()
        event = AuditEvent.create(
            sequence=len(self._events),
            kind=kind,
            payload_digest=digest,
            occurred_at=occurred_at or datetime.now(UTC).isoformat(),
            prev_event_id=self._events[-1].event_id if self._events else "",
        )
        self._events.append(event)
        return event

    def verify(self) -> bool:
        prev_id = ""
        for index, event in enumerate(self._events):
            if event.sequence != index or event.prev_event_id != prev_id:
                return False
            recomputed = AuditEvent.create(
                sequence=event.sequence,
                kind=event.kind,
                payload_digest=event.payload_digest,
                occurred_at=event.occurred_at,
                prev_event_id=event.prev_event_id,
            )
            if recomputed.event_id != event.event_id:
                return False
            prev_id = event.event_id
        return True
