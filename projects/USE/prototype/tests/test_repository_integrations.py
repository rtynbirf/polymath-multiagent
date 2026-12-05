"""Repository-connected integration tests.

The workflow checks out the real peer repositories. These tests then import and
execute their committed Python APIs; no fake adapter implementation is used.
"""
from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path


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


class TestRealNemoyRepository(unittest.TestCase):
    @unittest.skipUnless(NEMOY, "peer checkout not configured")
    def test_real_writer_chain_and_independent_statement_checker(self):
        from integrations.nemoy_svidetel import append_to_nemoy

        import nemoy_witness
        from branch_reconciliation import IndependentChecker

        result = append_to_nemoy(
            {"claims": [], "evidence_count": 0, "conflicts": []},
            "USE-INTEGRATION-TEST-001",
            "2026-12-05T00:00:00Z",
            nemoy_module=nemoy_witness,
            checker=IndependentChecker(),
        )
        self.assertTrue(result["ledger"]["valid"])
        self.assertGreaterEqual(result["ledger"]["count"], 1)
        self.assertTrue(result["independent_statement_check"]["hash_ok"])
        self.assertFalse(result["truth_attested"])


class TestRealRuntimeProtocolRepository(unittest.TestCase):
    @unittest.skipUnless(RUNTIME, "peer checkout not configured")
    def test_actual_fold_with_replays_use_events_without_mutation(self):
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
    async def test_real_parallel_orchestrator_reports_become_observations(self):
        from polymath import Agent
        from integrations.polymath_multiagent import run_polymath, synthesis_observation_bundle

        async def research(task):
            return [f"source located for {task}"]

        async def critique(task):
            return [f"counterexample requested for {task}"]

        synthesis = await run_polymath(
            [Agent("Scout", "research", research), Agent("Critic", "critique", critique)],
            "USE end-to-end integration",
        )
        bundle = synthesis_observation_bundle(
            synthesis,
            evidence_resolver=lambda report, finding, index: [f"test-evidence:{report.skill}:{index}"],
        )
        self.assertEqual(bundle["agents_count"], 2)
        self.assertEqual(bundle["report_count"], 2)
        self.assertEqual(len(bundle["observations"]), 2)
        self.assertTrue(all(o["epistemic_status"] == "OBSERVATION_ONLY"
                            for o in bundle["observations"]))
        self.assertTrue(all(o["evidence_refs"] for o in bundle["observations"]))


if __name__ == "__main__":
    unittest.main()
