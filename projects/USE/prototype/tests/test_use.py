import unittest
from functools import reduce

from integrations.nemoy_svidetel import append_to_existing_ledger
from integrations.runtime_protocol import fold_use_history
from integrations.stckg import project_to_step
from use import USE, Claim, from_cloudevent, to_cloudevent
from use.graph import to_jsonld


class T(unittest.TestCase):
 def test_ingest_claim_delivery(self):
  u=USE();e=u.ingest({'raw':'x'},'text/plain');u.assert_claim(Claim.make('a','p','b',evidence_refs=[e.evidence_id]));self.assertIn('b',u.deliver({'format':'text'})['content']);self.assertTrue(u.ledger.verify()[0])
 def test_conflicts(self):
  u=USE();e=u.ingest('x');u.assert_claim(Claim.make('x','p',1,evidence_refs=[e.evidence_id]));u.assert_claim(Claim.make('x','p',2,evidence_refs=[e.evidence_id]));self.assertEqual(len(u.conflicts()),1)
 def test_revision_replay(self):
  u=USE();e=u.ingest('x');a=Claim.make('x','p','old',evidence_refs=[e.evidence_id]);u.assert_claim(a);b=Claim.make('x','p','new',evidence_refs=[e.evidence_id]);u.revise_claim(a.claim_id,b,'correction');v=USE.replay(u.export_events());self.assertEqual(v.semantic_state()['claims'][0]['object'],'new');self.assertIn(a.claim_id,v.superseded)
 def test_cloud_event(self):
  e=to_cloudevent('x','urn:test',{'a':1});self.assertEqual(from_cloudevent(e)['data'],{'a':1})
 def test_cloud_event_rejects_bad(self):
  with self.assertRaises(ValueError):from_cloudevent({'specversion':'1.0'})
 def test_jsonld_links(self):
  u=USE();e=u.ingest('x');c=Claim.make('x','p','y',evidence_refs=[e.evidence_id]);u.assert_claim(c);n=next(x for x in to_jsonld(u)['@graph'] if x['@id']==f'urn:use:claim:{c.claim_id}');self.assertEqual(n['prov:wasDerivedFrom'],[f'urn:use:evidence:{e.evidence_id}'])
 def test_nemoy_adapter(self):
  got=[];append_to_existing_ledger({'claims':[],'evidence_count':0,'conflicts':[]},'r','2026-12-05T00:00:00Z',got.append);self.assertEqual(got[0]['finding_id'],'r')
 def test_runtime_fold_contract(self):
  events=[{'seq':1,'kind':'evidence.ingested','hash':'a'}];s=fold_use_history(events,lambda f,es,init:reduce(f,es,init));self.assertEqual(s['counts']['evidence.ingested'],1)
 def test_stckg_lossy_guard(self):
  c=Claim.make('x','p','y')
  with self.assertRaises(ValueError):project_to_step(c)
  self.assertEqual(project_to_step(c,allow_lossy=True)[1]['classification'],'LOSSY_PROJECTION')
if __name__=='__main__':unittest.main()
