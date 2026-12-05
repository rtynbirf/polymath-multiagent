from __future__ import annotations

import hashlib
import json
import tempfile
import unittest

from use import ContentAddressedStore, ProcessingResult, SemanticCoreCoordinator, USE
from use.ruvson import RuvsonCorpusAdapter


class DerivedTextProcessor:
    processor_id = "fixture.suffix"
    version = "1"

    def process(self, payload, **kwargs):
        return ProcessingResult(
            payload=payload + b" [derived]",
            media_type="text/plain",
            language="en",
            quality={"fixture": True},
        )


class FixtureEvaluator:
    evaluator_id = "fixture.byte-comparator"
    version = "1"

    def evaluate(self, source, output, context):
        return {
            "source_sha256": hashlib.sha256(source).hexdigest(),
            "output_sha256": hashlib.sha256(output).hexdigest(),
            "byte_identical": source == output,
            "context_run_id": context["run_id"],
            "reference_text": context.get("reference_text"),
        }


class FakeDisciplineGateway:
    def __init__(self):
        self.calls = []

    def capture_text(self, **kwargs):
        self.calls.append(("capture_text", kwargs))
        return {
            "run_id": kwargs["run_id"],
            "use_evidence_id": kwargs["evidence_id"],
            "source_byte_sha256": kwargs["source_byte_sha256"],
            "discipline_source_id": "D-SRC-1",
            "discipline_source_blob_sha256": hashlib.sha256(
                kwargs["source_bytes"].decode(kwargs["encoding"]).encode("utf-8")
            ).hexdigest(),
            "decoding": kwargs["encoding"],
        }

    def create_position(self, **kwargs):
        return {
            "claim_id": "D-CLM-" + kwargs["context"]["semantic_core"]["unit_id"],
            "statement": kwargs["statement"],
            "status": kwargs["status"],
        }

    def link_evidence(self, **kwargs):
        return {"evidence_id": "D-EVD-" + kwargs["dependency_group"]}


def corpus_fixture():
    value = {
        "meta": {"version": "fixture-1", "corpus": {"tracks": 1}},
        "axes": [{"code": "time", "name": "Time", "essence": "Temporal axis"}],
        "classes": [{
            "code": "I", "name": "Time", "groups": [{
                "name": "Irreversibility", "units": [{
                    "id": "I-01",
                    "essence": "Time cannot be borrowed",
                    "meaning": "Time cannot be borrowed or returned.",
                    "songs": [1],
                    "axes": ["time"],
                }]
            }]
        }],
    }
    raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
    return RuvsonCorpusAdapter(raw, catalogue_ref="urn:test:ruvson")


class SemanticCoreCoordinatorTests(unittest.TestCase):
    def test_one_run_connects_use_d_ruvson_processor_evaluator_human_receiver_witness(self):
        with tempfile.TemporaryDirectory() as home:
            runtime = USE()
            cas = ContentAddressedStore(home)
            discipline = FakeDisciplineGateway()
            delivered = []
            witnessed = []
            coordinator = SemanticCoreCoordinator(
                runtime,
                cas,
                discipline_gateway=discipline,
                corpus=corpus_fixture(),
                evaluators=[FixtureEvaluator()],
                decision=lambda packet: {
                    "selected_output_evidence_id": packet["transformations"][0]["output_evidence_id"],
                    "decision": "accept",
                },
                receiver=lambda payload, context: (
                    delivered.append((payload, context)) or {"accepted": True, "bytes": len(payload)}
                ),
                witness=lambda manifest: (
                    witnessed.append(manifest) or {"witnessed_run_id": manifest["run_id"]}
                ),
            )
            source = "Смысл сохраняет различия.".encode("utf-8")
            result = coordinator.run_text(
                run_id="semantic-demo-001",
                source_bytes=source,
                encoding="utf-8",
                source_ref="ruvson://song/1",
                song_number=1,
                corpus_text_path="data/lyrics/fixture.lrc",
                processors=[DerivedTextProcessor()],
                target_language="en",
                processor_context={"reference_text": "independent reference", "language_pair": "ru-en"},
            )
            self.assertEqual(result.status, "DELIVERED")
            self.assertEqual(result.source_sha256, hashlib.sha256(source).hexdigest())
            self.assertEqual(result.corpus_reference["coverage_level"], "song")
            self.assertEqual(result.corpus_reference["line_level_status"], "UNKNOWN")
            self.assertEqual(len(result.corpus_reference["meaning_units"]), 1)
            self.assertEqual(result.evaluations[0]["result"]["byte_identical"], False)
            self.assertEqual(result.evaluations[0]["result"]["reference_text"], "independent reference")
            self.assertEqual(delivered[0][0], source + b" [derived]")
            self.assertEqual(witnessed[0]["run_id"], "semantic-demo-001")
            self.assertEqual(len(discipline.calls), 1)
            self.assertEqual(len(result.discipline_positions), 1)
            self.assertEqual(result.discipline_positions[0]["status"], "UNKNOWN")
            self.assertEqual(result.discipline_positions[0]["line_level_alignment"], "UNKNOWN")
            kinds = [event["kind"] for event in runtime.ledger.events]
            self.assertIn("semantic.discipline.linked", kinds)
            self.assertIn("semantic.corpus.reference", kinds)
            self.assertIn("semantic.evaluation.recorded", kinds)
            self.assertIn("semantic.human.decision", kinds)
            self.assertIn("semantic.delivery.recorded", kinds)
            self.assertIn("semantic.witness.recorded", kinds)
            self.assertEqual(kinds[-1], "semantic.run.completed")

    def test_no_human_decision_means_no_delivery(self):
        with tempfile.TemporaryDirectory() as home:
            runtime = USE()
            cas = ContentAddressedStore(home)
            delivered = []
            coordinator = SemanticCoreCoordinator(
                runtime, cas, receiver=lambda payload, context: delivered.append(payload) or {"ok": True}
            )
            result = coordinator.run_text(
                run_id="pending-001",
                source_bytes=b"source",
                encoding="utf-8",
                source_ref="urn:test:source",
            )
            self.assertEqual(result.status, "AWAITING_HUMAN_DECISION")
            self.assertIsNone(result.delivery)
            self.assertFalse(delivered)

    def test_receiver_rejects_output_not_created_in_this_run(self):
        with tempfile.TemporaryDirectory() as home:
            coordinator = SemanticCoreCoordinator(
                USE(),
                ContentAddressedStore(home),
                decision=lambda packet: {"selected_output_evidence_id": "not-produced"},
                receiver=lambda payload, context: {"ok": True},
            )
            with self.assertRaises(ValueError):
                coordinator.run_text(
                    run_id="bad-choice-001",
                    source_bytes=b"source",
                    encoding="utf-8",
                    source_ref="urn:test:source",
                )

    def test_invalid_source_encoding_fails_and_is_recorded(self):
        with tempfile.TemporaryDirectory() as home:
            runtime = USE()
            coordinator = SemanticCoreCoordinator(runtime, ContentAddressedStore(home))
            with self.assertRaises(ValueError):
                coordinator.run_text(
                    run_id="invalid-encoding-001",
                    source_bytes=b"\xff",
                    encoding="utf-8",
                    source_ref="urn:test:source",
                )
            self.assertEqual(runtime.ledger.events[-1]["kind"], "semantic.run.failed")


if __name__ == "__main__":
    unittest.main()
