"""USE <-> ST-CKG bidirectional bridge (USE-004).

Mirror target: `rtynbirf/polymath-stckg-core` `RequestProject/STCKG/Claim.lean`
at head ``b09e50f`` (RELEASE-0.2 GATE 7R, all bridges verified). The Lean
`Claim` carries ten fields:

    id : ℕ, subject : ClaimSubject, predicate : String, context : String,
    assumptions : List ℕ, evidence : EvidenceProfile, provenance : Provenance,
    formalization : Option String, state : ClaimState, epistemic : EpistemicStatus

Known upstream facts this bridge must respect (docs/BRIDGE_STATUS.md, GATE 7R):
  * `Claim.toStep : Step := ⟨c.id, c.assumptions⟩` is NOT injective
    (theorem `toStep_not_injective`): claims differing outside id/assumptions
    collapse to the same Step. USE therefore blocks Step projection by default.
  * Claims are not correspondences; lifecycle state, epistemic status and
    formal status are independent dimensions that must not collapse.

Honesty rules of this bridge:
  * Every field movement is accounted: EXACT | TRANSFORMED (declared rule) |
    DEFAULT_FILL (declared default) | SIDECAR_ONLY (no counterpart; preserved
    in the sidecar, never dropped) | REGISTRY (uuid<->ℕ through IdRegistry).
  * uuid -> ℕ without an IdRegistry raises. Hashing uuids to ints is forbidden:
    it fabricates injectivity that does not exist.
  * from_stckg_claim without the sidecar refuses silent defaulting: it returns
    a partial reconstruction plus the explicit list of fields it cannot
    restore, and roundtrip() counts that as a loss.
"""

from __future__ import annotations

from dataclasses import asdict

# USE claim fields (use.core.Claim)
USE_FIELDS = [
    "claim_id", "subject", "predicate", "object", "polarity", "modality",
    "confidence", "evidence_refs", "context_refs", "language",
]
# ST-CKG Claim fields (RequestProject/STCKG/Claim.lean @ b09e50f)
STCKG_FIELDS = [
    "id", "subject", "predicate", "context", "assumptions", "evidence",
    "provenance", "formalization", "state", "epistemic",
]
# Fields the Lean Claim has no slot for: preserved in sidecar, never dropped.
USE_FIELDS_WITHOUT_TARGET = ["object", "polarity", "confidence", "language"]

# Declared modality -> epistemic mapping. Non-asserted modalities are NOT
# coerced to 'supported': they degrade to 'unknown' with the original value
# preserved in the sidecar.
MODALITY_TO_EPISTEMIC = {"asserted": "supported"}


class IdRegistry:
    """Injective uuid <-> ℕ registry. The only sanctioned way to map ids."""

    def __init__(self):
        self._to_int: dict[str, int] = {}
        self._to_uuid: dict[int, str] = {}

    def register(self, claim_id: str) -> int:
        if claim_id in self._to_int:
            return self._to_int[claim_id]
        n = len(self._to_int)
        self._to_int[claim_id] = n
        self._to_uuid[n] = claim_id
        return n

    def to_int(self, claim_id: str) -> int:
        if claim_id not in self._to_int:
            raise ValueError(f"UNREGISTERED_ID: {claim_id!r} — register it first; no silent uuid->ℕ mapping")
        return self._to_int[claim_id]

    def to_uuid(self, n: int) -> str:
        if n not in self._to_uuid:
            raise ValueError(f"UNKNOWN_NUMERIC_ID: {n} — no claim maps to it")
        return self._to_uuid[n]


def _account(records, field, direction, cls, note=""):
    records.append({"field": field, "direction": direction, "class": cls, "note": note})


def export_full_claim(claim):
    """Field-preserving serialization of a USE claim (existing contract)."""
    return {"bridge": "USE_TO_STCKG_FULL_CLAIM", "classification": "FIELD_PRESERVING_SERIALIZATION", "claim": asdict(claim)}


def to_stckg_claim(claim, registry: IdRegistry | None = None):
    """USE Claim -> (stckg_claim dict, sidecar, accounting).

    The stckg_claim mirrors the Lean Claim structure; anything the Lean
    structure cannot hold travels in the sidecar. Nothing is dropped.
    """
    acc: list[dict] = []
    if registry is None:
        raise ValueError("REGISTRY_REQUIRED: uuid->ℕ id mapping needs an IdRegistry; hashing uuids is forbidden")
    stckg_id = registry.to_int(claim.claim_id)
    _account(acc, "claim_id->id", "USE->STCKG", "REGISTRY", f"{claim.claim_id} -> {stckg_id}")

    subject = {"variant": "referentSubject", "ref": claim.subject}
    _account(acc, "subject", "USE->STCKG", "TRANSFORMED", "free string wrapped as referentSubject variant (declared choice)")

    if not claim.context_refs:
        context, ctx_cls, ctx_note = "", "DEFAULT_FILL", "no context_refs -> empty context string"
    elif len(claim.context_refs) == 1:
        context, ctx_cls, ctx_note = claim.context_refs[0], "TRANSFORMED", "single ref unwrapped to String"
    else:
        context, ctx_cls, ctx_note = " || ".join(claim.context_refs), "TRANSFORMED", "multiple refs joined; original kept in sidecar"
    _account(acc, "context_refs->context", "USE->STCKG", ctx_cls, ctx_note)

    epistemic = MODALITY_TO_EPISTEMIC.get(claim.modality or "", "unknown")
    _account(acc, "modality->epistemic", "USE->STCKG", "TRANSFORMED",
             f"{claim.modality!r} -> {epistemic!r} per declared MODALITY_TO_EPISTEMIC")

    _account(acc, "predicate", "USE->STCKG", "EXACT")
    _account(acc, "evidence_refs->evidence", "USE->STCKG", "TRANSFORMED",
             "scope=';'-joined refs; formalStatus/conflictLevel declared defaults 'unknown'/'absent'")
    _account(acc, "provenance", "USE->STCKG", "DEFAULT_FILL",
             "source/author/timestamp are bridge defaults; claim_id carried in derivation")
    for f in ("assumptions", "formalization", "state"):
        _account(acc, f, "USE->STCKG", "DEFAULT_FILL", "no USE counterpart; declared default")
    for f in USE_FIELDS_WITHOUT_TARGET:
        _account(acc, f, "USE->STCKG", "SIDECAR_ONLY", "Lean Claim has no slot; preserved in sidecar")

    stckg = {
        "id": stckg_id,
        "subject": subject,
        "predicate": claim.predicate,
        "context": context,
        "assumptions": [],  # USE claims reference evidence, not other claims
        "evidence": {
            "scope": ";".join(claim.evidence_refs or []),
            "formalStatus": "unknown",
            "conflictLevel": "absent",
        },
        "provenance": {
            "source": "USE",
            "author": "use-bridge",
            "timestamp": 0,  # ℕ; 0 = not tracked here
            "derivation": [f"use-claim-id:{claim.claim_id}"],
        },
        "formalization": None,
        "state": "active",
        "epistemic": epistemic,
    }
    sidecar = {
        "claim_id": claim.claim_id,
        "object": claim.object,
        "polarity": claim.polarity,
        "modality": claim.modality,
        "confidence": claim.confidence,
        "evidence_refs": claim.evidence_refs,
        "context_refs": claim.context_refs,
        "language": claim.language,
    }
    return stckg, sidecar, acc


# USE fields that only travel in the sidecar (the Lean structure cannot hold
# them and there is no declared transform): required for exact reconstruction.
SIDECAR_ONLY_FIELDS = ["object", "polarity", "modality", "confidence", "evidence_refs", "context_refs", "language"]


def from_stckg_claim(record, registry: IdRegistry | None = None, sidecar: dict | None = None):
    """ST-CKG Claim mirror -> (USE Claim | None, sidecar_out, accounting, partial).

    With the full sidecar, reconstruction is exact. Without it, no field is
    silently invented: the returned claim is None and `partial` lists exactly
    which USE fields could not be restored. predicate and subject are
    recovered from the record itself (EXACT and variant-unwrap respectively).
    """
    acc: list[dict] = []
    if registry is None:
        raise ValueError("REGISTRY_REQUIRED: ℕ->uuid id mapping needs an IdRegistry")
    claim_id = registry.to_uuid(record["id"])
    _account(acc, "id->claim_id", "STCKG->USE", "REGISTRY", f"{record['id']} -> {claim_id}")

    missing = [f for f in SIDECAR_ONLY_FIELDS if sidecar is None or f not in sidecar]
    subject = record.get("subject")
    if isinstance(subject, dict) and "ref" in subject:
        subject = subject["ref"]
        _account(acc, "subject", "STCKG->USE", "TRANSFORMED", "unwrap referentSubject variant ref")
    else:
        subject = (sidecar or {}).get("subject")
        if subject is None:
            missing.append("subject")
    if record.get("predicate") is None:
        missing.append("predicate")
    if missing:
        _account(acc, ",".join(missing), "STCKG->USE", "SIDECAR_ONLY", "sidecar absent: cannot restore without silent defaults")
        return None, dict(sidecar or {}), acc, {"partial": True, "missing_fields": sorted(set(missing))}

    _account(acc, "predicate", "STCKG->USE", "EXACT")
    for f in ("assumptions", "evidence", "provenance", "formalization", "state", "epistemic", "context"):
        _account(acc, f, "STCKG->USE", "SIDECAR_ONLY", "no USE home beyond sidecar; preserved, not dropped")

    from use import Claim  # local import: bridge is used from tests with cwd on sys.path

    claim = Claim(
        claim_id=claim_id,
        subject=subject,
        predicate=record["predicate"],
        object=sidecar["object"],
        polarity=sidecar["polarity"],
        modality=sidecar["modality"],
        confidence=sidecar["confidence"],
        evidence_refs=sidecar["evidence_refs"],
        context_refs=sidecar["context_refs"],
        language=sidecar["language"],
    )
    sidecar_out = {
        "assumptions": record.get("assumptions", []),
        "evidence": record.get("evidence"),
        "provenance": record.get("provenance"),
        "formalization": record.get("formalization"),
        "state": record.get("state"),
        "epistemic": record.get("epistemic"),
        "context_string": record.get("context"),
    }
    return claim, sidecar_out, acc, {"partial": False, "missing_fields": []}


def roundtrip(claim, registry: IdRegistry | None = None):
    """Full USE -> ST-CKG -> USE round trip with field-by-field accounting."""
    if registry is None:
        registry = IdRegistry()
        registry.register(claim.claim_id)
    stckg, sidecar, acc = to_stckg_claim(claim, registry)
    back, sc_out, acc2, partial = from_stckg_claim(stckg, registry, sidecar)
    ok = (back is not None) and (not partial["partial"]) and asdict(back) == asdict(claim)
    if back is not None:
        diffs = [f for f in USE_FIELDS if getattr(back, f) != getattr(claim, f)]
        ok = ok and not diffs
        for f in diffs:
            _account(acc2, f, "ROUNDTRIP", "MISMATCH", f"{getattr(claim, f)!r} -> {getattr(back, f)!r}")
    else:
        diffs = partial["missing_fields"]
    return {"ok": ok, "accounting": acc + acc2, "diffs": diffs,
            "stckg_sidecar_out": sc_out, "partial": partial}


def project_to_step(claim, *, allow_lossy=False, registry: IdRegistry | None = None):
    """Claim -> Step mirror of upstream `Claim.toStep = ⟨c.id, c.assumptions⟩`.

    Upstream proves this projection is non-injective (toStep_not_injective,
    GATE 7R), so USE blocks it by default and, when explicitly allowed,
    reports the exact discarded fields instead of a vague 'all fields'.
    """
    if not allow_lossy:
        raise ValueError("LOSSY_PROJECTION_BLOCKED: Claim→Step is non-injective; explicitly pass allow_lossy=True")
    if registry is not None:
        step_id = registry.to_int(claim.claim_id)
        id_note = "ℕ via IdRegistry"
    else:
        step_id = claim.claim_id
        id_note = "raw uuid string: type-divergent from Lean ℕ id (declared, not silent)"
    discarded = sorted(set(USE_FIELDS) - {"claim_id"})
    step = {"id": step_id, "assumptions": []}
    report = {
        "classification": "LOSSY_PROJECTION",
        "upstream_theorem": "toStep_not_injective (RequestProject/STCKG/Claim.lean, GATE 7R)",
        "kept_fields": ["claim_id->id", "assumptions"],
        "discarded_fields": discarded,
        "id_note": id_note,
        "discarded_count": len(discarded),
    }
    return step, report


def step_collision(claim_a, claim_b, registry: IdRegistry | None = None):
    """Executable counterexample mirroring upstream `toStep_not_injective`."""
    sa, _ = project_to_step(claim_a, allow_lossy=True, registry=registry)
    sb, _ = project_to_step(claim_b, allow_lossy=True, registry=registry)
    return {
        "collision": sa == sb,
        "steps": [sa, sb],
        "mirrors": "toStep_not_injective (RequestProject/STCKG/Claim.lean, GATE 7R)",
        "distinct_claims": asdict(claim_a) != asdict(claim_b),
    }
