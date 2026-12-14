import unittest,tempfile,json
from pathlib import Path
from uss.core import Ledger,Bus,Manifest
from uss.directive import Director,Route,receipt
from uss.demo_v5 import fixture,directive,P,S

class DirectiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.l=Ledger(self.root/'ledger.sqlite');self.d=fixture(self.root/'assets',self.l);self.d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},0)
    def tearDown(self):self.l.db.close();self.tmp.cleanup()
    def plan(self,n=4):return self.d.compile(directive(n))
    def run_plan(self,p):return self.d.run(p['id'],p['id'])
    def test_compile_deterministic_and_no_generator(self):
        p=self.plan();self.assertEqual(p,self.d.compile(json.loads(json.dumps(directive(),sort_keys=True))));self.assertFalse(any(e['kind']=='GENERATION_REQUEST' for e in self.l.trace()));self.assertEqual(len(p['order']),7)
    def test_approval_and_stale_context(self):
        p=self.plan();self.assertRaises(PermissionError,self.d.run,p['id'],'wrong');self.d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},1);self.assertRaisesRegex(ValueError,'stale plan',self.run_plan,p)
    def test_revision_and_warm(self):
        p=self.plan();a=self.run_plan(p);b=self.run_plan(p);q=self.plan(8);c=self.run_plan(q);self.assertEqual((a['calls'],b['calls'],c['calls']),(7,0,1));self.assertEqual(c['cache_hits'],6);self.assertEqual(self.d.impact(p,q)['affected'],['scene']);self.assertEqual(c['status'],'review_complete');self.assertTrue(all(a['jobs'][k]['asset_id']==c['jobs'][k]['asset_id'] for k in a['jobs'] if k!='scene'))
    def test_persistence(self):
        p=self.plan();self.run_plan(p);self.l.db.close();self.l=Ledger(self.root/'ledger.sqlite');self.d=fixture(self.root/'assets',self.l);self.assertEqual(self.run_plan(p)['cache_hits'],7);self.assertEqual(self.d.context(P,S,['style'])['style']['revision'],1)
    def test_production_isolation(self):
        p=self.plan();a=self.run_plan(p);self.assertRaises(ValueError,receipt,self.l,a['jobs']['terrain']['asset_id'],'reserve',S);q=self.d.compile(directive(production='reserve'));self.assertTrue(q['gaps']);self.assertRaises(ValueError,self.run_plan,q)
    def test_missing_capability_and_cycle(self):
        d=directive();d['jobs']['terrain']['capability']='unknown';p=self.d.compile(d);self.assertTrue(p['gaps']);self.assertRaises(ValueError,self.run_plan,p);d=directive();d['jobs']['terrain']['deps']=['scene'];self.assertRaisesRegex(ValueError,'cycle',self.d.compile,d)
    def test_owner_boundary(self):
        b=Bus(self.l);b.register(Manifest('wrong','1',('scene.compose',),'test'),{'scene.compose':lambda m,b:{}});d=Director(b);self.assertRaises(ValueError,d.register,Route('scene.compose','wrong','USS','1',kind='scene'));self.assertRaises(ValueError,d.register,Route('scene.compose','wrong','Areasona','1',kind='asset'))
    def test_budget_and_blocked(self):
        d=directive();d['budget']['max_calls']=1;p=self.d.compile(d);r=self.run_plan(p);self.assertEqual(r['calls'],1);self.assertEqual(r['jobs']['scene']['status'],'blocked');self.assertEqual(r['status'],'incomplete')
    def test_instance_limit(self):
        d=directive();d['budget']['max_instances']=3;r=self.run_plan(self.d.compile(d));self.assertEqual(r['jobs']['scene']['status'],'failed');self.assertEqual(r['status'],'incomplete')
    def test_locked_constraint(self):
        d=directive(8);d['protected'].append('no additional vegetation');r=self.run_plan(self.d.compile(d));self.assertIn('protected',r['jobs']['scene']['error']);self.assertFalse(r['production_approved'])
    def test_cancel(self):
        p=self.plan();r=self.d.run(p['id'],p['id'],cancel=lambda:True);self.assertEqual(r['calls'],0);self.assertTrue(all(x['status']=='cancelled' for x in r['jobs'].values()))
    def test_tamper_cache_fails_closed(self):
        p=self.plan();self.run_plan(p);(self.root/'assets'/'terrain.ply').write_bytes(b'changed');r=self.run_plan(p);self.assertEqual(r['jobs']['terrain']['status'],'failed');self.assertEqual(r['jobs']['scene']['status'],'blocked')
    def test_dressed_actor_only(self):
        p=self.plan();r=self.run_plan(p);meta=receipt(self.l,r['jobs']['scene']['asset_id'],P,S)['metadata'];ids={x['asset_id'] for x in meta['instances']};self.assertIn(r['jobs']['costume']['asset_id'],ids);self.assertNotIn(r['jobs']['character']['asset_id'],ids)
    def test_review_knowledge_authority(self):
        self.assertRaises(PermissionError,self.d.remember,P,S,'style',{},1,'Sona');self.assertRaises(ValueError,self.d.remember,P,S,'style',{},0);self.assertEqual(self.d.context(P,S,['style'])['style']['authority'],'review_only')
    def test_scene_artifact_disagreement(self):
        p=self.plan();r=self.run_plan(p);a=receipt(self.l,r['jobs']['scene']['asset_id'],P,S);a['metadata']['instances']=[];a.pop('id');wrong=self.l.register(a);route=self.d.routes['scene.compose'];inputs={k:r['jobs'][k]['asset_id'] for k in r['jobs'] if k!='scene'};self.assertRaisesRegex(ValueError,'disagree',self.d._validate,route,{'status':'review_complete','asset_id':wrong['id']},P,S,inputs,32)
