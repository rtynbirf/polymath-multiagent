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

if __name__ == "__main__":
    unittest.main()
