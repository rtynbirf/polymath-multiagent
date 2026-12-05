import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from use import USE, Claim, Ledger


class TestPersistentLedger(unittest.TestCase):
    def test_restart_reloads_evidence_claims_observations_and_revisions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "use-events.jsonl"
            first = USE(ledger_path=path)
            evidence = first.ingest(
                {"source": "fixture", "value": "original"},
                "application/json",
                source_ref="fixture://one",
                context={"scope": "test"},
            )
            old = Claim.make("item", "state", "open", evidence_refs=[evidence.evidence_id])
            first.assert_claim(old)
            first.add_observation({
                "observation_id": "obs-1",
                "content": "independent report",
                "epistemic_status": "OBSERVATION_ONLY",
            })
            replacement = Claim.make(
                "item", "state", "closed", evidence_refs=[evidence.evidence_id]
            )
            first.revise_claim(old.claim_id, replacement, "verified correction")

            reopened = USE(ledger_path=path)
            state = reopened.semantic_state()
            self.assertEqual(state["evidence_count"], 1)
            self.assertEqual([claim["object"] for claim in state["claims"]], ["closed"])
            self.assertEqual(state["superseded_claim_ids"], [old.claim_id])
            self.assertEqual(len(state["observations"]), 1)
            self.assertTrue(reopened.ledger.verify()[0])

            replayed = USE.replay(reopened.export_events())
            self.assertEqual(replayed.semantic_state()["claims"], state["claims"])
            self.assertEqual(replayed.semantic_state()["observations"], state["observations"])

    def test_invalid_revision_does_not_supersede_existing_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = USE(ledger_path=Path(directory) / "ledger.jsonl")
            evidence = runtime.ingest("known evidence")
            original = Claim.make("x", "status", "active", evidence_refs=[evidence.evidence_id])
            runtime.assert_claim(original)
            invalid = Claim.make("x", "status", "inactive", evidence_refs=["missing-evidence"])
            with self.assertRaisesRegex(ValueError, "unknown evidence refs"):
                runtime.revise_claim(original.claim_id, invalid, "invalid replacement")
            state = runtime.semantic_state()
            self.assertEqual([claim["claim_id"] for claim in state["claims"]], [original.claim_id])
            self.assertEqual(state["superseded_claim_ids"], [])
            self.assertNotIn("claim.superseded", [event["kind"] for event in runtime.export_events()])

    def test_concurrent_file_appends_have_unique_monotonic_sequences(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "concurrent.jsonl"
            def append_one(index):
                return Ledger(path).append("parallel.test", {"index": index})["seq"]
            with ThreadPoolExecutor(max_workers=8) as pool:
                sequences = list(pool.map(append_one, range(40)))
            self.assertEqual(sorted(sequences), list(range(1, 41)))
            reopened = Ledger(path)
            self.assertTrue(reopened.verify()[0])
            self.assertEqual(len(reopened.events), 40)

    def test_corrupt_jsonl_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corrupt.jsonl"
            ledger = Ledger(path)
            ledger.append("fixture", {"payload": "original"})
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            rows[0]["data"]["payload"] = "tampered"
            path.write_text(
                "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "invalid ledger"):
                Ledger(path)
            self.assertFalse(ledger.verify()[0])

    def test_refresh_observes_another_runtime_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "shared.jsonl"
            writer = USE(ledger_path=path)
            reader = USE(ledger_path=path)
            evidence = writer.ingest("written by first runtime")
            self.assertEqual(reader.semantic_state()["evidence_count"], 1)
            self.assertIn(evidence.evidence_id, reader.evidence)


if __name__ == "__main__":
    unittest.main()
