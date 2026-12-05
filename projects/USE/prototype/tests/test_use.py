import unittest
from functools import reduce

from use import USE, Claim, to_cloudevent, from_cloudevent
from use.graph import to_jsonld
from integrations.nemoy_svidetel import append_to_existing_ledger
from integrations.runtime_protocol import fold_use_history
from integrations.stckg import project_to_step, round_trip_claim, encode_claim, decode_claim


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
        node = next(x for x in to_jsonld(u)["@graph"] if x["@id"] == f"urn:use:claim:{c.claim_id}")
        self.assertEqual(node["prov:wasDerivedFrom"], [f"urn:use:evidence:{e.evidence_id}"])

    def test_nemoy_legacy_injected_writer(self):
        got = []
        append_to_existing_ledger(
            {"claims": [], "evidence_count": 0, "conflicts": []},
            "r", "2026-12-05T00:00:00Z", got.append,
        )
        self.assertEqual(got[0]["finding_id"], "r")

    def test_runtime_fold_contract_with_test_double(self):
        events = [{"seq": 1, "kind": "evidence.ingested", "hash": "a"}]
        state = fold_use_history(events, lambda f, es, init: reduce(f, es, init))
        self.assertEqual(state["counts"]["evidence.ingested"], 1)

    def test_stckg_lossy_guard_and_report(self):
        claim = {
            "id": 7, "subject": {"tag": "leanDeclaration", "value": "x"},
            "predicate": "P", "context": "ctx", "assumptions": [1, 2],
            "evidence": {"formalStatus": "verified", "scope": "s"},
            "provenance": {"source": "repo", "revision": "abc"},
            "formalization": "theorem_x", "state": "active", "epistemic": "supported",
        }
        with self.assertRaises(ValueError):
            project_to_step(claim)
        step, loss = project_to_step(claim, allow_lossy=True)
        self.assertEqual(step, {"conclusion": 7, "premises": [1, 2]})
        self.assertEqual(loss["classification"], "LOSSY_PROJECTION")
        self.assertEqual(len(loss["discarded_fields"]), 8)

    def test_stckg_all_ten_fields_round_trip(self):
        claim = {
            "id": 7, "subject": {"tag": "leanDeclaration", "value": "x"},
            "predicate": "P", "context": "ctx", "assumptions": [1, 2],
            "evidence": {"formalStatus": "verified", "scope": "s"},
            "provenance": {"source": "repo", "revision": "abc"},
            "formalization": "theorem_x", "state": "active", "epistemic": "supported",
        }
        result = round_trip_claim(claim)
        self.assertTrue(result["round_trip_equal"])
        self.assertEqual(result["claim"], claim)
        self.assertEqual(result["lost_fields"], [])
        self.assertEqual(decode_claim(encode_claim(claim)), claim)

    def test_stckg_rejects_missing_field(self):
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            encode_claim({"id": 1})


if __name__ == "__main__":
    unittest.main()
