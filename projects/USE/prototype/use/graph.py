CONTEXT={'use':'https://w3id.org/use/vocab#','prov':'http://www.w3.org/ns/prov#','xsd':'http://www.w3.org/2001/XMLSchema#'}
def to_jsonld(runtime):
    g=[]
    for e in runtime.evidence.values():g.append({'@id':f'urn:use:evidence:{e.evidence_id}','@type':'prov:Entity','use:mediaType':e.media_type,'use:sourceRef':e.source_ref,'use:contentHash':e.content_hash,'use:payload':e.payload,'prov:generatedAtTime':e.observed_at})
    for cid,c in runtime.claims.items():
        if cid in runtime.superseded:continue
        g.append({'@id':f'urn:use:claim:{cid}','@type':'use:Claim','use:subject':c.subject,'use:predicate':c.predicate,'use:object':c.object,'use:polarity':c.polarity,'use:modality':c.modality,'use:confidence':c.confidence,'prov:wasDerivedFrom':[f'urn:use:evidence:{r}' for r in (c.evidence_refs or [])]})
    return {'@context':CONTEXT,'@graph':g,'use:projectionOfLedgerHead':runtime.ledger.events[-1]['hash'] if runtime.ledger.events else None}
