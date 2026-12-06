"""Read-only integration tests against the pinned RUVSON corpus snapshot."""
from __future__ import annotations

import os
import unittest
from pathlib import Path

from integrations.ruvson_corpus import RuvsonCorpusAdapter
from use import USE

ROOT = os.environ.get("USE_RUVSON_PATH")


@unittest.skipUnless(ROOT, "RUVSON corpus peer checkout not configured")
class RuvsonCorpusAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = RuvsonCorpusAdapter(Path(ROOT))

    def test_inventory_reports_actual_registry_and_catalog_scopes_separately(self):
        inventory = self.adapter.inventory()
        self.assertEqual(inventory["semantic_unit_count"], 70)
        self.assertEqual(inventory["class_count"], 10)
        self.assertEqual(inventory["group_count"], 33)
        self.assertEqual(inventory["canonical_registry_track_count"], 68)
        self.assertEqual(inventory["catalog_song_reference_count"], 70)
        self.assertEqual(inventory["catalog_song_references"], list(range(1, 71)))
        self.assertEqual(inventory["relation_candidate_count"], 7)
        self.assertEqual(inventory["relation_candidate_verdicts"], ["UNKNOWN"])

    def test_canonical_track_is_verified_against_registry_sha(self):
        song = self.adapter.resolve_song(1)
        self.assertEqual(song["status"], "CANONICAL_REGISTRY_TRACK")
        self.assertEqual(song["lrc"]["status"], "PRESENT_HASH_VERIFIED")
        self.assertEqual(song["source_text"]["status"], "PRESENT_HASH_VERIFIED")

    def test_song_69_and_70_are_exposed_as_asr_not_promoted_to_clean_registry(self):
        for number in (69, 70):
            song = self.adapter.resolve_song(number)
            self.assertEqual(song["status"], "ASR_TRANSCRIPT_NOT_CANONICAL")
            self.assertEqual(song["source_text"]["status"], "ASR_TRANSCRIPT_NOT_SOUND_VERIFIED")
            self.assertFalse(song["canonical_registry_entry"])
            self.assertEqual(song["karaoke_lrc"]["status"], "ASR_LABELLED_NOT_CLEAN")

    def test_semantic_unit_keeps_song_level_granularity_and_quality_boundary(self):
        unit = self.adapter.resolve_unit("I-02")
        self.assertEqual(unit["status"], "CATALOG_ENTRY")
        self.assertEqual(unit["granularity"], "song_level_reference_not_line_annotation")
        self.assertEqual(unit["semantic_quality"], "catalogued_not_independently_assessed")
        self.assertEqual(unit["song_references"][0]["song_number"], 2)

    def test_relation_candidates_remain_unknown_and_undirected(self):
        candidates = self.adapter.relation_candidates()
        self.assertEqual(len(candidates), 7)
        self.assertTrue(all(item["verifier_verdict"] == "UNKNOWN" for item in candidates))
        self.assertTrue(all(item["direction"] == "UNDETERMINED" for item in candidates))


    def test_catalog_unit_enters_existing_use_ledger_as_observation_only(self):
        runtime = USE()
        result = self.adapter.record_unit_observation(runtime, "I-02")
        self.assertEqual(result["status"], "RECORDED")
        state = runtime.semantic_state()
        self.assertEqual(len(state["observations"]), 1)
        self.assertEqual(state["claims"], [])
        observation = state["observations"][0]
        self.assertEqual(observation["kind"], "RUVSON_CATALOG_UNIT")
        self.assertEqual(observation["epistemic_status"], "OBSERVATION_ONLY")
        self.assertTrue(observation["promotion_requires_evidence"])
        self.assertEqual(observation["mapping_to_source"], "NOT_ESTABLISHED")
        self.assertEqual(observation["granularity"], "song_level_reference_not_line_annotation")

    def test_catalog_unit_observation_exact_retry_does_not_duplicate_ledger_entry(self):
        runtime = USE()
        first = self.adapter.record_unit_observation(runtime, "I-02")
        event_count = len(runtime.ledger.events)
        second = self.adapter.record_unit_observation(runtime, "I-02")
        self.assertEqual(first["observation"]["observation_id"], second["observation"]["observation_id"])
        self.assertEqual(second["status"], "REPLAYED")
        self.assertEqual(len(runtime.ledger.events), event_count)


if __name__ == "__main__":
    unittest.main()
