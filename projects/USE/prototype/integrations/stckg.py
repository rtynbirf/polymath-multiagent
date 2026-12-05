"""ST-CKG Claim field-preserving envelope plus explicit lossy Step projections."""
from __future__ import annotations
from dataclasses import asdict, is_dataclass
from typing import Any

CLAIM_FIELDS = ("id", "subject", "predicate", "context", "assumptions", "evidence",
                "provenance", "formalization", "state", "epistemic")
ENVELOPE_FORMAT = "application/vnd.stckg.claim+json"
ENVELOPE_VERSION = 1

def _mapping(claim: Any) -> dict:
    value = asdict(claim) if is_dataclass(claim) else dict(claim)
    missing = [key for key in CLAIM_FIELDS if key not in value]
    extra = [key for key in value if key not in CLAIM_FIELDS]
    if missing or extra:
        raise ValueError(f"STCKG Claim shape mismatch: missing={missing}, extra={extra}")
    return value

def encode_claim(claim: Any) -> dict:
    """Encode all ten Lean Claim fields without projection or normalization."""
    return {"format": ENVELOPE_FORMAT, "version": ENVELOPE_VERSION,
            "source_type": "Polymath.STCKG.Claim", "field_order": list(CLAIM_FIELDS),
            "fields": _mapping(claim)}

def decode_claim(envelope: dict) -> dict:
    """Decode the tagged envelope; reject unknown versions and missing fields."""
    if envelope.get("format") != ENVELOPE_FORMAT or envelope.get("version") != ENVELOPE_VERSION:
        raise ValueError("unsupported ST-CKG envelope format/version")
    if tuple(envelope.get("field_order", ())) != CLAIM_FIELDS:
        raise ValueError("ST-CKG field-order contract mismatch")
    fields = envelope.get("fields")
    if not isinstance(fields, dict):
        raise ValueError("ST-CKG fields must be an object")
    missing = [key for key in CLAIM_FIELDS if key not in fields]
    extra = [key for key in fields if key not in CLAIM_FIELDS]
    if missing or extra:
        raise ValueError(f"ST-CKG field mismatch: missing={missing}, extra={extra}")
    return {key: fields[key] for key in CLAIM_FIELDS}

def round_trip_claim(claim: Any) -> dict:
    original = _mapping(claim)
    decoded = decode_claim(encode_claim(original))
    return {"claim": decoded, "round_trip_equal": decoded == original,
            "preserved_fields": list(CLAIM_FIELDS), "lost_fields": []}

def export_full_claim(claim):
    """Compatibility helper for existing USE Claim dataclasses."""
    return {"bridge": "USE_TO_STCKG_FULL_CLAIM",
            "classification": "FIELD_PRESERVING_SERIALIZATION", "claim": asdict(claim)}

def project_to_step(claim, *, allow_lossy=False):
    """Project either a USE Claim or a full ST-CKG Claim; never silently drop fields."""
    if hasattr(claim, "claim_id"):
        if not allow_lossy:
            raise ValueError("LOSSY_PROJECTION_BLOCKED: Claim→Step is non-injective; explicitly pass allow_lossy=True")
        return ({"id": claim.claim_id, "assumptions": getattr(claim, "assumptions", [])},
                {"classification": "LOSSY_PROJECTION",
                 "discarded_fields": ["subject", "predicate", "object", "polarity", "modality",
                                      "confidence", "evidence_refs", "context_refs", "language", "temporal"]})
    fields = _mapping(claim)
    lost = [key for key in CLAIM_FIELDS if key not in ("id", "assumptions")]
    report = {"classification": "LOSSY_PROJECTION", "source_type": "Polymath.STCKG.Claim",
              "target_type": "Polymath.ProofGraph.Step", "preserved_fields": ["id", "assumptions"],
              "discarded_fields": lost, "non_injective": True,
              "proof_reference": "STCKG/Claim.lean: toStep_not_injective"}
    if not allow_lossy:
        raise ValueError(f"LOSSY_PROJECTION_BLOCKED: {report}")
    return {"conclusion": fields["id"], "premises": fields["assumptions"]}, report

def from_step_to_claim_stub(step, *, allow_lossy=False):
    """Reverse-direction lossy stub retained from 0.1.4; not a full reconstruction."""
    if not allow_lossy:
        raise ValueError("LOSSY_PROJECTION_BLOCKED: Step→Claim is non-injective; pass allow_lossy=True")
    return {"claim_id": step.get("id"), "assumptions": step.get("assumptions", []),
            "classification": "LOSSY_RECONSTRUCTION",
            "missing_fields": ["subject", "predicate", "context", "evidence", "provenance",
                               "formalization", "state", "epistemic"]}
