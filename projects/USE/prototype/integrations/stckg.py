"""Field-preserving JSON bridge for the formal ST-CKG Claim structure."""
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
    """Encode all ten Lean Claim fields without projecting or normalizing them."""
    return {"format": ENVELOPE_FORMAT, "version": ENVELOPE_VERSION,
            "source_type": "Polymath.STCKG.Claim", "field_order": list(CLAIM_FIELDS),
            "fields": _mapping(claim)}

def decode_claim(envelope: dict) -> dict:
    """Decode the tagged envelope; reject unknown versions and missing fields."""
    if envelope.get("format") != ENVELOPE_FORMAT:
        raise ValueError("unsupported ST-CKG envelope format")
    if envelope.get("version") != ENVELOPE_VERSION:
        raise ValueError("unsupported ST-CKG envelope version")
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
    """Return an exact structural round-trip result and equality witness."""
    original = _mapping(claim)
    decoded = decode_claim(encode_claim(original))
    return {"claim": decoded, "round_trip_equal": decoded == original,
            "preserved_fields": list(CLAIM_FIELDS), "lost_fields": []}

def project_to_step(claim: Any, *, allow_lossy: bool = False):
    """Project to Lean ProofGraph.Step only with explicit acceptance of loss."""
    fields = _mapping(claim)
    lost = [key for key in CLAIM_FIELDS if key not in ("id", "assumptions")]
    report = {"classification": "LOSSY_PROJECTION",
              "source_type": "Polymath.STCKG.Claim",
              "target_type": "Polymath.ProofGraph.Step",
              "preserved_fields": ["id", "assumptions"], "discarded_fields": lost,
              "non_injective": True, "proof_reference": "STCKG/Claim.lean: toStep_not_injective"}
    if not allow_lossy:
        raise ValueError(f"LOSSY_PROJECTION_BLOCKED: {report}")
    return {"conclusion": fields["id"], "premises": fields["assumptions"]}, report
