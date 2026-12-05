import unittest

from integrations.stckg import (
    CLAIM_FIELDS, encode_claim, decode_claim, round_trip_claim, project_to_step,
)


class TestSTCKGClaimRoundTrip(unittest.TestCase):
    def setUp(self):
        self.claim = {
            "id": 19,
            "subject": {"tag": "leanDeclaration", "value": "P.theorem"},
            "predicate": "asserts",
            "context": "audit/context-7",
            "assumptions": [2, 5],
            "evidence": {
                "logicalSupport": "strong",
                "empiricalSupport": "moderate",
                "sourceReliability": "strong",
                "independence": "weak",
                "formalStatus": "verified",
                "conflictLevel": "none",
                "scope": "bounded",
                "fitForDerivation": True,
                "fitForTeaching": False,
                "fitForPrediction": False,
                "fitForEngineering": True,
            },
            "provenance": {"source": "repo/path", "revision": "commit-sha"},
            "formalization": "P.theorem",
            "state": "active",
            "epistemic": "supported",
        }

    def test_exact_ten_field_round_trip(self):
        result = round_trip_claim(self.claim)
        self.assertTrue(result["round_trip_equal"])
        self.assertEqual(result["claim"], self.claim)
        self.assertEqual(tuple(result["preserved_fields"]), CLAIM_FIELDS)
        self.assertEqual(result["lost_fields"], [])
        self.assertEqual(decode_claim(encode_claim(self.claim)), self.claim)

    def test_rejects_missing_or_extra_fields(self):
        missing = dict(self.claim)
        missing.pop("provenance")
        with self.assertRaises(ValueError):
            encode_claim(missing)
        extra = dict(self.claim, invented_field="not in source type")
        with self.assertRaises(ValueError):
            encode_claim(extra)

    def test_step_projection_requires_loss_consent(self):
        with self.assertRaises(ValueError):
            project_to_step(self.claim)
        step, report = project_to_step(self.claim, allow_lossy=True)
        self.assertEqual(step, {"conclusion": 19, "premises": [2, 5]})
        self.assertEqual(len(report["discarded_fields"]), 8)
        self.assertTrue(report["non_injective"])


if __name__ == "__main__":
    unittest.main()
