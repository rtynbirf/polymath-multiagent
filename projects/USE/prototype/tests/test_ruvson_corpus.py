"""Read-only integration tests against the pinned RUVSON corpus snapshot."""
from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

from integrations.ruvson_corpus import RuvsonCorpusAdapter
from use import (
    USE,
    ContentAddressedStore,
    SingulyarTranslationResultProcessor,
    TransformationPipeline,
)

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


    def test_canonical_song_sources_ingest_to_cas_and_link_catalog_units(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            runtime = USE()
            cas = ContentAddressedStore(Path(directory) / "cas")
            result = self.adapter.ingest_song_sources(runtime, cas, 1)
            self.assertEqual(result["status"], "RECORDED")
            self.assertEqual(set(result["evidence_refs"]), {"source_text", "lrc"})
            self.assertEqual(len(runtime.evidence), 2)
            self.assertEqual(runtime.claims, {})
            for role, evidence_id in result["evidence_refs"].items():
                evidence = runtime.evidence[evidence_id]
                raw = cas.get("sha256:" + evidence.content_hash)
                record = result["song"]["source_text" if role == "source_text" else "lrc"]
                self.assertEqual(__import__("hashlib").sha256(raw).hexdigest(), record["sha256"])
                self.assertEqual(evidence.source_ref, f"ruvson://track/1/{role}")
            observation = result["observation"]
            self.assertEqual(observation["epistemic_status"], "OBSERVATION_ONLY")
            self.assertEqual(observation["mapping_basis"], "catalog song-number reference")
            self.assertEqual(observation["granularity"], "track_level_only_no_line_or_timestamp_alignment")
            self.assertTrue(observation["unit_ids"])
            self.assertEqual(set(observation["evidence_refs"].values()), set(result["evidence_refs"].values()))

    def test_canonical_song_ingestion_exact_retry_reuses_evidence_and_observation(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            runtime = USE()
            cas = ContentAddressedStore(Path(directory) / "cas")
            first = self.adapter.ingest_song_sources(runtime, cas, 1)
            event_count = len(runtime.ledger.events)
            second = self.adapter.ingest_song_sources(runtime, cas, 1)
            self.assertEqual(second["status"], "REPLAYED")
            self.assertEqual(second["evidence_refs"], first["evidence_refs"])
            self.assertEqual(second["observation"]["observation_id"], first["observation"]["observation_id"])
            self.assertEqual(len(runtime.ledger.events), event_count)
            self.assertEqual(len(runtime.evidence), 2)
            self.assertEqual(len(runtime.observations), 1)

    def test_noncanonical_asr_song_cannot_be_ingested_as_clean_source(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(
            Exception, "not a canonical registry track"
        ):
            self.adapter.ingest_song_sources(USE(), ContentAddressedStore(Path(directory) / "cas"), 69)


    def test_real_ruvson_track_flows_through_upstream_singulyar_bridge_into_use(self):
        import tempfile

        peer = os.environ.get("USE_SINGULYAR_PATH")
        if not peer:
            self.skipTest("Singulyar peer checkout is not configured in this run")
        with tempfile.TemporaryDirectory() as directory:
            runtime = USE()
            cas = ContentAddressedStore(Path(directory) / "cas")
            ingested = self.adapter.ingest_song_sources(runtime, cas, 1)
            source_id = ingested["evidence_refs"]["source_text"]
            source = runtime.evidence[source_id]
            source_bytes = cas.get("sha256:" + source.content_hash)
            source_text = source_bytes.decode("utf-8")
            script = Path(__file__).with_name("peer_singulyar_bridge.mjs")
            completed = subprocess.run(
                ["node", str(script), peer, source_id, source_text],
                capture_output=True, text=True, timeout=30, check=True,
            )
            result = json.loads(completed.stdout)
            processor = SingulyarTranslationResultProcessor(
                result, expected_request_id="peer-req-1"
            )
            receipt = TransformationPipeline(runtime, cas).transform(
                source_id, processor,
                target_language="es",
                target_media_type="text/plain",
                context={
                    "ruvson_song_number": 1,
                    "ruvson_catalog_observation_id": ingested["observation"]["observation_id"],
                },
            )
            output = runtime.evidence[receipt.output_evidence_id]
            output_bytes = cas.get("sha256:" + output.content_hash)
            self.assertEqual(output_bytes, b"translated:" + source_bytes)
            self.assertEqual(cas.get("sha256:" + source.content_hash), source_bytes)
            output_context = runtime.context[output.evidence_id]
            self.assertEqual(output_context["derived_from"], source_id)
            self.assertEqual(output_context["ruvson_song_number"], 1)
            self.assertEqual(
                output_context["ruvson_catalog_observation_id"],
                ingested["observation"]["observation_id"],
            )
            self.assertEqual(len(runtime.semantic_state()["observations"]), 1)
            self.assertEqual(runtime.semantic_state()["claims"], [])

    def test_song_ingestion_replays_after_use_ledger_restart(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "use-events.jsonl"
            cas = ContentAddressedStore(root / "cas")
            first_runtime = USE(ledger_path=ledger)
            first = self.adapter.ingest_song_sources(first_runtime, cas, 1)
            event_count = len(first_runtime.ledger.events)

            restarted = USE(ledger_path=ledger)
            replay = self.adapter.ingest_song_sources(restarted, cas, 1)
            self.assertEqual(replay["status"], "REPLAYED")
            self.assertEqual(replay["evidence_refs"], first["evidence_refs"])
            self.assertEqual(len(restarted.ledger.events), event_count)
            self.assertEqual(len(restarted.evidence), 2)
            self.assertEqual(len(restarted.observations), 1)
            self.assertEqual(restarted.ledger.verify()[0], True)


    def test_coverage_manifest_inventories_five_dossiers_and_verifies_ope_packages(self):
        manifest = self.adapter.coverage_manifest()
        self.assertEqual(manifest["schema"], "ruvson.coverage-manifest/1")
        self.assertEqual(manifest["commit"], "d848e304890b01998585da0a293c9041bb4d0ea7")
        self.assertEqual(manifest["inventory"]["reconciliation_dossier_count"], 5)
        self.assertEqual(manifest["inventory"]["reconciliation_dossier_song_numbers"], [1, 9, 11, 25, 32])
        self.assertEqual(manifest["inventory"]["reconciliation_dossiers_without_markdown_pair"], 0)
        self.assertEqual(len(manifest["reconciliation_dossiers"]), 5)
        self.assertTrue(all(item["json"]["sha256"] for item in manifest["reconciliation_dossiers"]))
        self.assertTrue(all(item["markdown"]["status"] == "PRESENT_AT_PINNED_COMMIT"
                            for item in manifest["reconciliation_dossiers"]))
        self.assertEqual(len(manifest["ope1"]["packages"]), 7)
        self.assertTrue(all(item["verifier_verdict"] == "UNKNOWN"
                            for item in manifest["ope1"]["packages"]))
        self.assertTrue(all("INTEGRITY_VERIFIED_NO_SIGNATURE_TRUST_LAYER" in item["reason_codes"]
                            for item in manifest["ope1"]["packages"]))
        self.assertEqual(manifest["coverage_gaps"]["ope_packages_refuted_or_unverified"], [])
        self.assertEqual(manifest["coverage_gaps"]["ope_lineage"]["status"], "VERIFIED")
        self.assertTrue(all(item["package_file_sha256"] for item in manifest["ope1"]["packages"]))
        self.assertEqual(manifest["coverage_gaps"]["dossiers_without_markdown_pair"], [])
        self.assertEqual(manifest["coverage_gaps"]["catalog_song_numbers_without_canonical_registry_track"], [69, 70])
        self.assertEqual(
            {item["status_as_recorded"] for item in manifest["ope1"]["quote_checks"]},
            {"VERIFIED_AT", "ABSENCE_VERIFIED"},
        )
        self.assertTrue(all(
            item["interpretation"] == "RAW_VERIFIER_OUTPUT_NOT_PROMOTED_TO_GLOBAL_ABSENCE_OR_TRUTH"
            for item in manifest["ope1"]["quote_checks"]
        ))


if __name__ == "__main__":
    unittest.main()
