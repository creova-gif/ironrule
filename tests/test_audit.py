"""Baseline tests for the append-only audit trail."""
import unittest

from src.audit import AuditLog
from src.exports import bundle_from_json, bundle_to_json, export_records
from src.schemas import AuditEvent


class TestAuditLog(unittest.TestCase):
    def test_empty_log_verifies(self):
        self.assertTrue(AuditLog().verify())

    def test_append_chains_events(self):
        log = AuditLog()
        first = log.append("a", {"x": 1}, occurred_at="t1")
        second = log.append("b", {"y": 2}, occurred_at="t2")
        self.assertEqual(first.sequence, 0)
        self.assertEqual(first.prev_event_id, "")
        self.assertEqual(second.sequence, 1)
        self.assertEqual(second.prev_event_id, first.event_id)
        self.assertTrue(log.verify())

    def test_tampered_event_fails_verification(self):
        log = AuditLog()
        log.append("a", {"x": 1}, occurred_at="t1")
        log.append("b", {"y": 2}, occurred_at="t2")
        forged = AuditEvent(
            event_id=log.events[1].event_id, sequence=1, kind="b",
            payload_digest="forged-digest", occurred_at="t2",
            prev_event_id=log.events[0].event_id,
        )
        self.assertFalse(AuditLog([log.events[0], forged]).verify())

    def test_forged_middle_event_breaks_successor_link(self):
        log = AuditLog()
        log.append("a", {"x": 1})
        log.append("b", {"y": 2})
        log.append("c", {"z": 3})
        forged = AuditEvent.create(1, "b", "forged-digest", "t2",
                                   prev_event_id=log.events[0].event_id)
        self.assertFalse(
            AuditLog([log.events[0], forged, log.events[2]]).verify())

    def test_dropped_event_breaks_chain(self):
        log = AuditLog()
        log.append("a", {"x": 1})
        log.append("b", {"y": 2})
        log.append("c", {"z": 3})
        self.assertFalse(AuditLog([log.events[0], log.events[2]]).verify())

    def test_reordered_events_fail(self):
        log = AuditLog()
        log.append("a", {"x": 1})
        log.append("b", {"y": 2})
        self.assertFalse(AuditLog([log.events[1], log.events[0]]).verify())

    def test_events_exportable(self):
        log = AuditLog()
        log.append("spec.compiled", {"spec_id": "spec-x"}, occurred_at="t1")
        bundle = export_records(log.events, exported_at="t0")
        restored = bundle_from_json(bundle_to_json(bundle))
        self.assertTrue(AuditLog(restored.iter_records()).verify())


if __name__ == "__main__":
    unittest.main()
