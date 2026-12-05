"""USE-004 — bidirectional ST-CKG bridge: field-by-field accounting, round trip,
and the executable non-injectivity counterexample (mirrors GATE 7R)."""

from __future__ import annotations

import unittest
from dataclasses import asdict

from integrations.stckg import (
    CLAIM_FIELDS,
    USE_FIELDS,
    IdRegistry,
    decode_claim,
    encode_claim,
    from_stckg_claim,
    project_to_step,
    round_trip_claim,
    roundtrip,
    step_collision,
    to_stckg_claim,
)
from use import Claim


def rich_claim() -> Claim:
    return Claim(
        claim_id="11111111-2222-3333-4444-555555555555",
        subject="датчик-7",
        predicate="измеряет",
        object={"value": 41.5, "unit": "°C", "raw": " reading #2 "},
        polarity=False,
        modality="speculative",
        confidence=0.72,
        evidence_refs=["ev-1", "ev-2"],
        context_refs=["ctx-a", "ctx-b"],
        language="ru",
        temporal="2026-12-05T12:00:00Z",
        assumptions=["a1", "a2"],
    )


class ToStckgAccounting(unittest.TestCase):
    def test_registry_required_no_silent_uuid_mapping(self):
        with self.assertRaises(ValueError):
            to_stckg_claim(rich_claim(), None)

    def test_unregistered_id_rejected(self):
        reg = IdRegistry()
        with self.assertRaises(ValueError):
            to_stckg_claim(rich_claim(), reg)  # never registered

    def test_every_use_field_accounted(self):
        reg = IdRegistry()
        reg.register(rich_claim().claim_id)
        stckg, _sidecar, acc = to_stckg_claim(rich_claim(), reg)
        for f in USE_FIELDS:
            self.assertTrue(
                any(f in a["field"] for a in acc),
                f"field {f} moved without accounting entry",
            )
        # Lean structure mirror holds exactly ten fields
        self.assertEqual(len(stckg), 10)
        self.assertEqual(
            sorted(stckg),
            sorted(["id", "subject", "predicate", "context", "assumptions",
                    "evidence", "provenance", "formalization", "state", "epistemic"]),
        )

    def test_no_target_fields_land_in_sidecar(self):
        reg = IdRegistry(); reg.register(rich_claim().claim_id)
        stckg, sidecar, _ = to_stckg_claim(rich_claim(), reg)
        for f in ("object", "polarity", "confidence", "language", "modality", "context_refs", "evidence_refs", "temporal", "assumptions"):
            self.assertIn(f, sidecar)
        self.assertEqual(sidecar["object"]["value"], 41.5)
        self.assertEqual(sidecar["polarity"], False)
        self.assertEqual(sidecar["assumptions"], ["a1", "a2"])
        self.assertEqual(sidecar["temporal"], "2026-12-05T12:00:00Z")
        self.assertEqual(stckg["epistemic"], "unknown")  # 'speculative' not coerced to 'supported'
        self.assertEqual(stckg["context"], "ctx-a || ctx-b")

    def test_asserted_modality_maps_declared(self):
        c = rich_claim()
        c = Claim(**{**asdict(c), "modality": "asserted"})
        reg = IdRegistry(); reg.register(c.claim_id)
        stckg, _, _ = to_stckg_claim(c, reg)
        self.assertEqual(stckg["epistemic"], "supported")


class FromStckgReconstruction(unittest.TestCase):
    def test_no_sidecar_never_silently_defaults(self):
        reg = IdRegistry(); reg.register(rich_claim().claim_id)
        stckg, _, _ = to_stckg_claim(rich_claim(), reg)
        claim, _, _, partial = from_stckg_claim(stckg, reg, sidecar=None)
        self.assertIsNone(claim)
        self.assertTrue(partial["partial"])
        # subject/predicate are recoverable from the record itself;
        # everything else refuses silent defaults (incl. 0.2.x temporal/assumptions):
        self.assertEqual(
            sorted(partial["missing_fields"]),
            sorted(["object", "polarity", "modality", "confidence", "evidence_refs", "context_refs", "language", "temporal", "assumptions"]),
        )

    def test_unknown_numeric_id_rejected(self):
        reg = IdRegistry()
        with self.assertRaises(ValueError):
            from_stckg_claim({"id": 999, "predicate": "p"}, reg, sidecar={f: None for f in USE_FIELDS if f != "claim_id"})


class RoundTrip(unittest.TestCase):
    def test_full_roundtrip_exact_every_field(self):
        rep = roundtrip(rich_claim())
        self.assertTrue(rep["ok"], rep["diffs"])
        self.assertEqual(rep["diffs"], [])
        for cls in ("REGISTRY", "TRANSFORMED", "DEFAULT_FILL", "SIDECAR_ONLY"):
            self.assertTrue(any(a["class"] == cls for a in rep["accounting"]), cls)

    def test_roundtrip_minimal_claim(self):
        c = Claim.make("s", "p", None)  # object None, no evidence, no context
        rep = roundtrip(c)
        self.assertTrue(rep["ok"], rep["diffs"])

    def test_roundtrip_unicode_and_nested(self):
        c = Claim.make("тема", "предикат", {"вложенный": {"список": [1, 2, {"х": "значение"}]}}, language="ru")
        rep = roundtrip(c)
        self.assertTrue(rep["ok"], rep["diffs"])


class StepProjection(unittest.TestCase):
    def test_lossy_path_blocked_by_default(self):
        with self.assertRaises(ValueError):
            project_to_step(rich_claim())

    def test_loss_report_enumerates_exact_discards(self):
        step, report = project_to_step(rich_claim(), allow_lossy=True)
        self.assertEqual(report["classification"], "LOSSY_PROJECTION")
        self.assertEqual(report["discarded_fields"], sorted(set(USE_FIELDS) - {"claim_id"}))
        self.assertEqual(report["discarded_count"], len(USE_FIELDS) - 1)
        self.assertEqual(step["assumptions"], ["a1", "a2"])  # assumptions kept in Step (Lean List ℕ; string refs declared)
        self.assertEqual(step["id"], "11111111-2222-3333-4444-555555555555")
        self.assertIn("type-divergent", report["id_note"])

    def test_step_id_via_registry(self):
        reg = IdRegistry()
        n = reg.register(rich_claim().claim_id)
        step, report = project_to_step(rich_claim(), allow_lossy=True, registry=reg)
        self.assertEqual(step["id"], n)
        self.assertIn("IdRegistry", report["id_note"])

    def test_non_injectivity_counterexample_g7r(self):
        """Mirror of upstream toStep_not_injective: claims differing only in
        predicate collapse to one Step."""
        base = asdict(rich_claim())
        a = Claim(**base)
        b = Claim(**{**base, "predicate": "совсем другой предикат"})
        self.assertNotEqual(asdict(a), asdict(b))
        reg = IdRegistry()
        for c in (a, b):
            reg.register(c.claim_id)
        res = step_collision(a, b, reg)
        self.assertTrue(res["collision"])
        self.assertTrue(res["distinct_claims"])
        self.assertIn("GATE 7R", res["mirrors"])

    def test_export_full_claim_is_field_preserving(self):
        full = __import__("integrations.stckg", fromlist=["export_full_claim"]).export_full_claim(rich_claim())
        self.assertEqual(full["classification"], "FIELD_PRESERVING_SERIALIZATION")
        self.assertEqual(sorted(full["claim"]), sorted(USE_FIELDS))


if __name__ == "__main__":
    unittest.main()


# --- peer-CI envelope suite (PR #9 line, preserved verbatim) ---

class TestSTCKGClaimRoundTrip(unittest.TestCase):
    def setUp(self):
        self.claim = {
            "id": 19,
            "subject": {"tag": "leanDeclaration", "value": "P.theorem"},
            "predicate": "asserts",
            "context": "audit/context-7",
            "assumptions": [2, 5],
            "evidence": {
                "logicalSupport": "strong", "empiricalSupport": "moderate",
                "sourceReliability": "strong", "independence": "weak",
                "formalStatus": "verified", "conflictLevel": "none",
                "scope": "bounded", "fitForDerivation": True,
                "fitForTeaching": False, "fitForPrediction": False,
                "fitForEngineering": True,
            },
            "provenance": {"source": "repo/path", "revision": "commit-sha"},
            "formalization": "P.theorem", "state": "active", "epistemic": "supported",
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
