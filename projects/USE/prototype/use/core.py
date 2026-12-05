from __future__ import annotations
import hashlib, json, time, uuid
from dataclasses import dataclass, asdict
from typing import Any

def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def digest(x): return hashlib.sha256(canonical(x)).hexdigest()
@dataclass
class Claim:
    claim_id:str; subject:str; predicate:str; object:Any; polarity:bool=True; modality:str='asserted'; confidence:float|None=None; evidence_refs:list[str]|None=None; context_refs:list[str]|None=None; language:str|None=None
    @classmethod
    def make(cls,subject,predicate,object,**kw): return cls(str(uuid.uuid4()),subject,predicate,object,**kw)
@dataclass
class Evidence:
    evidence_id:str; media_type:str; payload:Any; source_ref:str|None=None; observed_at:str|None=None; content_hash:str|None=None
    @classmethod
    def make(cls,payload,media_type='application/json',source_ref=None):
        now=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()); return cls(str(uuid.uuid4()),media_type,payload,source_ref,now,digest(payload))
class Ledger:
    def __init__(self): self.events=[]
    def append(self,kind,data):
        prev=self.events[-1]['hash'] if self.events else '0'*64
        e={'seq':len(self.events)+1,'id':str(uuid.uuid4()),'kind':kind,'time':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'data':data,'previous_hash':prev}; e['hash']=digest(e); self.events.append(e); return e
    def verify(self):
        prev='0'*64
        for i,e in enumerate(self.events,1):
            body={k:v for k,v in e.items() if k!='hash'}
            if e.get('seq')!=i:return False,f'sequence mismatch at {i}'
            if e.get('previous_hash')!=prev:return False,f'chain break at {i}'
            if digest(body)!=e.get('hash'):return False,f'content hash mismatch at {i}'
            prev=e['hash']
        return True,f'{len(self.events)} events verified'
class USE:
    def __init__(self): self.ledger=Ledger(); self.evidence={}; self.claims={}; self.superseded=set(); self.context={}
    def ingest(self,payload,media_type='application/json',source_ref=None,context=None):
        e=Evidence.make(payload,media_type,source_ref); self.evidence[e.evidence_id]=e; self.ledger.append('evidence.ingested',asdict(e))
        if context:self.context[e.evidence_id]=context; self.ledger.append('context.attached',{'evidence_ref':e.evidence_id,'context':context})
        return e
    def assert_claim(self,c):
        missing=[r for r in (c.evidence_refs or []) if r not in self.evidence]
        if missing:raise ValueError(f'unknown evidence refs: {missing}')
        if c.confidence is not None and not 0<=c.confidence<=1:raise ValueError('confidence must be in [0,1]')
        self.claims[c.claim_id]=c; self.ledger.append('claim.asserted',asdict(c)); return c
    def revise_claim(self,claim_id,replacement,reason):
        if claim_id not in self.claims:raise KeyError(claim_id)
        self.ledger.append('claim.superseded',{'claim_id':claim_id,'replacement_id':replacement.claim_id,'reason':reason}); self.superseded.add(claim_id); return self.assert_claim(replacement)
    def conflicts(self):
        active=[c for k,c in self.claims.items() if k not in self.superseded]; out=[]
        for i,a in enumerate(active):
            for b in active[i+1:]:
                if a.subject==b.subject and a.predicate==b.predicate and a.context_refs==b.context_refs and (a.object!=b.object or a.polarity!=b.polarity):
                    out.append({'claim_a':a.claim_id,'claim_b':b.claim_id,'subject':a.subject,'predicate':a.predicate,'values':[a.object,b.object],'status':'CONFLICT_UNRESOLVED'})
        return out
    def semantic_state(self):return {'claims':[asdict(c) for k,c in self.claims.items() if k not in self.superseded],'superseded_claim_ids':sorted(self.superseded),'conflicts':self.conflicts(),'evidence_count':len(self.evidence),'ledger_head':self.ledger.events[-1]['hash'] if self.ledger.events else None}
    def deliver(self,receiver):
        state=self.semantic_state(); mode=receiver.get('format','json')
        if mode=='json':out={'format':'application/json','semantic_state':state}
        elif mode=='text':out={'format':'text/plain','content':'\\n'.join(f"{c['subject']} — {'NOT ' if not c['polarity'] else ''}{c['predicate']} — {c['object']}" for c in state['claims']),'conflicts':state['conflicts']}
        else:raise ValueError(f'unsupported receiver format: {mode}')
        self.ledger.append('delivery.created',{'receiver':receiver,'delivery_format':out['format'],'claim_count':len(state['claims'])}); return out
    def export_events(self):return list(self.ledger.events)
    @classmethod
    def replay(cls,events):
        x=cls()
        for e in events:
            if e['kind']=='evidence.ingested':x.evidence[e['data']['evidence_id']]=Evidence(**e['data'])
            elif e['kind']=='claim.asserted':x.claims[e['data']['claim_id']]=Claim(**e['data'])
            elif e['kind']=='claim.superseded':x.superseded.add(e['data']['claim_id'])
            elif e['kind']=='context.attached':x.context[e['data']['evidence_ref']]=e['data']['context']
            x.ledger.events.append(e)
        ok,why=x.ledger.verify()
        if not ok:raise ValueError(f'invalid ledger: {why}')
        return x

def to_cloudevent(event_type,source,data,subject=None):
    e={'specversion':'1.0','id':str(uuid.uuid4()),'source':source,'type':event_type,'datacontenttype':'application/json','data':data}
    if subject is not None:e['subject']=subject
    return e
def from_cloudevent(e):
    missing=[k for k in ('specversion','id','source','type') if not e.get(k)]
    if missing:raise ValueError(f'invalid CloudEvent; missing {missing}')
    if e['specversion']!='1.0':raise ValueError('unsupported CloudEvents specversion')
    return {'event_id':e['id'],'source':e['source'],'type':e['type'],'subject':e.get('subject'),'data':e.get('data'),'data_content_type':e.get('datacontenttype')}
