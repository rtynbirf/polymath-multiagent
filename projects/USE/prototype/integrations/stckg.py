"""USE ↔ ST-CKG bridge. Claim→Step is non-injective. Lossy paths blocked by default."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

CLAIM_FIELDS = {
    "claim_id", "subject", "predicate", "object", "polarity", "modality",
    "confidence", "evidence_refs", "context_refs", "language", "temporal", "assumptions",
}
STEP_FIELDS = {"id", "assumptions"}


def export_full_claim(claim) -> dict:
    return {
        "bridge": "USE_TO_STCKG_FULL_CLAIM",
        "classification": "FIELD_PRESERVING_SERIALIZATION",
        "claim": asdict(claim),
        "field_count": len(asdict(claim)),
    }


def project_to_step(claim, *, allow_lossy: bool = False):
    if not allow_lossy:
        raise ValueError(
            "LOSSY_PROJECTION_BLOCKED: Claim→Step is non-injective; "
            "explicitly pass allow_lossy=True"
        )
    step = {
        "id": claim.claim_id,
        "assumptions": list(getattr(claim, "assumptions", []) or []),
    }
    meta = {
        "classification": "LOSSY_PROJECTION",
        "direction": "Claim→Step",
        "preserved_fields": sorted(step.keys()),
        "discarded_fields": sorted(CLAIM_FIELDS - {"claim_id"}),
        "mapping": {"claim_id": "id", "assumptions": "assumptions"},
        "injective": False,
    }
    return step, meta


def from_step_to_claim_stub(step: dict, *, allow_lossy: bool = False) -> dict:
    if not allow_lossy:
        raise ValueError(
            "LOSSY_PROJECTION_BLOCKED: Step→Claim is non-injective without "
            "full field recovery; pass allow_lossy=True"
        )
    return {
        "claim_id": step.get("id"),
        "assumptions": step.get("assumptions", []),
        "classification": "LOSSY_RECONSTRUCTION",
        "direction": "Step→Claim",
        "missing_fields": sorted(CLAIM_FIELDS - {"claim_id", "assumptions"}),
        "injective": False,
    }


def round_trip_claim(claim, *, allow_lossy: bool = False) -> dict:
    if not allow_lossy:
        raise ValueError(
            "LOSSY_PROJECTION_BLOCKED: round-trip requires allow_lossy=True "
            "because Claim→Step is non-injective"
        )
    original = asdict(claim)
    step, meta_fwd = project_to_step(claim, allow_lossy=True)
    stub = from_step_to_claim_stub(step, allow_lossy=True)
    recoverable = {"claim_id": step.get("id"), "assumptions": step.get("assumptions", [])}
    lost = {k: original.get(k) for k in CLAIM_FIELDS if k not in ("claim_id", "assumptions")}
    id_ok = recoverable["claim_id"] == original.get("claim_id")
    assumptions_ok = list(recoverable["assumptions"] or []) == list(original.get("assumptions") or [])
    return {
        "classification": "LOSSY_ROUND_TRIP",
        "injective": False,
        "forward": meta_fwd,
        "recoverable": recoverable,
        "lost_fields": sorted(lost.keys()),
        "id_preserved": id_ok,
        "assumptions_preserved": assumptions_ok,
        "full_equality": False,
        "recommendation": "Use export_full_claim for field-preserving transfer; "
        "Step projection only when consumer explicitly accepts loss.",
    }


def field_inventory() -> dict:
    return {
        "claim_fields": sorted(CLAIM_FIELDS),
        "step_fields": sorted(STEP_FIELDS),
        "claim_to_step_injective": False,
        "step_to_claim_injective": False,
        "preserving_export": "export_full_claim",
        "lossy_project": "project_to_step(allow_lossy=True)",
        "lossy_reconstruct": "from_step_to_claim_stub(allow_lossy=True)",
        "round_trip_report": "round_trip_claim(allow_lossy=True)",
    }
