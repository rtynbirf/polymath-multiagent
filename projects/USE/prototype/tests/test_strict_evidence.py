"""USE-024: strict_evidence is opt-in; default behaviour is unchanged."""
import unittest

from use import USE
from use.core import Claim


class StrictEvidence(unittest.TestCase):
    def test_default_accepts_claim_without_evidence(self):
        u = USE()
        u.assert_claim(Claim.make("a", "is", "b"))
        self.assertEqual(len(u.semantic_state()["claims"]), 1)

    def test_strict_rejects_claim_without_evidence(self):
        u = USE(strict_evidence=True)
        with self.assertRaises(ValueError):
            u.assert_claim(Claim.make("a", "is", "b"))
        self.assertEqual(u.semantic_state()["claims"], [])

    def test_strict_accepts_claim_with_evidence(self):
        u = USE(strict_evidence=True)
        ev = u.ingest({"t": 1}, "application/json")
        u.assert_claim(Claim.make("a", "is", "b", evidence_refs=[ev.evidence_id]))
        self.assertEqual(len(u.semantic_state()["claims"]), 1)

    def test_replay_of_legacy_ledger_is_not_revalidated(self):
        legacy = USE()
        legacy.assert_claim(Claim.make("a", "is", "b"))
        self.assertEqual(len(USE.replay(legacy.export_events()).semantic_state()["claims"]), 1)


if __name__ == "__main__":
    unittest.main()
