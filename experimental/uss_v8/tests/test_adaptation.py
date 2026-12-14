import tempfile, unittest, copy
from pathlib import Path
from uss.core import Ledger
from uss.demo_v5 import fixture,directive,P,S
from uss.adaptation import Adaptation

class AdaptationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.l=Ledger(self.root/'ledger.sqlite');self.d=fixture(self.root/'assets',self.l);self.a=Adaptation(self.d)
        self.d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},0)
    def tearDown(self):self.l.db.close();self.tmp.cleanup()
    def plan(self,n=4,budget=7):
        d=directive(n);d['budget']['max_calls']=budget;return self.d.compile(d)
    def start(self,p):return self.a.start(p['id'],p['id'])
    def resume(self,r,retry=None,reason='operator reviewed'):
        retry=retry or [];token=self.a.recovery_token(r['id'],retry,reason);return self.a.resume(r['id'],token,retry=retry,reason=reason)
    def test_approval(self):
        p=self.plan();self.assertRaises(PermissionError,self.a.start,p['id'],'wrong')
    def test_warm_and_revision(self):
        p=self.plan();r=self.start(p);self.assertEqual(r['calls'],7);w=self.start(p);self.assertEqual((w['calls'],w['cache_hits']),(0,7));s=self.start(self.plan(8));self.assertEqual((s['calls'],s['cache_hits']),(1,6));self.assertEqual(s['status'],'review_complete')
    def test_cancellation_resume(self):
        p=self.plan();n=[0]
        def cancel():n[0]+=1;return n[0]>2
        r=self.a.start(p['id'],p['id'],cancel=cancel);self.assertEqual(r['calls'],2);s=self.resume(r);self.assertEqual((s['status'],s['calls']),('review_complete',7));self.assertEqual(len(s['jobs']['architecture']['attempts']),1)
    def test_failed_explicit_retry(self):
        p=self.plan(budget=8);route=self.d.routes['scene.compose'];h=self.d.bus.routes[route.capability][route.system]
        self.d.bus.routes[route.capability][route.system]=lambda m,b: (_ for _ in ()).throw(ValueError('transient failure'))
        r=self.start(p);self.assertEqual(r['status'],'incomplete');self.d.bus.routes[route.capability][route.system]=h
        s=self.resume(r);self.assertEqual(s['calls'],7);self.assertEqual(s['jobs']['scene']['status'],'failed')
        t=self.resume(s,['scene']);self.assertEqual((t['calls'],t['status']),(8,'review_complete'));self.assertEqual(len(t['jobs']['scene']['attempts']),2)
    def test_retry_cumulative_budget(self):
        p=self.plan();route=self.d.routes['scene.compose'];h=self.d.bus.routes[route.capability][route.system];self.d.bus.routes[route.capability][route.system]=lambda m,b: (_ for _ in ()).throw(ValueError('failure'));r=self.start(p);self.d.bus.routes[route.capability][route.system]=h
        s=self.resume(r,['scene']);self.assertEqual(s['calls'],7);self.assertIn('budget',s['jobs']['scene']['error'])
    def test_crash_after_message_recovery(self):
        p=self.plan();original=self.d._validate
        def crash(*args,**kwargs):raise KeyboardInterrupt()
        self.d._validate=crash
        with self.assertRaises(KeyboardInterrupt):self.start(p)
        self.d._validate=original;rid=self.l.db.execute('SELECT id FROM v6_runs').fetchone()[0];r=self.a.inspect(rid);self.assertEqual(r['calls'],1)
        # Reopen the actual database, register fixture routes again, recover without rerunning completed message.
        self.l.db.close();self.l=Ledger(self.root/'ledger.sqlite');self.d=fixture(self.root/'assets',self.l);self.a=Adaptation(self.d)
        s=self.resume(r);self.assertEqual((s['status'],s['calls'],s['recovered']),('review_complete',7,1));self.assertEqual(s['jobs']['architecture']['source'],'recovered')
    def test_uncertain_no_replay(self):
        p=self.plan(budget=8);route=self.d.routes['architecture.retrieve'];h=self.d.bus.routes[route.capability][route.system];self.d.bus.routes[route.capability][route.system]=lambda m,b: (_ for _ in ()).throw(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):self.start(p)
        self.d.bus.routes[route.capability][route.system]=h;rid=self.l.db.execute('SELECT id FROM v6_runs').fetchone()[0];r=self.a.inspect(rid);s=self.resume(r);self.assertEqual(s['jobs']['architecture']['status'],'uncertain');self.assertEqual(s['jobs']['scene']['status'],'blocked');t=self.resume(s,['architecture']);self.assertEqual((t['status'],t['calls']),('review_complete',8))
    def test_recovery_token_stale(self):
        p=self.plan();r=self.a.start(p['id'],p['id'],cancel=lambda:True);token=self.a.recovery_token(r['id'],[],'continue');self.resume(r);self.assertRaises(PermissionError,self.a.resume,r['id'],token,reason='continue')
    def test_proposal_evidence(self):
        r=self.start(self.plan());q=self.a.propose_density(r['id'],'scene','vegetation','tree_count',8,allowed_args=['tree_count'],reason='review requests more trees');self.assertEqual(q['observed_count'],4);self.assertEqual(q['impact']['affected'],['scene']);self.assertRaises(PermissionError,self.a.start,q['candidate_plan'],q['id']);s=self.a.start(q['candidate_plan'],q['candidate_plan']);e=self.a.evaluate(q['id'],s['id']);self.assertEqual((e['status'],e['before'],e['after']),('validated_count',4,8));self.assertTrue(all(e['unaffected_receipts'].values()))
    def test_proposal_protection(self):
        d=directive();d['protected'].append('no additional vegetation');r=self.start(self.d.compile(d));q=self.a.propose_density(r['id'],'scene','vegetation','tree_count',8,allowed_args=['tree_count'],reason='review target');s=self.a.start(q['candidate_plan'],q['candidate_plan']);self.assertEqual(s['status'],'incomplete');self.assertEqual(self.a.evaluate(q['id'],s['id'])['status'],'unresolved')
    def test_proposal_budget_and_owner(self):
        r=self.start(self.plan());self.assertRaises(ValueError,self.a.propose_density,r['id'],'scene','vegetation','tree_count',40,allowed_args=['tree_count'],reason='target');self.assertRaises(ValueError,self.a.propose_density,r['id'],'architecture','vegetation','tree_count',8,allowed_args=['tree_count'],reason='target')
    def test_impact_budget_and_objective(self):
        p=self.plan();d=copy.deepcopy(p['directive']);d['budget']['max_instances']=16;q=self.d.compile(d);self.assertEqual(self.a.impact(p,q)['affected'],['scene']);d['objectives']=['different objective'];q=self.d.compile(d);self.assertEqual(len(self.a.impact(p,q)['affected']),7)
    def test_stale_context(self):
        p=self.plan();r=self.a.start(p['id'],p['id'],cancel=lambda:True);self.d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},1);self.assertRaisesRegex(ValueError,'stale plan',self.resume,r)
    def test_corrupt_completed_receipt(self):
        p=self.plan();n=[0]
        def cancel():n[0]+=1;return n[0]>1
        r=self.a.start(p['id'],p['id'],cancel=cancel);(self.root/'assets'/'architecture.ply').write_bytes(b'corrupt');s=self.resume(r);self.assertEqual(s['jobs']['architecture']['status'],'invalid');self.assertEqual(s['jobs']['scene']['status'],'blocked')
