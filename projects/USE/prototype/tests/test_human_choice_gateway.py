from __future__ import annotations

import hashlib
import json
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
