"""USE-005 / USE-006 / USE-007 — transport, CAS, receivers."""
import json
import tempfile
import unittest
from pathlib import Path

from use import USE, Claim
from use.transport import (
    InMemoryBus,
    make_cloudevent,
    validate_cloudevent,
    publish_use_state,
    HttpWebhookTransport,
)
from use.blobstore import ContentAddressedStore, content_hash
from use.receivers import (
    JsonReceiver,
    MarkdownReceiver,
    CloudEventsReceiver,
    deliver_all,
)


class TestTransport(unittest.TestCase):
    def test_cloudevent_required_fields(self):
        e = make_cloudevent("com.test.x", "urn:test", {"a": 1})
        self.assertEqual(validate_cloudevent(e), [])
        self.assertEqual(e["specversion"], "1.0")
        bad = {"specversion": "1.0", "id": "x"}
        self.assertTrue(len(validate_cloudevent(bad)) > 0)

    def test_inmemory_publish_subscribe_idempotent(self):
        bus = InMemoryBus()
        got = []
        bus.subscribe("com.test.x", lambda e: got.append(e["data"]))
        e = make_cloudevent("com.test.x", "urn:t", {"n": 1}, idempotency_key="k1")
        id1 = bus.publish(e)
        id2 = bus.publish(e)  # same id → idempotent
        self.assertEqual(id1, id2)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["n"], 1)

    def test_dlq_on_handler_failure(self):
        bus = InMemoryBus()

        def boom(e):
            raise RuntimeError("handler failed")

        bus.subscribe("com.test.boom", boom)
        e = make_cloudevent("com.test.boom", "urn:t", {})
        bus.publish(e)
        self.assertEqual(len(bus.dlq), 1)
        self.assertIn("handler failed", bus.dlq[0]["error"])

    def test_publish_use_state(self):
        u = USE()
        evi = u.ingest("payload")
        u.assert_claim(Claim.make("S", "P", "O", evidence_refs=[evi.evidence_id]))
        bus = InMemoryBus()
        received = []
        bus.subscribe("com.use.semantic_state.updated", lambda ev: received.append(ev))
        publish_use_state(bus, u)
        self.assertEqual(len(received), 1)
        self.assertEqual(len(received[0]["data"]["claims"]), 1)

    def test_http_webhook_records_without_network(self):
        t = HttpWebhookTransport("http://127.0.0.1:9/no-listener")
        e = make_cloudevent("com.test.x", "urn:t", {"ok": True})
        eid = t.publish(e)
        self.assertEqual(eid, e["id"])
        self.assertEqual(len(t._sent), 1)


class TestCAS(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = ContentAddressedStore(self.tmp)

    def test_put_get_verify_dedup(self):
        data = b"hello USE blob"
        d1 = self.store.put(data, media_type="text/plain")
        self.assertTrue(d1.startswith("sha256:"))
        self.assertEqual(self.store.get(d1), data)
        self.assertTrue(self.store.verify(d1))
        d2 = self.store.put(data)  # dedup
        self.assertEqual(d1, d2)
        self.assertEqual(self.store.stats()["blobs"], 1)

    def test_integrity_failure_detected(self):
        data = b"intact"
        digest = self.store.put(data)
        # corrupt on disk
        from use.blobstore import _fanout_path
        path = _fanout_path(self.store.root, digest)
        path.write_bytes(b"CORRUPTED")
        with self.assertRaises(ValueError):
            self.store.get(digest)
        self.assertFalse(self.store.verify(digest))

    def test_json_roundtrip(self):
        obj = {"claims": [{"s": 1}], "v": "0.3"}
        d = self.store.put_json(obj)
        self.assertEqual(self.store.get_json(d), obj)

    def test_missing_key(self):
        with self.assertRaises(KeyError):
            self.store.get("sha256:" + "0" * 64)


class TestReceivers(unittest.TestCase):
    def _state(self):
        u = USE()
        e = u.ingest("sky data")
        u.assert_claim(Claim.make("sky", "color", "blue", evidence_refs=[e.evidence_id], modality="asserted"))
        u.assert_claim(Claim.make("sky", "color", "green", evidence_refs=[e.evidence_id]))
        u.add_observation({"agent": "Scout", "skill": "research", "content": "maybe cyan", "epistemic_status": "OBSERVATION_ONLY"})
        return u.semantic_state()

    def test_json_receiver(self):
        out = JsonReceiver().render(self._state())
        self.assertEqual(out["format"], "application/json")
        self.assertEqual(out["claim_count"], 2)
        self.assertEqual(out["conflict_count"], 1)

    def test_markdown_receiver(self):
        out = MarkdownReceiver().render(self._state())
        self.assertEqual(out["format"], "text/markdown")
        self.assertIn("# USE Semantic State", out["body"])
        self.assertIn("Unresolved Conflicts", out["body"])
        self.assertIn("Observations", out["body"])

    def test_cloudevents_receiver(self):
        out = CloudEventsReceiver().render(self._state())
        self.assertEqual(out["format"], "application/cloudevents+json")
        self.assertEqual(out["body"]["specversion"], "1.0")
        self.assertEqual(out["body"]["type"], "com.use.semantic_state.delivery")

    def test_deliver_all_no_mutation(self):
        state = self._state()
        before = json.dumps(state, sort_keys=True)
        results = deliver_all(state)
        after = json.dumps(state, sort_keys=True)
        self.assertEqual(before, after)  # no mutation
        self.assertEqual(len(results), 3)
        formats = {r["format"] for r in results}
        self.assertIn("application/json", formats)
        self.assertIn("text/markdown", formats)
        self.assertIn("application/cloudevents+json", formats)


class TestE2EPipeline(unittest.TestCase):
    """source → USE → CAS → bus → multi-receiver."""

    def test_full_pipeline(self):
        u = USE()
        e = u.ingest({"text": "production pipeline"}, source_ref="urn:src:1")
        u.assert_claim(Claim.make("pipeline", "status", "green", evidence_refs=[e.evidence_id]))

        with tempfile.TemporaryDirectory() as td:
            store = ContentAddressedStore(td)
            digest = store.put_json(u.semantic_state())
            self.assertTrue(store.verify(digest))
            restored = store.get_json(digest)
            self.assertEqual(len(restored["claims"]), 1)

            bus = InMemoryBus()
            seen = []
            bus.subscribe("com.use.semantic_state.updated", lambda ev: seen.append(ev["id"]))
            publish_use_state(bus, u)
            self.assertEqual(len(seen), 1)

            outs = deliver_all(u.semantic_state())
            self.assertEqual(len(outs), 3)
            # state unchanged after all projections
            self.assertEqual(len(u.semantic_state()["claims"]), 1)


if __name__ == "__main__":
    unittest.main()
