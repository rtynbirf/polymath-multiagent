"""USE-004 — bidirectional ST-CKG bridge: field-by-field accounting, round trip,
and the executable non-injectivity counterexample (mirrors GATE 7R)."""

from __future__ import annotations

import unittest
from dataclasses import asdict

from use import Claim
from integrations.stckg import (
    USE_FIELDS,
    IdRegistry,
    from_stckg_claim,
    project_to_step,
    roundtrip,
    step_collision,
    to_stckg_claim,
)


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
        stckg, sidecar, acc = to_stckg_claim(rich_claim(), reg)
        moved = {a["field"].split("->")[0].split(",")[0] for a in acc}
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
        for f in ("object", "polarity", "confidence", "language", "modality", "context_refs", "evidence_refs"):
            self.assertIn(f, sidecar)
        self.assertEqual(sidecar["object"]["value"], 41.5)
        self.assertEqual(sidecar["polarity"], False)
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
        claim, _, acc, partial = from_stckg_claim(stckg, reg, sidecar=None)
        self.assertIsNone(claim)
        self.assertTrue(partial["partial"])
        # subject/predicate are recoverable from the record itself;
        # everything else refuses silent defaults:
        self.assertEqual(
            sorted(partial["missing_fields"]),
            sorted(["object", "polarity", "modality", "confidence", "evidence_refs", "context_refs", "language"]),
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
        self.assertEqual(step["assumptions"], [])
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
