"""Peer tests for the real Discipline of Thinking engine."""
from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

from integrations.discipline_myshleniya import (
    DisciplineGateway,
    DisciplineGatewayError,
    DisciplineIdempotencyConflict,
)

PEER = os.environ.get("USE_DISCIPLINE_PATH")
if PEER:
    sys.path.insert(0, str(Path(PEER).resolve()))


@unittest.skipUnless(PEER, "Discipline of Thinking peer checkout not configured")
class DisciplineGatewayPeerTests(unittest.TestCase):
    def setUp(self):
        from thinking_engine.model import ThinkingModel
        from thinking_engine.store import EventStore

        self.temp = tempfile.TemporaryDirectory()
        self.store = EventStore(Path(self.temp.name) / "thinking.db")
        self.model = ThinkingModel(self.store)
        self.gateway = DisciplineGateway(self.model)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def capture(self, payload=b"hello world", **kwargs):
        return self.gateway.capture_use_source(
            payload,
            run_id="run-001",
            use_evidence_id="ev-source-001",
            source_label="USE integration test",
            **kwargs,
        )

    def test_real_peer_captures_source_and_preserves_cross_system_hashes(self):
        result = self.capture()
        self.assertEqual(result["status"], "CAPTURED")
        self.assertEqual(result["source_byte_sha256"], hashlib.sha256(b"hello world").hexdigest())
        self.assertEqual(result["decoded_text_sha256"], hashlib.sha256(b"hello world").hexdigest())
        source = self.model.state()["sources"][0]
        self.assertEqual(source["source_label"], "USE integration test")
        self.assertEqual(source["context"]["integration_ref"]["system"], "USE")
        self.assertEqual(source["context"]["integration_ref"]["run_id"], "run-001")
        self.assertEqual(source["context"]["integration_ref"]["evidence_id"], "ev-source-001")
        self.assertEqual(source["blob_sha256"], result["decoded_text_sha256"])
        self.assertEqual(self.store.get_blob(source["blob_sha256"]), b"hello world")
        self.assertEqual(self.model.state()["claims"], [], "source capture must not invent a human claim")

    def test_exact_retry_returns_same_discipline_source_without_duplicate_event(self):
        first = self.capture()
        count = len(self.store.events())
        second = self.capture()
        self.assertEqual(second["status"], "REPLAYED")
        self.assertEqual(second["discipline_source_id"], first["discipline_source_id"])
        self.assertEqual(len(self.store.events()), count)

    def test_reused_identity_with_changed_source_is_rejected(self):
        self.capture()
        with self.assertRaises(DisciplineIdempotencyConflict):
            self.capture(b"changed source")

    def test_declared_non_utf8_encoding_keeps_original_and_decoded_hashes_distinct(self):
        raw = "Привет".encode("cp1251")
        result = self.capture(raw, encoding="cp1251", decoder_id="python-codecs", decoder_version="stdlib")
        source = self.model.state()["sources"][0]
        ref = source["context"]["integration_ref"]
        self.assertEqual(ref["source_byte_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(ref["decoded_text_sha256"], hashlib.sha256("Привет".encode()).hexdigest())
        self.assertNotEqual(ref["source_byte_sha256"], ref["decoded_text_sha256"])
        self.assertEqual(self.store.get_blob(source["blob_sha256"]), "Привет".encode())
        self.assertEqual(result["status"], "CAPTURED")

    def test_unknown_encoding_fails_without_writing_an_event(self):
        before = len(self.store.events())
        with self.assertRaises(DisciplineGatewayError):
            self.capture(b"hello", encoding="not-a-real-codec")
        self.assertEqual(len(self.store.events()), before)


    def _captured_source_and_claim(self):
        captured = self.capture()
        claim = self.model.create_claim(
            "PID1",
            "The supplied source contains the human-authored statement under review.",
            "observation",
            {"scope": "one supplied text", "conditions": "test fixture"},
        )
        return captured, claim

    def test_use_source_links_to_existing_human_position_without_creating_a_claim(self):
        captured, claim = self._captured_source_and_claim()
        before_claims = len(self.model.state()["claims"])
        result = self.gateway.link_use_evidence_to_claim(
            run_id="run-001",
            use_evidence_id="ev-source-001",
            discipline_source_id=captured["discipline_source_id"],
            discipline_claim_id=claim["payload"]["claim_id"],
            relation="records",
            dependency_group="source:ev-source-001",
            method="USE immutable source capture",
            conditions="source text supplied in the test fixture",
        )
        self.assertEqual(result["status"], "LINKED")
        state = self.model.state()
        self.assertEqual(len(state["claims"]), before_claims)
        linked = next(item for item in state["claims"]
                      if item["claim_id"] == claim["payload"]["claim_id"])
        self.assertEqual(len(linked["evidence"]), 1)
        self.assertEqual(linked["evidence"][0]["source_id"], captured["discipline_source_id"])
        self.assertEqual(linked["evidence"][0]["relation"], "records")

    def test_use_evidence_link_exact_retry_is_idempotent(self):
        captured, claim = self._captured_source_and_claim()
        args = {
            "run_id": "run-001",
            "use_evidence_id": "ev-source-001",
            "discipline_source_id": captured["discipline_source_id"],
            "discipline_claim_id": claim["payload"]["claim_id"],
            "relation": "supports",
            "dependency_group": "source:ev-source-001",
            "method": "USE source link",
            "conditions": "same fixture",
        }
        first = self.gateway.link_use_evidence_to_claim(**args)
        count = len(self.store.events())
        second = self.gateway.link_use_evidence_to_claim(**args)
        self.assertEqual(second["status"], "REPLAYED")
        self.assertEqual(second["discipline_evidence_id"], first["discipline_evidence_id"])
        self.assertEqual(len(self.store.events()), count)

    def test_use_evidence_link_rejects_changed_semantics_for_same_identity(self):
        captured, claim = self._captured_source_and_claim()
        args = {
            "run_id": "run-001",
            "use_evidence_id": "ev-source-001",
            "discipline_source_id": captured["discipline_source_id"],
            "discipline_claim_id": claim["payload"]["claim_id"],
            "relation": "supports",
            "dependency_group": "source:ev-source-001",
            "method": "USE source link",
            "conditions": "same fixture",
        }
        self.gateway.link_use_evidence_to_claim(**args)
        args["relation"] = "opposes"
        with self.assertRaises(DisciplineIdempotencyConflict):
            self.gateway.link_use_evidence_to_claim(**args)

    def test_reconciles_evidence_created_before_link_receipt(self):
        captured, claim = self._captured_source_and_claim()
        evidence = self.model.link_evidence(
            claim["payload"]["claim_id"],
            captured["discipline_source_id"],
            "records",
            "source:ev-source-001",
            "USE source link",
            "same fixture",
        )
        result = self.gateway.link_use_evidence_to_claim(
            run_id="run-001",
            use_evidence_id="ev-source-001",
            discipline_source_id=captured["discipline_source_id"],
            discipline_claim_id=claim["payload"]["claim_id"],
            relation="records",
            dependency_group="source:ev-source-001",
            method="USE source link",
            conditions="same fixture",
        )
        self.assertEqual(result["discipline_evidence_id"], evidence["payload"]["evidence_id"])
        self.assertEqual(result["status"], "LINKED")
        self.assertEqual(len(self.model.state()["claims"][0]["evidence"]), 1)


if __name__ == "__main__":
    unittest.main()
