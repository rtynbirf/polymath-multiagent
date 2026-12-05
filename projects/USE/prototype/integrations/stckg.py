from dataclasses import asdict


def export_full_claim(claim):
    return {
        "bridge": "USE_TO_STCKG_FULL_CLAIM",
        "classification": "FIELD_PRESERVING_SERIALIZATION",
        "claim": asdict(claim),
    }


def project_to_step(claim, *, allow_lossy=False):
    if not allow_lossy:
        raise ValueError(
            "LOSSY_PROJECTION_BLOCKED: Claim→Step is non-injective; "
            "explicitly pass allow_lossy=True"
        )
    return (
        {"id": claim.claim_id, "assumptions": getattr(claim, "assumptions", [])},
        {
            "classification": "LOSSY_PROJECTION",
            "discarded_fields": "all fields not represented by id/assumptions",
        },
    )


def from_step_to_claim_stub(step, *, allow_lossy=False):
    """Reverse direction stub. Full bidirectional round-trip is USE-004."""
    if not allow_lossy:
        raise ValueError(
            "LOSSY_PROJECTION_BLOCKED: Step→Claim is non-injective without "
            "full field recovery; pass allow_lossy=True"
        )
    return {
        "claim_id": step.get("id"),
        "assumptions": step.get("assumptions", []),
        "classification": "LOSSY_RECONSTRUCTION",
        "missing_fields": [
            "subject",
            "predicate",
            "object",
            "polarity",
            "modality",
            "confidence",
            "evidence_refs",
            "context_refs",
            "language",
            "temporal",
        ],
    }
