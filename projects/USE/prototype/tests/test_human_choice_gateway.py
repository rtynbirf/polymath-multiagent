from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from integrations.human_choice_gateway import HumanChoiceDisciplineNemoyGateway


class DurableStore:
    def __init__(self, path):
        self.path = Path(path)
        self.events()
    def events(self):
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line]
    def append(self, kind, payload):
        events = self.events()
        event_id = f"event-{len(events) + 1}"
        previous = events[-1]["hash"] if events else "0" * 64
        body = {"event_id": event_id, "kind": kind, "payload": payload, "prev_hash": previous}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        with self.path.open("a") as stream:
            stream.write(json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n")
        return body


class ThinkingModel:
    def __init__(self, path):
        self.store = DurableStore(path)
    def state(self):
        events = self.store.events()
        return {"ledger_head": events[-1]["hash"] if events else None, "claims": [], "evidence_count": 0, "conflicts": []}



DISCIPLINE_PEER = os.environ.get("USE_DISCIPLINE_PATH")
NEMOY_PEER = os.environ.get("USE_NEMOY_PATH")


@unittest.skipUnless(DISCIPLINE_PEER and NEMOY_PEER, "real Discipline and Nemoy peers not configured")
class RealPeerHumanChoiceGatewayTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(DISCIPLINE_PEER).resolve()))
        sys.path.insert(0, str(Path(NEMOY_PEER).resolve()))
        from thinking_engine.model import ThinkingModel as PeerThinkingModel
        from thinking_engine.store import EventStore
        import nemoy_witness
        self.temp = tempfile.TemporaryDirectory()
        self.store = EventStore(Path(self.temp.name) / "discipline.db")
        self.peer_model_cls = PeerThinkingModel
        self.model = self.peer_model_cls(self.store)
        self.nemoy = nemoy_witness
        self.old_ledger_path = nemoy_witness.LEDGER_PATH
        nemoy_witness.LEDGER_PATH = Path(self.temp.name) / "WITNESS_LEDGER.jsonl"

    def tearDown(self):
        self.nemoy.LEDGER_PATH = self.old_ledger_path
        self.store.close()
        self.temp.cleanup()

    def test_real_discipline_event_and_real_nemoy_witness_survive_replay(self):
        receipt = {
            "choice_id": "real-peer-choice-64",
            "package_sha256": "e" * 64,
            "revision": 1,
            "action": "APPROVE",
            "actor": "human:peer-test-user",
            "payload_sha256": "f" * 64,
            "edited_text_sha256": None,
            "received_at": 1765000000.0,
            "d_sync_status": "PENDING_D_SYNC",
        }
        first = HumanChoiceDisciplineNemoyGateway(self.model)(receipt)
        self.assertTrue(first["discipline_event_id"])
        self.assertTrue(first["nemoy_witness"]["ledger"]["valid"])
        self.assertTrue(first["nemoy_witness"]["independent_statement_check"]["hash_ok"])
        # Restart the real Discipline EventStore and rehydrate the peer model.
        self.store.close()
        from thinking_engine.store import EventStore
        restarted_store = EventStore(Path(self.temp.name) / "discipline.db")
        self.store = restarted_store
        restarted_model = self.peer_model_cls(restarted_store)
        second = HumanChoiceDisciplineNemoyGateway(restarted_model)(receipt)
        self.assertEqual(first["discipline_event_id"], second["discipline_event_id"])
        self.assertEqual(len([e for e in restarted_model.store.events()
                              if e.get("kind") == "USE_HUMAN_REVIEW_DECISION"]), 1)
        self.assertEqual(len(self.nemoy.read_ledger()), 1)
        self.assertEqual(self.nemoy.read_ledger()[0]["finding_id"], receipt["choice_id"])


class HumanChoiceGatewayTests(unittest.TestCase):
    def test_human_choice_sync_and_nemoy_witness_are_bound_and_idempotent_after_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            store_path = str(Path(tmp) / "discipline.jsonl")
            witness_path = Path(tmp) / "nemoy.jsonl"
            def append_witness(snapshot, finding_id):
                existing = [json.loads(x) for x in witness_path.read_text().splitlines()] if witness_path.exists() else []
                for item in existing:
                    if item["finding_id"] == finding_id:
                        self.assertEqual(item["observation"]["decision_sha256"], snapshot["decision_sha256"])
                        return {"record": item, "truth_attested": False}
                record = {"finding_id": finding_id, "observation": snapshot, "truth_attested": False}
                with witness_path.open("a") as stream:
                    stream.write(json.dumps(record, sort_keys=True) + "\n")
                return {"record": record, "truth_attested": False}

            receipt = {
                "choice_id": "choice-abc",
                "package_sha256": "a" * 64,
                "revision": 3,
                "action": "APPROVE",
                "actor": "human:singulyar-user-42",
                "payload_sha256": "b" * 64,
                "edited_text_sha256": None,
                "received_at": 1765000000.0,
                "d_sync_status": "PENDING_D_SYNC",
            }
            first = HumanChoiceDisciplineNemoyGateway(
                ThinkingModel(store_path), nemoy_append=append_witness
            )(receipt)
            self.assertEqual(first["choice_id"], receipt["choice_id"])
            self.assertTrue(first["discipline_event_id"])
            self.assertEqual(first["nemoy_witness"]["record"]["finding_id"], receipt["choice_id"])
            self.assertFalse(first["nemoy_witness"]["truth_attested"])

            # Simulate process restart: new model/store instance replays exact choice.
            second = HumanChoiceDisciplineNemoyGateway(
                ThinkingModel(store_path), nemoy_append=append_witness
            )(receipt)
            self.assertEqual(first["discipline_event_id"], second["discipline_event_id"])
            self.assertEqual(len(ThinkingModel(store_path).store.events()), 1)
            self.assertEqual(len(witness_path.read_text().splitlines()), 1)

            changed = {**receipt, "action": "REJECT"}
            with self.assertRaisesRegex(RuntimeError, "different decision content"):
                HumanChoiceDisciplineNemoyGateway(
                    ThinkingModel(store_path), nemoy_append=append_witness
                )(changed)

    def test_non_human_actor_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = {
                "choice_id": "choice-1", "package_sha256": "a" * 64,
                "revision": 1, "action": "APPROVE", "actor": "agent:model",
            }
            gateway = HumanChoiceDisciplineNemoyGateway(
                ThinkingModel(str(Path(tmp) / "discipline.jsonl")),
                nemoy_append=lambda snapshot, finding_id: {"record": snapshot, "truth_attested": False},
            )
            with self.assertRaisesRegex(RuntimeError, "authenticated human"):
                gateway(receipt)


if __name__ == "__main__":
    unittest.main()
