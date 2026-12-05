import unittest
import json
from functools import reduce

from use import USE, Claim, to_cloudevent, from_cloudevent
from use.graph import to_jsonld
from integrations.nemoy_svidetel import append_to_existing_ledger
from integrations.runtime_protocol import fold_use_history
from integrations.stckg import project_to_step, from_step_to_claim_stub
from integrations.polymath_multiagent import observations_from_synthesis, ingest_observations


class FakeReport:
    def __init__(self, agent, skill, findings, seconds=0.1):
        self.agent = agent
        self.skill = skill
        self.findings = findings
        self.seconds = seconds


class FakeSynthesis:
    def __init__(self, reports):
        self.reports = reports


class T(unittest.TestCase):
    def test_ingest_claim_delivery(self):
        u = USE()
        e = u.ingest({"raw": "x"}, "text/plain")
        u.assert_claim(Claim.make("a", "p", "b", evidence_refs=[e.evidence_id]))
        self.assertIn("b", u.deliver({"format": "text"})["content"])
        self.assertTrue(u.ledger.verify()[0])

    def test_conflicts(self):
        u = USE()
        e = u.ingest("x")
        u.assert_claim(Claim.make("x", "p", 1, evidence_refs=[e.evidence_id]))
        u.assert_claim(Claim.make("x", "p", 2, evidence_refs=[e.evidence_id]))
        self.assertEqual(len(u.conflicts()), 1)

    def test_revision_replay(self):
        u = USE()
        e = u.ingest("x")
        a = Claim.make("x", "p", "old", evidence_refs=[e.evidence_id])
        u.assert_claim(a)
        b = Claim.make("x", "p", "new", evidence_refs=[e.evidence_id])
        u.revise_claim(a.claim_id, b, "correction")
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state()["claims"][0]["object"], "new")
        self.assertIn(a.claim_id, v.superseded)

    def test_cloud_event(self):
        e = to_cloudevent("x", "urn:test", {"a": 1})
        self.assertEqual(from_cloudevent(e)["data"], {"a": 1})

    def test_cloud_event_rejects_bad(self):
        with self.assertRaises(ValueError):
            from_cloudevent({"specversion": "1.0"})

    def test_jsonld_links(self):
        u = USE()
        e = u.ingest("x")
        c = Claim.make("x", "p", "y", evidence_refs=[e.evidence_id])
        u.assert_claim(c)
        n = next(
            x
            for x in to_jsonld(u)["@graph"]
            if x["@id"] == f"urn:use:claim:{c.claim_id}"
        )
        self.assertEqual(
            n["prov:wasDerivedFrom"], [f"urn:use:evidence:{e.evidence_id}"]
        )

    def test_nemoy_adapter(self):
        got = []
        append_to_existing_ledger(
            {"claims": [], "evidence_count": 0, "conflicts": []},
            "r",
            "2026-12-05T00:00:00Z",
            got.append,
        )
        self.assertEqual(got[0]["finding_id"], "r")

    def test_runtime_fold_contract(self):
        events = [{"seq": 1, "kind": "evidence.ingested", "hash": "a"}]
        s = fold_use_history(
            events, lambda f, es, init: reduce(f, es, init)
        )
        self.assertEqual(s["counts"]["evidence.ingested"], 1)

    def test_stckg_lossy_guard(self):
        c = Claim.make("x", "p", "y")
        with self.assertRaises(ValueError):
            project_to_step(c)
        self.assertEqual(
            project_to_step(c, allow_lossy=True)[1]["classification"],
            "LOSSY_PROJECTION",
        )


class AdversarialQA(unittest.TestCase):
    """USE-008: golden + counterexample suite for semantic preservation."""

    def test_negation_preserved(self):
        u = USE()
        e = u.ingest("source text")
        pos = Claim.make("S", "P", "O", polarity=True, evidence_refs=[e.evidence_id])
        neg = Claim.make("S", "P", "O", polarity=False, evidence_refs=[e.evidence_id])
        u.assert_claim(pos)
        u.assert_claim(neg)
        conflicts = u.conflicts()
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["polarities"], [True, False])
        state = u.semantic_state()
        polarities = {c["claim_id"]: c["polarity"] for c in state["claims"]}
        self.assertTrue(polarities[pos.claim_id])
        self.assertFalse(polarities[neg.claim_id])

    def test_modality_not_collapsed(self):
        u = USE()
        e = u.ingest("modal source")
        a = Claim.make(
            "S", "P", "O", modality="possible", evidence_refs=[e.evidence_id]
        )
        b = Claim.make(
            "S", "P", "O", modality="necessary", evidence_refs=[e.evidence_id]
        )
        u.assert_claim(a)
        u.assert_claim(b)
        # same subject/predicate/object/polarity → no conflict by current rule,
        # but modalities must remain distinct
        mods = {c["claim_id"]: c["modality"] for c in u.semantic_state()["claims"]}
        self.assertEqual(mods[a.claim_id], "possible")
        self.assertEqual(mods[b.claim_id], "necessary")
        text = u.deliver({"format": "text"})["content"]
        self.assertIn("[possible]", text)
        self.assertIn("[necessary]", text)

    def test_ambiguity_two_objects_recorded(self):
        u = USE()
        e = u.ingest("ambiguous")
        u.assert_claim(Claim.make("X", "is", "A", evidence_refs=[e.evidence_id]))
        u.assert_claim(Claim.make("X", "is", "B", evidence_refs=[e.evidence_id]))
        self.assertEqual(len(u.conflicts()), 1)
        values = u.conflicts()[0]["values"]
        self.assertIn("A", values)
        self.assertIn("B", values)

    def test_contradiction_not_silently_resolved(self):
        u = USE()
        e = u.ingest("contradiction source")
        u.assert_claim(
            Claim.make("sky", "color", "blue", evidence_refs=[e.evidence_id])
        )
        u.assert_claim(
            Claim.make("sky", "color", "green", evidence_refs=[e.evidence_id])
        )
        state = u.semantic_state()
        self.assertEqual(len(state["claims"]), 2)
        self.assertEqual(state["conflicts"][0]["status"], "CONFLICT_UNRESOLVED")

    def test_revision_preserves_history(self):
        u = USE()
        e = u.ingest("rev")
        old = Claim.make("T", "status", "open", evidence_refs=[e.evidence_id])
        u.assert_claim(old)
        new = Claim.make("T", "status", "closed", evidence_refs=[e.evidence_id])
        u.revise_claim(old.claim_id, new, "resolved")
        events = u.export_events()
        kinds = [ev["kind"] for ev in events]
        self.assertIn("claim.superseded", kinds)
        replayed = USE.replay(events)
        self.assertIn(old.claim_id, replayed.superseded)
        active = [c["object"] for c in replayed.semantic_state()["claims"]]
        self.assertEqual(active, ["closed"])

    def test_partial_evidence_blocks_claim(self):
        u = USE()
        with self.assertRaises(ValueError) as cm:
            u.assert_claim(
                Claim.make("S", "P", "O", evidence_refs=["nonexistent-id"])
            )
        self.assertIn("unknown evidence refs", str(cm.exception))

    def test_observation_not_promoted(self):
        u = USE()
        synth = FakeSynthesis(
            [
                FakeReport("Scout", "research", ["finding-A", "finding-B"]),
                FakeReport("Critic", "critique", ["risk-X"]),
            ]
        )
        obs = observations_from_synthesis(synth)
        ingest_observations(u, obs)
        state = u.semantic_state()
        self.assertEqual(len(state["claims"]), 0)
        self.assertEqual(len(state["observations"]), 3)
        for o in state["observations"]:
            self.assertEqual(o["epistemic_status"], "OBSERVATION_ONLY")
            self.assertTrue(o["promotion_requires_evidence"])

    def test_omission_not_treated_as_absence(self):
        """Unknown/non-detected is not absent."""
        u = USE()
        e = u.ingest({"detected": ["A"], "status": "partial"})
        # no claim about B — should not invent "B is absent"
        state = u.semantic_state()
        subjects = [c["subject"] for c in state["claims"]]
        self.assertNotIn("B", subjects)
        self.assertEqual(state["evidence_count"], 1)

    def test_stckg_bidirectional_lossy_guards(self):
        c = Claim.make("x", "p", "y", assumptions=["a1"])
        with self.assertRaises(ValueError):
            project_to_step(c)
        step, meta = project_to_step(c, allow_lossy=True)
        self.assertEqual(meta["classification"], "LOSSY_PROJECTION")
        with self.assertRaises(ValueError):
            from_step_to_claim_stub(step)
        recon = from_step_to_claim_stub(step, allow_lossy=True)
        self.assertIn("subject", recon["missing_fields"])

    def test_ledger_tamper_detected(self):
        u = USE()
        e = u.ingest("tamper-test")
        u.assert_claim(Claim.make("S", "P", "O", evidence_refs=[e.evidence_id]))
        events = u.export_events()
        # mutate payload
        events[0]["data"]["payload"] = "TAMPERED"
        with self.assertRaises(ValueError) as cm:
            USE.replay(events)
        self.assertIn("invalid ledger", str(cm.exception))

    def test_context_distinction(self):
        u = USE()
        e = u.ingest("ctx")
        c1 = Claim.make(
            "S", "P", "O1", evidence_refs=[e.evidence_id], context_refs=["ctx-A"]
        )
        c2 = Claim.make(
            "S", "P", "O2", evidence_refs=[e.evidence_id], context_refs=["ctx-B"]
        )
        u.assert_claim(c1)
        u.assert_claim(c2)
        # different contexts → not a conflict under current rule
        self.assertEqual(len(u.conflicts()), 0)
        self.assertEqual(len(u.semantic_state()["claims"]), 2)


if __name__ == "__main__":
    unittest.main()


# ---- Production integrations (USE-002 / USE-003 / USE-004) ----

import os
import tempfile
from pathlib import Path

from integrations.nemoy_svidetel import (
    LocalWitnessLedger,
    connect_use_to_nemoy,
    finding_record,
)
from integrations.stckg import round_trip_claim, field_inventory, export_full_claim
from integrations.polymath_multiagent import (
    promote_observation_with_evidence,
    run_orchestrator_into_use_sync,
)


class ProductionNemoy(unittest.TestCase):
    """USE-002: real append + verify + tamper detection."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False)
        self.tmp.close()
        self.path = self.tmp.name

    def tearDown(self):
        Path(self.path).unlink(missing_ok=True)

    def test_append_and_verify_chain(self):
        u = USE()
        e = u.ingest({"src": "prod-test"})
        u.assert_claim(Claim.make("S", "P", "O", evidence_refs=[e.evidence_id]))
        state = u.semantic_state()
        result = connect_use_to_nemoy(
            state, "run-prod-1", "2026-12-05T12:00:00Z",
            ledger_path=self.path, prefer_real=False,
        )
        self.assertTrue(result["chain_ok"], result["chain_msg"])
        self.assertEqual(result["chain_n"], 1)
        self.assertEqual(result["appended"]["finding_id"], "run-prod-1")
        self.assertIn("USE_SEMANTIC_SNAPSHOT", result["appended"]["result_type"])

    def test_multi_append_chain(self):
        ledger = LocalWitnessLedger(self.path)
        for i in range(3):
            u = USE()
            e = u.ingest(f"payload-{i}")
            u.assert_claim(Claim.make("S", "seq", i, evidence_refs=[e.evidence_id]))
            ledger.append_use_snapshot(u.semantic_state(), f"run-{i}", "2026-12-05T12:00:00Z")
        ok, n, msg = ledger.verify()
        self.assertTrue(ok, msg)
        self.assertEqual(n, 3)

    def test_tamper_breaks_chain(self):
        ledger = LocalWitnessLedger(self.path)
        u = USE()
        e = u.ingest("x")
        u.assert_claim(Claim.make("S", "P", "O", evidence_refs=[e.evidence_id]))
        ledger.append_use_snapshot(u.semantic_state(), "run-t", "2026-12-05T12:00:00Z")
        # tamper
        with open(self.path, "r+", encoding="utf-8") as f:
            data = f.read()
            f.seek(0)
            f.write(data.replace("USE_SEMANTIC_SNAPSHOT", "TAMPERED_TYPE"))
            f.truncate()
        ok, n, msg = ledger.verify()
        # after tamper of content, prev_hash of subsequent would fail;
        # single record: prev_hash still matches anchor but content changed —
        # chain check is on prev_hash links; content integrity is via USE ledger.
        # For single record, prev_hash is still valid. Append second then tamper first.
        u2 = USE()
        e2 = u2.ingest("y")
        u2.assert_claim(Claim.make("S", "P", "Y", evidence_refs=[e2.evidence_id]))
        # rewrite clean
        Path(self.path).unlink()
        ledger = LocalWitnessLedger(self.path)
        ledger.append_use_snapshot(u.semantic_state(), "r1", "2026-12-05T12:00:00Z")
        ledger.append_use_snapshot(u2.semantic_state(), "r2", "2026-12-05T12:00:01Z")
        ok, _, _ = ledger.verify()
        self.assertTrue(ok)
        # corrupt first record body (breaks hash chain for second)
        records = ledger.read()
        records[0]["finding_id"] = "CORRUPTED"
        with open(self.path, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=False, separators=(",", ":")) + "\n")
        ok, n, msg = ledger.verify()
        self.assertFalse(ok)
        self.assertIn("mismatch", msg)


class ProductionSTCKG(unittest.TestCase):
    """USE-004: bidirectional field accounting."""

    def test_round_trip_report(self):
        c = Claim.make(
            "sky", "color", "blue",
            polarity=True, modality="asserted", confidence=0.9,
            assumptions=["daylight"], language="en",
        )
        report = round_trip_claim(c, allow_lossy=True)
        self.assertFalse(report["injective"])
        self.assertTrue(report["id_preserved"])
        self.assertTrue(report["assumptions_preserved"])
        self.assertIn("subject", report["lost_fields"])
        self.assertIn("predicate", report["lost_fields"])
        self.assertFalse(report["full_equality"])

    def test_full_export_preserves_all(self):
        c = Claim.make("a", "b", "c", confidence=0.5, assumptions=["x"])
        full = export_full_claim(c)
        self.assertEqual(full["classification"], "FIELD_PRESERVING_SERIALIZATION")
        self.assertEqual(full["claim"]["subject"], "a")
        self.assertEqual(full["claim"]["assumptions"], ["x"])

    def test_field_inventory(self):
        inv = field_inventory()
        self.assertFalse(inv["claim_to_step_injective"])
        self.assertIn("subject", inv["claim_fields"])


class ProductionOrchestrator(unittest.TestCase):
    """USE-003: live polymath orchestrator → observations, no silent promotion."""

    def test_live_orchestrator_observations_only(self):
        # Import from repo polymath package
        import sys
        repo_root = Path(__file__).resolve().parents[3]  # projects/USE/prototype/tests → repo
        # parents: tests=0, prototype=1, USE=2, projects=3, root=4
        repo_root = Path(__file__).resolve().parents[4]
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from polymath.agent import Agent
        from polymath.orchestrator import PolymathOrchestrator

        async def research(task):
            return [f"research:{task}", "context-gathered"]

        async def critique(task):
            return [f"risk-for:{task}"]

        orch = PolymathOrchestrator([
            Agent("Scout", "research", research),
            Agent("Sophist", "critique", critique),
        ])
        u = USE()
        summary = run_orchestrator_into_use_sync(u, orch, "build USE production")
        self.assertEqual(summary["agents"], 2)
        self.assertEqual(summary["observations_recorded"], 3)
        self.assertEqual(summary["claims_after"], 0)
        self.assertEqual(summary["epistemic_status"], "OBSERVATION_ONLY")
        state = u.semantic_state()
        self.assertEqual(len(state["observations"]), 3)
        self.assertEqual(len(state["claims"]), 0)

    def test_promotion_requires_evidence(self):
        u = USE()
        u.add_observation({
            "observation_id": "Scout:research:0",
            "content": "finding",
            "epistemic_status": "OBSERVATION_ONLY",
            "promotion_requires_evidence": True,
        })
        with self.assertRaises(ValueError):
            promote_observation_with_evidence(
                u, "Scout:research:0",
                subject="S", predicate="P", object="O",
                evidence_refs=["no-such-evidence"],
            )
        e = u.ingest("source")
        claim = promote_observation_with_evidence(
            u, "Scout:research:0",
            subject="S", predicate="P", object="O",
            evidence_refs=[e.evidence_id],
        )
        self.assertEqual(len(u.semantic_state()["claims"]), 1)
        self.assertEqual(claim.subject, "S")


class ProductionE2E(unittest.TestCase):
    """End-to-end: source → USE → nemoy ledger → orchestrator observations → delivery."""

    def test_source_to_receiver_through_runtime(self):
        import sys
        repo_root = Path(__file__).resolve().parents[4]
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from polymath.agent import Agent
        from polymath.orchestrator import PolymathOrchestrator

        u = USE()
        # 1. source intake
        e = u.ingest(
            {"text": "The sky appears blue at noon"},
            media_type="application/json",
            source_ref="urn:sensor:sky-1",
        )
        # 2. claim with evidence
        u.assert_claim(Claim.make(
            "sky", "color", "blue",
            evidence_refs=[e.evidence_id],
            modality="asserted",
            confidence=0.85,
        ))
        # 3. conflicting observation path via orchestrator
        async def research(task):
            return ["sky may be cyan near horizon"]

        async def critique(task):
            return ["sensor calibration uncertain"]

        orch = PolymathOrchestrator([
            Agent("Scout", "research", research),
            Agent("Sophist", "critique", critique),
        ])
        summary = run_orchestrator_into_use_sync(u, orch, "verify sky color")
        self.assertEqual(summary["claims_after"], 1)  # still only evidence-backed claim

        # 4. nemoy witness snapshot
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as tf:
            path = tf.name
        try:
            result = connect_use_to_nemoy(
                u.semantic_state(), "e2e-run", "2026-12-05T12:55:00Z",
                ledger_path=path, prefer_real=False,
            )
            self.assertTrue(result["chain_ok"], result["chain_msg"])
        finally:
            Path(path).unlink(missing_ok=True)

        # 5. delivery to two receivers
        j = u.deliver({"format": "json"})
        t = u.deliver({"format": "text"})
        self.assertEqual(j["format"], "application/json")
        self.assertIn("blue", t["content"])
        self.assertEqual(len(j["semantic_state"]["observations"]), 2)
        self.assertEqual(len(j["semantic_state"]["claims"]), 1)

        # 6. replay integrity
        replayed = USE.replay(u.export_events())
        self.assertTrue(replayed.ledger.verify()[0])
        self.assertEqual(len(replayed.semantic_state()["claims"]), 1)
        self.assertEqual(len(replayed.semantic_state()["observations"]), 2)
