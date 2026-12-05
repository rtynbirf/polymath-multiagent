"""USE-008 — adversarial QA suite.

Golden and counterexample suite against the USE core: negation, modality,
ambiguity, contradiction, temporal alignment, context, omissions, revisions,
partial streaming. Where the suite exposes a WEAKNESS of the current core it
asserts the weakness explicitly (documented behavior), so gaps stay visible
instead of being normalized away — findings feed the STATUS "known gaps".
"""

from __future__ import annotations

import unittest

from use import USE, Claim, from_cloudevent, to_cloudevent
from use.graph import to_jsonld


def seeded(*claim_specs, polarity=True, modality="asserted", context_refs=None, evidence_count=1):
    u = USE()
    evs = [u.ingest({"k": i}, "application/json", source_ref=f"src://{i}") for i in range(evidence_count)]
    for (s, p, o) in claim_specs:
        u.assert_claim(Claim.make(s, p, o, polarity=polarity, modality=modality,
                                  evidence_refs=[e.evidence_id for e in evs], context_refs=context_refs))
    return u


class Negation(unittest.TestCase):
    def test_negated_claim_conflicts_with_asserted(self):
        u = seeded(("x", "p", "v"))
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", "v", polarity=False, evidence_refs=[e.evidence_id]))
        conf = u.conflicts()
        self.assertEqual(len(conf), 1)
        self.assertEqual(conf[0]["status"], "CONFLICT_UNRESOLVED")

    def test_negation_survives_delivery_and_replay(self):
        u = seeded(("x", "p", "v"))
        e = next(iter(u.evidence.values()))
        neg = Claim.make("x", "p", "v", polarity=False, evidence_refs=[e.evidence_id])
        u.assert_claim(neg)
        delivered = u.deliver({"format": "json"})
        claims = delivered["semantic_state"]["claims"]
        self.assertEqual(len(claims), 2)  # both sides of the contradiction delivered
        self.assertTrue(any(c["polarity"] is False for c in claims))
        v = USE.replay(u.export_events())
        self.assertEqual(v.conflicts(), u.conflicts())


class Modality(unittest.TestCase):
    def test_modality_is_preserved_not_normalized(self):
        u = seeded(("x", "p", "v"), modality="speculative")
        v = USE.replay(u.export_events())
        self.assertEqual(next(iter(v.claims.values())).modality, "speculative")

    def test_modality_divergence_is_reported_separately(self):
        u = seeded(("x", "p", "v"), modality="asserted")
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", "v", modality="speculative", evidence_refs=[e.evidence_id]))
        self.assertEqual(u.conflicts(), [])
        divergences = u.interpretation_divergences()
        self.assertEqual(len(divergences), 1)
        self.assertEqual(divergences[0]["status"], "INTERPRETATION_DIVERGENCE")
        self.assertEqual(set(divergences[0]["modalities"]), {"asserted", "speculative"})
        self.assertEqual({c.modality for c in u.claims.values()}, {"asserted", "speculative"})

    def test_temporally_distinct_claims_are_not_conflicts(self):
        u = seeded(("x", "p", "before"), modality="asserted")
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", "after", temporal="2030-01-01",
                                 evidence_refs=[e.evidence_id]))
        self.assertEqual(u.conflicts(), [])


class Ambiguity(unittest.TestCase):
    def test_same_triple_different_context_is_no_conflict(self):
        u = seeded(("x", "p", "v"), context_refs=["ctx-A"])
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", "OTHER", evidence_refs=[e.evidence_id], context_refs=["ctx-B"]))
        self.assertEqual(u.conflicts(), [])  # context-sensitive readings coexist

    def test_context_refs_survive_replay(self):
        u = seeded(("x", "p", "v"), context_refs=["ctx-A", "ctx-B"])
        v = USE.replay(u.export_events())
        self.assertEqual(next(iter(v.claims.values())).context_refs, ["ctx-A", "ctx-B"])

    def test_same_triple_same_context_is_conflict(self):
        u = seeded(("x", "p", "v"), context_refs=["ctx-A"])
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", "OTHER", evidence_refs=[e.evidence_id], context_refs=["ctx-A"]))
        self.assertEqual(len(u.conflicts()), 1)


class Contradiction(unittest.TestCase):
    def test_text_delivery_reports_conflicts_and_keeps_both_claims(self):
        u = seeded(("x", "p", 1))
        e = next(iter(u.evidence.values()))
        u.assert_claim(Claim.make("x", "p", 2, evidence_refs=[e.evidence_id]))
        out = u.deliver({"format": "text"})
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertEqual(out["content"].count("p —"), 2)  # neither side erased

    def test_conflicting_claims_have_distinct_provenance_in_jsonld(self):
        u = USE()
        ev0 = u.ingest({"k": 0}, source_ref="src://a")
        ev1 = u.ingest({"k": 1}, source_ref="src://b")
        u.assert_claim(Claim.make("x", "p", 1, evidence_refs=[ev0.evidence_id]))
        u.assert_claim(Claim.make("x", "p", 2, evidence_refs=[ev1.evidence_id]))
        graph = to_jsonld(u)["@graph"]
        derived = [n["prov:wasDerivedFrom"] for n in graph if n["@type"] == "use:Claim"]
        self.assertEqual(derived[0], [f"urn:use:evidence:{ev0.evidence_id}"])
        self.assertEqual(derived[1], [f"urn:use:evidence:{ev1.evidence_id}"])
        self.assertNotEqual(derived[0], derived[1])  # conflicting claims keep distinct evidence


class TemporalAlignment(unittest.TestCase):
    def test_observed_at_recorded_and_replayed(self):
        u = USE()
        e = u.ingest("payload")
        self.assertTrue(e.observed_at.endswith("Z"))
        v = USE.replay(u.export_events())
        self.assertEqual(next(iter(v.evidence.values())).observed_at, e.observed_at)

    def test_ledger_order_is_append_only_under_revision(self):
        u = seeded(("x", "p", "old"))
        e = next(iter(u.evidence.values()))
        c1 = next(iter(u.claims.values()))
        u.revise_claim(c1.claim_id, Claim.make("x", "p", "new", evidence_refs=[e.evidence_id]), "correction")
        kinds = [ev["kind"] for ev in u.export_events()]
        # Core 0.2.x: revision is ONE append-only claim.superseded event carrying
        # the replacement inline (no half-written two-event revision window).
        self.assertEqual(kinds, ["evidence.ingested", "claim.asserted", "claim.superseded"])
        sup = u.export_events()[2]["data"]
        self.assertEqual(sup["claim_id"], c1.claim_id)
        self.assertEqual(sup["replacement"]["object"], "new")
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state()["claims"][0]["object"], "new")
        self.assertIn(c1.claim_id, v.superseded)


class Omissions(unittest.TestCase):
    def test_unknown_evidence_ref_rejected(self):
        u = USE()
        with self.assertRaises(ValueError):
            u.assert_claim(Claim.make("x", "p", "v", evidence_refs=["ghost"]))

    def test_evidence_less_assertion_is_explicitly_allowed_but_marked(self):
        """WEAKNESS (documented): core accepts claims with evidence_refs=[].
        They are delivered with empty evidence links — receivers can detect
        them, the JSON-LD projection shows an empty prov:wasDerivedFrom, and
        nothing fabricates support for them."""
        u = USE()
        u.assert_claim(Claim.make("x", "p", "v"))
        c = next(iter(u.claims.values()))
        self.assertIn(c.evidence_refs, (None, []))  # no fabricated support
        node = next(n for n in to_jsonld(u)["@graph"] if n["@type"] == "use:Claim")
        self.assertEqual(node["prov:wasDerivedFrom"], [])
        st = u.semantic_state()
        self.assertTrue(all("evidence_refs" in cl for cl in st["claims"]))

    def test_empty_payload_ingest_still_hashed(self):
        u = USE()
        e = u.ingest("")
        self.assertEqual(len(e.content_hash), 64)  # 'unknown' payload still anchored


class Revisions(unittest.TestCase):
    def test_revision_chain_full_replay(self):
        u = seeded(("x", "p", "v1"))
        e = next(iter(u.evidence.values()))
        c1 = next(iter(u.claims.values()))
        c2 = Claim.make("x", "p", "v2", evidence_refs=[e.evidence_id])
        u.revise_claim(c1.claim_id, c2, "r1")
        c3 = Claim.make("x", "p", "v3", evidence_refs=[e.evidence_id])
        u.revise_claim(c2.claim_id, c3, "r2")
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state()["claims"][0]["object"], "v3")
        self.assertEqual(sorted(v.superseded), sorted([c1.claim_id, c2.claim_id]))

    def test_replay_rejects_tampered_event_data(self):
        u = seeded(("x", "p", "v1"))
        events = u.export_events()
        events[1]["data"]["object"] = "TAMPERED"
        with self.assertRaises(ValueError):
            USE.replay(events)

    def test_replay_rejects_chain_join_without_genesis(self):
        """A partial stream starting mid-chain (genesis missing) is rejected:
        its first event references a previous hash the verifier cannot see."""
        u = seeded(("x", "p", "v1"), ("y", "q", "v2"))
        events = u.export_events()
        self.assertGreaterEqual(len(events), 3)
        with self.assertRaises(ValueError):
            USE.replay(events[1:])


class PartialStreaming(unittest.TestCase):
    def test_fold_prefix_consistency(self):
        u = seeded(("x", "p", "v1"), ("y", "q", "v2"))
        events = u.export_events()

        def fold(es):
            s = {"counts": {}}
            for e in es:
                k = e["kind"]
                s["counts"][k] = s["counts"].get(k, 0) + 1
            return s

        total = fold(events)
        self.assertEqual(total["counts"]["claim.asserted"], 2)
        for cut in range(len(events) + 1):
            prefix = fold(events[:cut])
            self.assertTrue(
                all(prefix["counts"].get(k, 0) <= n for k, n in total["counts"].items()),
                f"prefix at {cut} overcounts",
            )

    def test_valid_prefix_replays_to_prefix_state(self):
        u = seeded(("x", "p", "v1"), ("y", "q", "v2"))
        events = u.export_events()
        prefix = USE.replay(events[:2])  # evidence + first claim only
        self.assertEqual(len(prefix.claims), 1)
        self.assertTrue(prefix.ledger.verify()[0])
        self.assertNotEqual(prefix.semantic_state()["ledger_head"], u.semantic_state()["ledger_head"])


class CloudEventsRobustness(unittest.TestCase):
    def test_unicode_nested_data_roundtrip(self):
        data = {"текст": "значение", "nested": {"list": [1, "два", {"x": None}]}}
        ev = to_cloudevent("use.evidence.ingested", "urn:use:test", data, subject="тема-7")
        out = from_cloudevent(ev)
        self.assertEqual(out["data"], data)
        self.assertEqual(out["subject"], "тема-7")

    def test_rejects_missing_and_wrong_specversion(self):
        with self.assertRaises(ValueError):
            from_cloudevent({"id": "1", "source": "s", "type": "t"})
        with self.assertRaises(ValueError):
            from_cloudevent({"specversion": "0.3", "id": "1", "source": "s", "type": "t"})


if __name__ == "__main__":
    unittest.main()
