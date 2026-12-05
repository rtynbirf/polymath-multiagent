from dataclasses import asdict
def export_full_claim(claim):return {'bridge':'USE_TO_STCKG_FULL_CLAIM','classification':'FIELD_PRESERVING_SERIALIZATION','claim':asdict(claim)}
def project_to_step(claim,*,allow_lossy=False):
    if not allow_lossy:raise ValueError('LOSSY_PROJECTION_BLOCKED: Claim→Step is non-injective; explicitly pass allow_lossy=True')
    return {'id':claim.claim_id,'assumptions':getattr(claim,'assumptions',[])},{'classification':'LOSSY_PROJECTION','discarded_fields':'all fields not represented by id/assumptions'}
