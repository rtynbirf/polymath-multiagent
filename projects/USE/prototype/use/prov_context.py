"""USE-032: versioned JSON-LD @context, formalized against W3C PROV-O.

This module formalizes the JSON-LD @context emitted by the USE projections
(use.graph.to_jsonld and use.receivers.JsonLdReceiver) against the W3C PROV-O
provenance ontology (https://www.w3.org/ns/prov#). Every PROV-O term used by
the projections gets its canonical absolute IRI, and every "use:" vocabulary
term is given an explicit definition under https://w3id.org/use/vocab#.

The change is strictly additive: the previous minimal three-prefix context is
preserved verbatim below as MINIMAL_CONTEXT (historical reference) and is a
strict subset of the enriched PROV_O_CONTEXT -- every prefix binding keeps
exactly the same IRI and only new term definitions are added, so consumers
resolving "use:*", "prov:*" and "xsd:*" through the prefix bindings expand to
identical absolute IRIs and no existing consumer can break. No node shapes
change: use/graph.py keeps emitting the same keys per claim/evidence node and
receivers.py keeps working through its existing `from use.graph import
CONTEXT` import.

CONTEXT_VERSION identifies the enriched context itself
("use.jsonld-context/1"), independent of USE vocabulary or PROV-O versions.

Datatype verification (each decision checked against use/core.py, the source
of the runtime values):
  * use:polarity -> xsd:boolean. Claim.polarity is `bool = True`.
  * use:confidence -> xsd:double. Claim.confidence is `float | None = None`;
    None serializes to JSON null, which JSON-LD expansion drops, so the @type
    only ever applies to real float values.
  * prov:generatedAtTime -> xsd:dateTime. Evidence.observed_at is declared
    `str | None` and Evidence.make() fills it with
    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) -- an ISO 8601 UTC
    timestamp whose lexical form is a valid xsd:dateTime. It is NOT a float
    epoch value, so xsd:dateTime is declared honestly; this decision is pinned
    by tests/test_prov_context.py so a future runtime type change fails loudly.
All remaining terms are deliberately left untyped ("@id" only):
  * use:object and use:payload accept arbitrary JSON values (str/int/dict/...),
    so no single xsd type would be honest;
  * the ref/assumption slots (use:evidenceRefs, use:contextRefs,
    use:assumptions) and the receiver diagnostics (use:conflicts,
    use:interpretationDivergences) hold JSON arrays whose element types vary;
  * plain string slots (use:claimId, use:subject, use:predicate, use:modality,
    use:language, use:temporal, use:mediaType, use:sourceRef, use:contentHash,
    use:projectionOfLedgerHead, use:ledgerHead) already expand to RDF plain
    literals (implicitly xsd:string), so an explicit @type adds no information.
"""

CONTEXT_VERSION = "use.jsonld-context/1"

# Historical reference: the exact minimal @context emitted before USE-032
# (previously inlined at the top of use/graph.py). Kept byte-identical for
# provenance and for the superset regression test.
MINIMAL_CONTEXT = {
    "use": "https://w3id.org/use/vocab#",
    "prov": "http://www.w3.org/ns/prov#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
}

PROV_O_CONTEXT = {
    **MINIMAL_CONTEXT,
    # PROV-O terms (canonical W3C provenance ontology IRIs).
    "prov:Entity": {"@id": "http://www.w3.org/ns/prov#Entity"},
    "prov:wasDerivedFrom": {"@id": "http://www.w3.org/ns/prov#wasDerivedFrom"},
    # Evidence.observed_at is an ISO 8601 UTC string, not an epoch float
    # (core.py Evidence.make), so xsd:dateTime matches the runtime value type.
    "prov:generatedAtTime": {
        "@id": "http://www.w3.org/ns/prov#generatedAtTime",
        "@type": "xsd:dateTime",
    },
    # use: vocabulary terms (https://w3id.org/use/vocab#).
    "use:claimId": {"@id": "https://w3id.org/use/vocab#claimId"},
    "use:subject": {"@id": "https://w3id.org/use/vocab#subject"},
    "use:predicate": {"@id": "https://w3id.org/use/vocab#predicate"},
    "use:object": {"@id": "https://w3id.org/use/vocab#object"},
    # Claim.polarity is bool (core.py) -> xsd:boolean.
    "use:polarity": {"@id": "https://w3id.org/use/vocab#polarity", "@type": "xsd:boolean"},
    "use:modality": {"@id": "https://w3id.org/use/vocab#modality"},
    # Claim.confidence is float | None (core.py) -> xsd:double.
    "use:confidence": {"@id": "https://w3id.org/use/vocab#confidence", "@type": "xsd:double"},
    "use:evidenceRefs": {"@id": "https://w3id.org/use/vocab#evidenceRefs"},
    "use:contextRefs": {"@id": "https://w3id.org/use/vocab#contextRefs"},
    "use:language": {"@id": "https://w3id.org/use/vocab#language"},
    "use:temporal": {"@id": "https://w3id.org/use/vocab#temporal"},
    "use:assumptions": {"@id": "https://w3id.org/use/vocab#assumptions"},
    "use:mediaType": {"@id": "https://w3id.org/use/vocab#mediaType"},
    "use:sourceRef": {"@id": "https://w3id.org/use/vocab#sourceRef"},
    "use:contentHash": {"@id": "https://w3id.org/use/vocab#contentHash"},
    "use:payload": {"@id": "https://w3id.org/use/vocab#payload"},
    "use:projectionOfLedgerHead": {
        "@id": "https://w3id.org/use/vocab#projectionOfLedgerHead"
    },
    # Top-level JsonLdReceiver diagnostics (use/receivers.py).
    "use:conflicts": {"@id": "https://w3id.org/use/vocab#conflicts"},
    "use:interpretationDivergences": {
        "@id": "https://w3id.org/use/vocab#interpretationDivergences"
    },
    "use:ledgerHead": {"@id": "https://w3id.org/use/vocab#ledgerHead"},
}
