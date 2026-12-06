"""SemanticCoreCoordinator tests, retargeted to the merged peer bridges.

Discipline is exercised through the real ``DisciplineGateway`` (main PR #68)
against a minimal in-memory ThinkingModel double, and RUVSON through the real
read-only ``RuvsonCorpusAdapter`` (main PR #67) against a minimal synthetic
snapshot. Neither test requires a peer checkout.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from integrations.discipline_myshleniya import DisciplineGateway
from integrations.ruvson_corpus import RuvsonCorpusAdapter
from use import USE, ContentAddressedStore, ProcessingResult, SemanticCoreCoordinator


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


class FakeEventStore:
    def __init__(self):
        self._events = []

    def events(self):
        return list(self._events)

    def append(self, kind, payload):
        event = {
            "event_id": f"E-{len(self._events) + 1:04d}",
            "hash": hashlib.sha256(
                json.dumps({"kind": kind, "payload": payload}, sort_keys=True).encode("utf-8")
            ).hexdigest(),
            "kind": kind,
            "payload": payload,
        }
        self._events.append(event)
        return event


class FakeThinkingModel:
    """Minimal ThinkingModel surface consumed by the merged DisciplineGateway."""

    def __init__(self):
        self.store = FakeEventStore()
        self._claims = []
        self._evidence_count = 0

    def capture_source(self, *, name, source_label, content, context):
        captured = len([e for e in self.store.events() if e["kind"] == "SOURCE_CAPTURE"])
        source_id = f"D-SRC-{captured + 1:03d}"
        return self.store.append("SOURCE_CAPTURE", {
            "name": name,
            "source_label": source_label,
            "source_id": source_id,
            "blob_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "context": context,
        })

    def create_claim(self, actor, statement, kind, context):
        claim_id = f"D-CLM-{len(self._claims) + 1:03d}"
        claim = {
            "claim_id": claim_id,
            "actor": actor,
            "statement": statement,
            "kind": kind,
            "context": context,
            "evidence": [],
        }
        self._claims.append(claim)
        self.store.append("CLAIM_CREATED", {"claim_id": claim_id, "statement": statement})
        return {"payload": {"claim_id": claim_id}}

    def link_evidence(self, claim_id, source_id, relation, dependency_group, method, conditions):
        self._evidence_count += 1
        evidence_id = f"D-EVD-{self._evidence_count:03d}"
        claim = next(item for item in self._claims if item["claim_id"] == claim_id)
        claim["evidence"].append({
            "evidence_id": evidence_id,
            "source_id": source_id,
            "relation": relation,
        })
        return self.store.append("EVIDENCE_LINKED", {
            "claim_id": claim_id,
            "source_id": source_id,
            "evidence_id": evidence_id,
            "relation": relation,
            "dependency_group": dependency_group,
            "method": method,
            "conditions": conditions,
        })

    def state(self):
        sources = [event["payload"] for event in self.store.events() if event["kind"] == "SOURCE_CAPTURE"]
        return {"sources": sources, "claims": self._claims}


def corpus_fixture(root: Path) -> RuvsonCorpusAdapter:
    """Build a minimal synthetic RUVSON snapshot shaped like the pinned one."""
    data = root / "data"
    (data / "lyrics").mkdir(parents=True)
    (data / "ope1_bridge_v011").mkdir(parents=True)
    source_text = "Смысл сохраняет различия.\n"
    lrc_text = "[00:01.00]Смысл сохраняет различия.\n"
    source_rel = "data/lyrics/01_source.txt"
    lrc_rel = "data/lyrics/01.lrc"
    (root / source_rel).write_text(source_text, encoding="utf-8")
    (root / lrc_rel).write_text(lrc_text, encoding="utf-8")
    catalog = {
        "meta": {"version": "fixture-1"},
        "classes": [{
            "code": "I", "name": "Time",
            "groups": [{
                "name": "Irreversibility",
                "units": [{
                    "id": "I-01",
                    "essence": "Time cannot be borrowed",
                    "meaning": "Time cannot be borrowed or returned.",
                    "songs": [1],
                    "axes": ["time"],
                }],
            }],
        }],
    }
    registry = {"tracks": [{
        "num": 1,
        "title": "Fixture song",
        "lrc": lrc_rel,
        "sha256_lrc": hashlib.sha256(lrc_text.encode("utf-8")).hexdigest(),
        "source_txt": source_rel,
        "sha256_txt": hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
        "sync": "fixture",
    }]}
    (data / "RUVSON_vse_smysly.json").write_text(
        json.dumps(catalog, ensure_ascii=False), encoding="utf-8"
    )
    (data / "lyrics" / "registry.json").write_text(
        json.dumps(registry, ensure_ascii=False), encoding="utf-8"
    )
    (data / "ope1_bridge_v011" / "bridge_summary.json").write_text("{}", encoding="utf-8")
    return RuvsonCorpusAdapter(root)


class SemanticCoreCoordinatorTests(unittest.TestCase):
    def test_one_run_connects_use_d_ruvson_processor_evaluator_human_receiver_witness(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as corpus_home:
            runtime = USE()
            cas = ContentAddressedStore(home)
            model = FakeThinkingModel()
            discipline = DisciplineGateway(model)
            human_claim = model.create_claim(
                "PID1",
                "The supplied source contains the human-authored statement under review.",
                "observation",
                {"scope": "one supplied text", "conditions": "test fixture"},
            )
            claim_id = human_claim["payload"]["claim_id"]
            delivered = []
            witnessed = []
            coordinator = SemanticCoreCoordinator(
                runtime,
                cas,
                discipline_gateway=discipline,
                corpus=corpus_fixture(Path(corpus_home)),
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
            source = "Смысл сохраняет различия.".encode()
            result = coordinator.run_text(
                run_id="semantic-demo-001",
                source_bytes=source,
                encoding="utf-8",
                source_ref="ruvson://song/1",
                song_number=1,
                processors=[DerivedTextProcessor()],
                target_language="en",
                processor_context={"reference_text": "independent reference", "language_pair": "ru-en"},
                discipline_claim_ids={"I-01": claim_id},
            )
            self.assertEqual(result.status, "DELIVERED")
            self.assertEqual(result.source_sha256, hashlib.sha256(source).hexdigest())
            # Discipline capture receipt (merged capture_use_source API).
            self.assertEqual(result.discipline_link["status"], "CAPTURED")
            self.assertTrue(result.discipline_link["discipline_source_id"].startswith("D-SRC-"))
            self.assertEqual(
                result.discipline_link["decoded_text_sha256"],
                hashlib.sha256(source).hexdigest(),
            )
            # Read-only RUVSON reference at track scope, nothing written into RUVSON.
            self.assertEqual(result.corpus_reference["status"], "CANONICAL_REGISTRY_TRACK")
            self.assertEqual(result.corpus_reference["granularity"], "track_level")
            self.assertEqual(result.corpus_reference["catalog_ingestion"]["status"], "RECORDED")
            self.assertEqual(
                result.corpus_reference["catalog_ingestion"]["observation"]["unit_ids"],
                ["I-01"],
            )
            self.assertEqual(len(result.corpus_reference["meaning_units"]), 1)
            self.assertEqual(result.corpus_reference["meaning_units"][0]["unit_id"], "I-01")
            self.assertEqual(
                result.corpus_reference["meaning_units"][0]["granularity"],
                "song_level_reference_not_line_annotation",
            )
            self.assertEqual(result.corpus_reference["meaning_units"][0]["observation_status"], "RECORDED")
            # Evidence linked only to the pre-existing human claim.
            self.assertEqual(len(result.discipline_positions), 1)
            position = result.discipline_positions[0]
            self.assertEqual(position["claim_id"], claim_id)
            self.assertEqual(position["link_status"], "LINKED")
            self.assertTrue(position["evidence_id"].startswith("D-EVD-"))
            self.assertEqual(position["association_level"], "song")
            self.assertEqual(position["line_level_alignment"], "UNKNOWN")
            state = model.state()
            self.assertEqual(len(state["claims"]), 1, "coordinator must not create claims")
            self.assertEqual(len(state["claims"][0]["evidence"]), 1)
            self.assertEqual(state["claims"][0]["evidence"][0]["relation"], "records")
            self.assertEqual(
                state["claims"][0]["evidence"][0]["source_id"],
                result.discipline_link["discipline_source_id"],
            )
            self.assertEqual(result.evaluations[0]["result"]["byte_identical"], False)
            self.assertEqual(result.evaluations[0]["result"]["reference_text"], "independent reference")
            self.assertEqual(delivered[0][0], source + b" [derived]")
            self.assertEqual(witnessed[0]["run_id"], "semantic-demo-001")
            self.assertEqual(len(runtime.observations), 2)
            self.assertEqual(
                {item["kind"] for item in runtime.observations},
                {"RUVSON_TRACK_CATALOG_LINK", "RUVSON_CATALOG_UNIT"},
            )
            self.assertTrue(
                all(item["epistemic_status"] == "OBSERVATION_ONLY" for item in runtime.observations)
            )
            kinds = [event["kind"] for event in runtime.ledger.events]
            self.assertIn("semantic.discipline.linked", kinds)
            self.assertIn("semantic.corpus.reference", kinds)
            self.assertIn("semantic.discipline.positions.linked", kinds)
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

    def test_claim_bindings_fail_closed_without_gateway_or_corpus(self):
        with tempfile.TemporaryDirectory() as home:
            coordinator = SemanticCoreCoordinator(USE(), ContentAddressedStore(home))
            with self.assertRaisesRegex(ValueError, "discipline gateway"):
                coordinator.run_text(
                    run_id="bindings-001",
                    source_bytes=b"source",
                    encoding="utf-8",
                    source_ref="urn:test:source",
                    discipline_claim_ids={"I-01": "D-CLM-001"},
                )
            model = FakeThinkingModel()
            coordinator_with_gateway = SemanticCoreCoordinator(
                USE(),
                ContentAddressedStore(home),
                discipline_gateway=DisciplineGateway(model),
            )
            with self.assertRaisesRegex(ValueError, "RUVSON corpus"):
                coordinator_with_gateway.run_text(
                    run_id="bindings-002",
                    source_bytes=b"source",
                    encoding="utf-8",
                    source_ref="urn:test:source",
                    discipline_claim_ids={"I-01": "D-CLM-001"},
                )

    def test_claim_binding_for_unassociated_unit_fails_closed(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as corpus_home:
            runtime = USE()
            model = FakeThinkingModel()
            discipline = DisciplineGateway(model)
            claim_id = model.create_claim("PID1", "statement", "observation", {})["payload"]["claim_id"]
            coordinator = SemanticCoreCoordinator(
                runtime,
                ContentAddressedStore(home),
                discipline_gateway=discipline,
                corpus=corpus_fixture(Path(corpus_home)),
            )
            with self.assertRaisesRegex(ValueError, "not associated with this run"):
                coordinator.run_text(
                    run_id="bindings-003",
                    source_bytes=b"source",
                    encoding="utf-8",
                    source_ref="ruvson://song/1",
                    song_number=1,
                    discipline_claim_ids={"I-99": claim_id},
                )
            self.assertEqual(runtime.ledger.events[-1]["kind"], "semantic.run.failed")
            self.assertEqual(len(model.state()["claims"][0]["evidence"]), 0)

    def test_song_without_canonical_registry_entry_records_reference_without_ingestion(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as corpus_home:
            runtime = USE()
            coordinator = SemanticCoreCoordinator(
                runtime,
                ContentAddressedStore(home),
                corpus=corpus_fixture(Path(corpus_home)),
            )
            result = coordinator.run_text(
                run_id="unknown-song-001",
                source_bytes=b"source",
                encoding="utf-8",
                source_ref="ruvson://song/7",
                song_number=7,
            )
            self.assertEqual(result.status, "AWAITING_HUMAN_DECISION")
            self.assertEqual(result.corpus_reference["status"], "UNKNOWN_WITHIN_SNAPSHOT")
            self.assertNotIn("catalog_ingestion", result.corpus_reference)
            self.assertEqual(result.corpus_reference["meaning_units"], [])
            self.assertEqual(result.discipline_positions, ())
            kinds = [event["kind"] for event in runtime.ledger.events]
            self.assertIn("semantic.corpus.reference", kinds)
            self.assertEqual(kinds[-1], "semantic.run.completed")


if __name__ == "__main__":
    unittest.main()
