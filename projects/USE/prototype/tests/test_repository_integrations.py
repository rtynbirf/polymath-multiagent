"""Execute actual peer repository APIs in CI; tests skip only outside the peer harness."""
from __future__ import annotations

import json
import os
import sys
import unittest
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer


def add_peer_path(env_name):
    value = os.environ.get(env_name)
    if value:
        path = str(Path(value).resolve())
        if path not in sys.path:
            sys.path.insert(0, path)
        return Path(path)
    return None

NEMOY = add_peer_path("USE_NEMOY_PATH")
RUNTIME = add_peer_path("USE_RUNTIME_PROTOCOL_PATH")
POLYMATH = add_peer_path("USE_POLYMATH_PATH")
DISCIPLINE = add_peer_path("USE_DISCIPLINE_PATH")

class TestRealNemoyRepository(unittest.TestCase):
    @unittest.skipUnless(NEMOY, "peer checkout not configured")
    def test_writer_chain_replay_independent_check_and_tamper_detection(self):
        import nemoy_witness
        from branch_reconciliation import IndependentChecker
        from integrations.nemoy_svidetel import append_to_nemoy
        ledger_path = nemoy_witness.LEDGER_PATH
        original_bytes = ledger_path.read_bytes()
        checker = IndependentChecker()
        try:
            result = append_to_nemoy(
                {"claims": [], "evidence_count": 0, "conflicts": []},
                "USE-INTEGRATION-TEST-001", "2026-12-05T00:00:00Z",
                nemoy_module=nemoy_witness, checker=checker,
            )
            self.assertTrue(result["ledger"]["valid"])
            self.assertGreaterEqual(result["ledger"]["count"], 1)
            self.assertTrue(result["independent_statement_check"]["hash_ok"])
            self.assertFalse(result["truth_attested"])
            replayed = nemoy_witness.read_ledger()
            self.assertEqual(replayed[-1]["finding_id"], "USE-INTEGRATION-TEST-001")
            replay_check = checker.verify_statement(replayed[-1]["detached_statement"])
            self.assertTrue(replay_check["hash_ok"])
            self.assertGreaterEqual(len(replayed), 2)
            replayed[-2]["timestamp"] = str(replayed[-2].get("timestamp", "")) + ".tampered"
            tampered_lines = [
                json.dumps(row, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
                for row in replayed
            ]
            ledger_path.write_text(chr(10).join(tampered_lines) + chr(10), encoding="utf-8")
            tamper_ok, _, _ = nemoy_witness.verify_ledger()
            self.assertFalse(tamper_ok, "tampering with a chained predecessor must be detected")
        finally:
            ledger_path.write_bytes(original_bytes)

class TestRealRuntimeProtocolRepository(unittest.TestCase):
    @unittest.skipUnless(RUNTIME, "peer checkout not configured")
    def test_actual_fold_with_replays_events_without_mutation(self):
        from integrations.runtime_protocol import fold_use_history
        events = [
            {"seq": 1, "kind": "evidence.ingested", "hash": "h1"},
            {"seq": 2, "kind": "claim.asserted", "hash": "h2"},
            {"seq": 3, "kind": "delivery.created", "hash": "h3"},
        ]
        before = [dict(event) for event in events]
        state = fold_use_history(events)
        self.assertEqual(state["counts"], {
            "evidence.ingested": 1, "claim.asserted": 1, "delivery.created": 1,
        })
        self.assertEqual(state["last_seq"], 3)
        self.assertEqual(state["last_hash"], "h3")
        self.assertEqual(events, before)

class TestRealPolymathRepository(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(POLYMATH, "peer checkout not configured")
    async def test_real_orchestrator_reports_become_observations(self):
        from integrations.polymath_multiagent import (
            ingest_observations,
            run_polymath,
            synthesis_observation_bundle,
        )
        from use import USE

        from polymath import Agent
        async def research(task):
            return [f"source located for {task}"]
        async def critique(task):
            return [f"counterexample requested for {task}"]
        synthesis = await run_polymath(
            [Agent("Scout", "research", research), Agent("Critic", "critique", critique)],
            "USE integration",
        )
        bundle = synthesis_observation_bundle(
            synthesis,
            evidence_resolver=lambda report, finding, index: [f"evidence:{report.skill}:{index}"],
        )
        runtime = USE()
        ingest_observations(runtime, bundle["observations"])
        state = runtime.semantic_state()
        self.assertEqual(bundle["agents_count"], 2)
        self.assertEqual(bundle["report_count"], 2)
        self.assertEqual(len(state["observations"]), 2)
        self.assertEqual(len(state["claims"]), 0)
        self.assertTrue(all(o["evidence_refs"] for o in state["observations"]))


class TestRealDisciplineRepository(unittest.TestCase):
    @unittest.skipUnless(DISCIPLINE, "Discipline peer checkout not configured")
    def test_gateway_captures_real_source_claim_and_evidence(self):
        from thinking_engine.server import App, Handler
        from use.discipline import DisciplineGateway
        import hashlib

        with tempfile.TemporaryDirectory() as home:
            Handler.app = App(home)
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                gateway = DisciplineGateway(
                    f"http://127.0.0.1:{server.server_port}"
                )
                raw = "Смысл сохраняет различия.".encode("utf-8")
                link = gateway.capture_text(
                    run_id="USE-050-REAL-PEER-001",
                    evidence_id="USE-EVD-001",
                    source_bytes=raw,
                    source_byte_sha256=hashlib.sha256(raw).hexdigest(),
                    encoding="utf-8",
                )
                claim = gateway.create_position(
                    link=link,
                    statement="Проверяемая позиция из USE",
                    kind="hypothesis",
                    status="UNKNOWN",
                )
                evidence = gateway.link_evidence(
                    link=link,
                    claim_id=claim["claim_id"],
                    relation="records",
                    dependency_group="USE-050-fixture",
                    method="real peer integration test",
                )
                self.assertEqual(evidence["source_id"], link.discipline_source_id)
                self.assertEqual(Handler.app.store.verify()["ok"], True)
                state = Handler.app.model.state()
                self.assertEqual(len(state["sources"]), 1)
                self.assertEqual(len(state["claims"]), 1)
                self.assertEqual(len(state["claims"][0]["evidence"]), 1)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
                Handler.app.store.close()


class TestRealSemanticCoreComposition(unittest.TestCase):
    @unittest.skipUnless(
        DISCIPLINE and NEMOY and os.environ.get("USE_RUVSON_CATALOGUE_PATH"),
        "Discipline, Nemoy and RUVSON peer checkouts are required",
    )
    def test_real_d_ruvson_processor_evaluator_human_receiver_run(self):
        import hashlib
        from use import ContentAddressedStore, ProcessingResult, SemanticCoreCoordinator, USE
        from use.discipline import DisciplineGateway
        from use.ruvson import RuvsonCorpusAdapter
        from thinking_engine.server import App, Handler
        import nemoy_witness
        from branch_reconciliation import IndependentChecker
        from integrations.nemoy_svidetel import append_to_nemoy

        class FixtureProcessor:
            processor_id = "semantic-core.integration-fixture"
            version = "1"

            def process(self, payload, **kwargs):
                return ProcessingResult(
                    payload=payload + b"\n[derived]",
                    media_type="text/plain",
                    language="ru",
                    quality={"fixture": True},
                )

        class FixtureEvaluator:
            evaluator_id = "semantic-core.byte-difference"
            version = "1"

            def evaluate(self, source, output, context):
                return {
                    "source_sha256": hashlib.sha256(source).hexdigest(),
                    "output_sha256": hashlib.sha256(output).hexdigest(),
                    "byte_identical": source == output,
                }

        catalogue_path = Path(os.environ["USE_RUVSON_CATALOGUE_PATH"])
        data_dir = catalogue_path.parent
        repository_root = data_dir.parent
        registry_path = data_dir / "lyrics" / "registry.json"
        corpus = RuvsonCorpusAdapter(
            catalogue_path.read_bytes(),
            catalogue_ref="https://github.com/rtynbirf/ruvson-lyrics/blob/main/data/RUVSON_vse_smysly.json",
            expected_sha256="6165cdd7f20060b6bd9160b5ef45b855f7f32b6ba791a8ba33924edf7490b3ee",
            raw_registry=registry_path.read_bytes(),
            expected_registry_sha256="4a74da5a274eb35f5d2eb2acd685fcbf7496b471d6553f0b3dc008357ae47640",
        )
        track = corpus.track_for_song(2)
        self.assertIsNotNone(track)
        source_path = repository_root / track.lrc_path
        source_bytes = source_path.read_bytes()
        units = corpus.units_for_song(2)
        self.assertGreater(len(units), 0)

        nemoy_ledger_path = nemoy_witness.LEDGER_PATH
        nemoy_ledger_existed = nemoy_ledger_path.exists()
        nemoy_ledger_original = nemoy_ledger_path.read_bytes() if nemoy_ledger_existed else b""
        checker = IndependentChecker()

        def witness_callback(manifest):
            return append_to_nemoy(
                manifest,
                "USE-052-REAL-D-R-P-A-H-N-001",
                "2026-12-05T00:00:00Z",
                nemoy_module=nemoy_witness,
                checker=checker,
            )

        with tempfile.TemporaryDirectory() as home:
            Handler.app = App(home)
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                runtime = USE()
                cas = ContentAddressedStore(Path(home) / "use-cas")
                coordinator = SemanticCoreCoordinator(
                    runtime,
                    cas,
                    discipline_gateway=DisciplineGateway(
                        f"http://127.0.0.1:{server.server_port}"
                    ),
                    corpus=corpus,
                    evaluators=[FixtureEvaluator()],
                    decision=lambda packet: {
                        "selected_output_evidence_id": packet["transformations"][0]["output_evidence_id"],
                        "decision": "accept-fixture",
                    },
                    receiver=lambda payload, context: {
                        "delivered": True,
                        "output_sha256": hashlib.sha256(payload).hexdigest(),
                    },
                    witness=witness_callback,
                )
                result = coordinator.run_text(
                    run_id="USE-052-REAL-D-R-P-001",
                    source_bytes=source_bytes,
                    encoding="utf-8",
                    source_ref=track.lrc_path,
                    song_number=2,
                    corpus_text_path=track.lrc_path,
                    processors=[FixtureProcessor()],
                    target_language="ru",
                )
                self.assertEqual(result.status, "DELIVERED")
                self.assertEqual(len(result.discipline_positions), len(units))
                self.assertTrue(all(p["status"] == "UNKNOWN" for p in result.discipline_positions))
                self.assertTrue(all(p["line_level_alignment"] == "UNKNOWN" for p in result.discipline_positions))
                self.assertFalse(result.evaluations[0]["result"]["byte_identical"])
                self.assertTrue(result.delivery["delivered"])
                self.assertTrue(result.witness["ledger"]["valid"])
                self.assertTrue(result.witness["independent_statement_check"]["hash_ok"])
                self.assertFalse(result.witness["truth_attested"])
                state = Handler.app.model.state()
                self.assertEqual(len(state["sources"]), 1)
                self.assertEqual(len(state["claims"]), len(units))
                self.assertTrue(all(len(claim["evidence"]) == 1 for claim in state["claims"]))
                self.assertTrue(Handler.app.store.verify()["ok"])
                self.assertEqual(runtime.ledger.verify()[0], True)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
                Handler.app.store.close()
                if nemoy_ledger_existed:
                    nemoy_ledger_path.write_bytes(nemoy_ledger_original)
                else:
                    nemoy_ledger_path.unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()
