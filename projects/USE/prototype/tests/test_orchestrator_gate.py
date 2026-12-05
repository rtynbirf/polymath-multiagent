"""USE-003 — real orchestrator + evidence gate.

Runs the ACTUAL polymath-multiagent orchestrator from this repository
(polymath/orchestrator.py at repo root), converts its Synthesis into
observations, and proves that claim promotion without evidence is impossible.
"""

from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))  # repo root: real polymath package

from polymath.agent import Agent  # noqa: E402
from polymath.orchestrator import DuplicateSkillError, PolymathOrchestrator  # noqa: E402

from use import USE, Claim  # noqa: E402
from use.graph import to_jsonld  # noqa: E402
from integrations.polymath_multiagent import (  # noqa: E402
    evidence_gate,
    observations_from_synthesis,
    promote_observation,
)


def act_research(task: str):
    async def _act(_task):
        return (
            f"research: corpus intake for '{task}' yields hashable evidence payloads",
            "research: language of the source is a parameter, not the foundation",
        )
    return _act


def act_archaeology(task: str):
    async def _act(_task):
        return (f"archaeology: ledger heads and prior checkpoints inspected for '{task}'",)
    return _act


def test_task() -> PolymathOrchestrator:
    return PolymathOrchestrator([
        Agent("Скаут", "research", act_research("USE gate")),
        Agent("Копатель", "repository-archaeology", act_archaeology("USE gate")),
    ])


class RealOrchestratorRun(unittest.TestCase):
    def test_parallel_run_produces_promotable_observations(self):
        orch = test_task()
        synthesis = asyncio.run(orch.solve("USE: verify evidence gate end-to-end"))
        self.assertEqual(synthesis.agents_count, 2)
        self.assertTrue(synthesis.findings)
        self.assertTrue(synthesis.seconds >= 0)

        obs = observations_from_synthesis(synthesis)
        self.assertEqual(
            len(obs),
            sum(len(r.findings) for r in synthesis.reports),
            "every agent finding must surface as exactly one observation",
        )
        for o in obs:
            self.assertEqual(o["epistemic_status"], "OBSERVATION_ONLY")
            self.assertTrue(o["promotion_requires_evidence"])
            self.assertTrue(o["task"])

        runtime = USE()
        for o in obs:
            ev, claim = promote_observation(runtime, o)
            self.assertEqual(ev.source_ref, f"agent:{o['agent']}:{o['skill']}")
            self.assertEqual(claim.evidence_refs, [ev.evidence_id])
            self.assertIsNone(claim.confidence)  # agent authority is not confidence

        self.assertEqual(len(runtime.evidence), len(obs))
        self.assertEqual(len(runtime.claims), len(obs))
        self.assertTrue(runtime.ledger.verify()[0])

        # every claim node in JSON-LD carries real evidence links
        graph = to_jsonld(runtime)["@graph"]
        claim_nodes = [n for n in graph if n["@type"] == "use:Claim"]
        self.assertEqual(len(claim_nodes), len(obs))
        for n in claim_nodes:
            self.assertTrue(n["prov:wasDerivedFrom"])

    def test_promotion_blocked_without_evidence(self):
        runtime = USE()
        forged = Claim.make("agent:x", "finding:y", "unbacked assertion", evidence_refs=["does-not-exist"])
        with self.assertRaises(ValueError):
            runtime.assert_claim(forged)  # core gate: unknown evidence refs
        self.assertFalse(runtime.claims)

    def test_gate_denies_promotion_bypass(self):
        orch = test_task()
        synthesis = asyncio.run(orch.solve("USE: bypass attempt"))
        obs = observations_from_synthesis(synthesis)[0]
        bypassed = dict(obs, evidence_refs=["fabricated-evidence-id"])
        verdict = evidence_gate(USE(), bypassed)
        self.assertFalse(verdict["allowed"])
        self.assertIn("bypass", verdict["reason"])

    def test_gate_denies_empty_and_foreign_kinds(self):
        runtime = USE()
        empty = {"kind": "agent.finding", "agent": "a", "skill": "s", "content": "   "}
        self.assertFalse(evidence_gate(runtime, empty)["allowed"])
        foreign = {"kind": "claim.asserted", "claim": {"subject": "x"}}
        self.assertFalse(evidence_gate(runtime, foreign)["allowed"])
        ok = {"kind": "agent.finding", "agent": "a", "skill": "s", "content": "real finding"}
        self.assertTrue(evidence_gate(runtime, ok)["allowed"])

    def test_unique_skill_contract_still_enforced(self):
        with self.assertRaises(DuplicateSkillError):
            PolymathOrchestrator([
                Agent("A", "research", act_research("t")),
                Agent("B", "research", act_research("t")),
            ])


if __name__ == "__main__":
    unittest.main()
