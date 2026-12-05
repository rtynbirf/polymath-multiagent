CONTEXT = {
    "use": "https://w3id.org/use/vocab#",
    "prov": "http://www.w3.org/ns/prov#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}


def _claim_node(claim: dict, claim_id: str) -> dict:
    """JSON-LD projection with an explicit slot for every USE Claim field."""
    evidence_refs = claim.get("evidence_refs") or []
    return {
        "@id": f"urn:use:claim:{claim_id}",
        "@type": "use:Claim",
        "use:claimId": claim_id,
        "use:subject": claim.get("subject"),
        "use:predicate": claim.get("predicate"),
        "use:object": claim.get("object"),
        "use:polarity": claim.get("polarity", True),
        "use:modality": claim.get("modality", "asserted"),
        "use:confidence": claim.get("confidence"),
        "use:evidenceRefs": evidence_refs,
        "prov:wasDerivedFrom": [f"urn:use:evidence:{ref}" for ref in evidence_refs],
        "use:contextRefs": claim.get("context_refs") or [],
        "use:language": claim.get("language"),
        "use:temporal": claim.get("temporal"),
        "use:assumptions": claim.get("assumptions") or [],
    }


def to_jsonld(runtime) -> dict:
    graph = []
    for evidence in runtime.evidence.values():
        graph.append({
            "@id": f"urn:use:evidence:{evidence.evidence_id}",
            "@type": "prov:Entity",
            "use:mediaType": evidence.media_type,
            "use:sourceRef": evidence.source_ref,
            "use:contentHash": evidence.content_hash,
            "use:payload": evidence.payload,
            "prov:generatedAtTime": evidence.observed_at,
        })
    for claim_id, claim in runtime.claims.items():
        if claim_id not in runtime.superseded:
            graph.append(_claim_node({
                "subject": claim.subject,
                "predicate": claim.predicate,
                "object": claim.object,
                "polarity": claim.polarity,
                "modality": claim.modality,
                "confidence": claim.confidence,
                "evidence_refs": claim.evidence_refs,
                "context_refs": claim.context_refs,
                "language": claim.language,
                "temporal": claim.temporal,
                "assumptions": claim.assumptions,
            }, claim_id))
    return {
        "@context": CONTEXT,
        "@graph": graph,
        "use:projectionOfLedgerHead": (
            runtime.ledger.events[-1]["hash"] if runtime.ledger.events else None
        ),
    }
