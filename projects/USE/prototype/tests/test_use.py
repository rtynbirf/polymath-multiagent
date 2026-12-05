import unittest
from functools import reduce

from integrations.nemoy_svidetel import append_to_existing_ledger
from integrations.polymath_multiagent import ingest_observations, observations_from_synthesis
from integrations.runtime_protocol import fold_use_history
from integrations.stckg import from_step_to_claim_stub, project_to_step
from use import USE, Claim, from_cloudevent, to_cloudevent
from use.graph import to_jsonld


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
