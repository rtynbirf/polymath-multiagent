"""Peer-backed USE-056 track 64 harness.

This is deliberately a first executable gate, not a claim that the full
HumanChoice/COMET/Singulyar roundtrip exists. It uses the pinned RUVSON
snapshot and real Discipline ThinkingModel/EventStore; only processor,
independent evaluator, human response, receiver and witness remain explicit
test doubles until their peer endpoints are wired.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from integrations.discipline_myshleniya import DisciplineGateway
from integrations.ruvson_corpus import RuvsonCorpusAdapter
from use import (
    USE,
    ContentAddressedStore,
    ProcessingResult,
    SemanticCoreCoordinator,
    ReviewPackageBuilder,
    FileOutboxTransport,
    deliver_review_package,
)

DISCIPLINE = os.environ.get("USE_DISCIPLINE_PATH")
RUVSON = os.environ.get("USE_RUVSON_PATH")
TRACK64_SOURCE = "download/64_Когда_теряем_feat_OutShadow_ЧИСТОВИК.txt"
TRACK64_NUMBER = 64
TRACK64_SHA256 = "f4de2cb47f4f6d1cd7cee011c6a1dd6d111cd87f68d4ea1f35a058801a4ae591"
TRACK64_LRC_SHA256 = "bf7963ba00f2b94a2d34e195d080465e2ab36fc242ce6a8e752f0f36d8bcd67d"


class IdentityProcessor:
    processor_id = "use056.track64.identity"
    version = "1"

    def process(self, payload, **kwargs):
        return ProcessingResult(
            payload=payload,
            media_type="text/plain",
            language="ru",
            quality={"operation": "identity", "not_a_translation": True},
        )


class IndependentHashEvaluator:
    evaluator_id = "use056.sha256-independent"
    version = "1"

    def evaluate(self, source, output, context):
        return {
            "source_sha256": hashlib.sha256(source).hexdigest(),
            "output_sha256": hashlib.sha256(output).hexdigest(),
            "byte_identical": source == output,
            "evaluation_method": "independent SHA-256 recomputation",
            "run_id": context["run_id"],
        }


@unittest.skipUnless(DISCIPLINE and RUVSON, "peer checkouts are configured by use-integration-tests.yml")
class Track64PeerHarnessTests(unittest.TestCase):
    def test_real_ruvson_track64_to_real_discipline_and_use_ledger(self):
        from thinking_engine.model import ThinkingModel
        from thinking_engine.store import EventStore

        corpus_root = Path(RUVSON).resolve()
        discipline_root = Path(DISCIPLINE).resolve()
        adapter = RuvsonCorpusAdapter(corpus_root)

        resolved = adapter.resolve_song(TRACK64_NUMBER)
        self.assertEqual(resolved["status"], "CANONICAL_REGISTRY_TRACK")
        self.assertEqual(resolved["source_text"]["status"], "PRESENT_HASH_VERIFIED")
        self.assertEqual(resolved["source_text"]["sha256"], TRACK64_SHA256)
        self.assertEqual(resolved["lrc"]["status"], "PRESENT_HASH_VERIFIED")
        self.assertEqual(resolved["lrc"]["sha256"], TRACK64_LRC_SHA256)
        self.assertEqual(resolved["sync_status"], "unsynced")

        source_path = (corpus_root / TRACK64_SOURCE).resolve()
        self.assertTrue(source_path.is_relative_to(corpus_root))
        source_bytes = source_path.read_bytes()
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), TRACK64_SHA256)

        with tempfile.TemporaryDirectory() as home:
            store = EventStore(Path(home) / "discipline.db")
            try:
                model = ThinkingModel(store)
                gateway = DisciplineGateway(model)
                runtime = USE()
                cas = ContentAddressedStore(Path(home) / "cas")
                deliveries = []
                witnesses = []

                coordinator = SemanticCoreCoordinator(
                    runtime,
                    cas,
                    discipline_gateway=gateway,
                    corpus=adapter,
                    evaluators=[IndependentHashEvaluator()],
                    decision=lambda packet: {
                        "decision": "accept",
                        "selected_output_evidence_id": packet["transformations"][0]["output_evidence_id"],
                        "actor": "TEST_FIXTURE_NOT_A_HUMAN",
                    },
                    receiver=lambda payload, context: (
                        deliveries.append((payload, context))
                        or {"accepted": True, "payload_sha256": hashlib.sha256(payload).hexdigest()}
                    ),
                    witness=lambda manifest: (
                        witnesses.append(manifest)
                        or {"witnessed_manifest_sha256": hashlib.sha256(
                            __import__("json").dumps(manifest, sort_keys=True).encode("utf-8")
                        ).hexdigest()}
                    ),
                )
                result = coordinator.run_text(
                    run_id="USE-056-track64-peer-harness",
                    source_bytes=source_bytes,
                    encoding="utf-8",
                    source_ref=f"ruvson://track/{TRACK64_NUMBER}/{TRACK64_SOURCE}",
                    song_number=TRACK64_NUMBER,
                    processors=[IdentityProcessor()],
                    target_language="ru",
                    processor_context={"timing_status": "UNSYNCED", "translation_claim": False},
                )

                self.assertEqual(result.status, "DELIVERED")
                self.assertEqual(result.source_sha256, TRACK64_SHA256)
                self.assertEqual(result.corpus_reference["status"], "CANONICAL_REGISTRY_TRACK")
                self.assertEqual(result.corpus_reference["sync_status"], "unsynced")
                self.assertEqual(result.evaluations[0]["result"]["byte_identical"], True)
                self.assertEqual(result.evaluations[0]["result"]["source_sha256"], TRACK64_SHA256)
                self.assertEqual(result.evaluations[0]["result"]["output_sha256"], TRACK64_SHA256)
                self.assertEqual(len(deliveries), 1)
                self.assertEqual(hashlib.sha256(deliveries[0][0]).hexdigest(), TRACK64_SHA256)
                self.assertEqual(len(witnesses), 1)

                discipline_state = model.state()
                self.assertEqual(len(discipline_state["sources"]), 1)
                source_record = discipline_state["sources"][0]
                self.assertEqual(source_record["blob_sha256"], TRACK64_SHA256)
                self.assertEqual(
                    store.get_blob(source_record["blob_sha256"]),
                    source_bytes.decode("utf-8").encode("utf-8"),
                )
                self.assertEqual(result.discipline_link["status"], "CAPTURED")
                self.assertEqual(result.discipline_link["source_byte_sha256"], TRACK64_SHA256)

                # Build a real review projection from a recorded USE pipeline receipt.
                review_receipt = coordinator.pipeline.transform(
                    result.source_evidence_id,
                    IdentityProcessor(),
                    target_language="ru",
                    context={"timing_status": "UNSYNCED", "translation_claim": False},
                )
                builder = ReviewPackageBuilder(runtime)
                builder.candidate_from_receipt(review_receipt)
                package = builder.build(
                    review_id="USE-056-track64-peer-review",
                    run_id="USE-056-track64-peer-harness",
                    review_revision=1,
                    evaluation_records=list(result.evaluations),
                    authorization_scope="test-only; no human decision implied",
                    authorized_reviewer_subjects=["test-reviewer"],
                )
                wire_package = package.to_dict()
                self.assertEqual(
                    wire_package["authorization"]["reviewer_subjects"],
                    ["test-reviewer"],
                )
                self.assertEqual(wire_package["source"]["sha256"], TRACK64_SHA256)
                self.assertEqual(wire_package["candidates"][0]["sha256"], TRACK64_SHA256)
                self.assertEqual(wire_package["run_id"], "USE-056-track64-peer-harness")

                sent_events = []
                outbox_path = Path(home) / "review-outbox.jsonl"
                outbox = FileOutboxTransport(
                    outbox_path,
                    sender=lambda event: sent_events.append(event) or "test-ack",
                )
                event_id = deliver_review_package(outbox, package)
                self.assertEqual(len(outbox.pending), 1)
                outcome = outbox.drain(now=1_000_000_000.0)
                self.assertEqual(outcome[0]["status"], "delivered")
                self.assertEqual(sent_events[0]["id"], event_id)
                self.assertEqual(sent_events[0]["data"], wire_package)

                # Re-open the durable ledger and prove delivery state survives restart.
                reopened = FileOutboxTransport(outbox_path, sender=lambda event: "unexpected")
                self.assertEqual(reopened.pending, [])
                self.assertEqual(reopened.dlq, [])
                self.assertEqual(
                    [entry["kind"] for entry in reopened.ledger.reload()],
                    ["outbox.enqueued", "outbox.attempted", "outbox.delivered"],
                )
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
