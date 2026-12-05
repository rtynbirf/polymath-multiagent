"""USE-021 follow-up: interpretation divergences reach every projection.

Invariants (not output order): divergences are reported separately from
conflicts, both claims stay active, and no receiver drops them silently.
"""
import unittest

from use import USE
from use.core import Claim
from use.receivers import CloudEventsReceiver, JsonReceiver, MarkdownReceiver, deliver_all


def _runtime_with_divergence():
    u = USE()
    ev = u.ingest({"text": "src"}, "application/json")
    u.assert_claim(Claim.make("door", "is", "open", evidence_refs=[ev.evidence_id], modality="asserted"))
    u.assert_claim(Claim.make("door", "is", "open", evidence_refs=[ev.evidence_id], modality="speculative"))
    return u


class DivergenceProjection(unittest.TestCase):
    def test_semantic_state_carries_divergences_not_conflicts(self):
        st = _runtime_with_divergence().semantic_state()
        self.assertEqual(st["conflicts"], [])
        self.assertEqual(len(st["interpretation_divergences"]), 1)
        self.assertEqual(len(st["claims"]), 2)  # nothing collapsed

    def test_every_receiver_surfaces_divergence(self):
        st = _runtime_with_divergence().semantic_state()
        outs = {o["receiver"]: o for o in deliver_all(st)}
        self.assertEqual(outs[JsonReceiver.name]["divergence_count"], 1)
        self.assertEqual(outs[JsonReceiver.name]["conflict_count"], 0)
        self.assertEqual(outs[MarkdownReceiver.name]["divergence_count"], 1)
        self.assertIn("Interpretation divergences", outs[MarkdownReceiver.name]["body"])
        self.assertNotIn("Unresolved Conflicts", outs[MarkdownReceiver.name]["body"])
        wire = outs[CloudEventsReceiver.name]["body"]["data"]
        self.assertEqual(len(wire["interpretation_divergences"]), 1)

    def test_text_delivery_reports_divergence(self):
        out = _runtime_with_divergence().deliver({"format": "text"})
        self.assertEqual(len(out["interpretation_divergences"]), 1)
        self.assertEqual(out["conflicts"], [])

    def test_replay_reproduces_divergences(self):
        u = _runtime_with_divergence()
        v = USE.replay(u.export_events())
        self.assertEqual(v.semantic_state()["interpretation_divergences"],
                         u.semantic_state()["interpretation_divergences"])

    def test_no_divergence_when_content_differs_by_context(self):
        u = USE()
        ev = u.ingest({"text": "src"}, "application/json")
        u.assert_claim(Claim.make("door", "is", "open", evidence_refs=[ev.evidence_id], context_refs=["a"]))
        u.assert_claim(Claim.make("door", "is", "open", evidence_refs=[ev.evidence_id],
                                  context_refs=["b"], modality="speculative"))
        self.assertEqual(u.semantic_state()["interpretation_divergences"], [])


if __name__ == "__main__":
    unittest.main()
