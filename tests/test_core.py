import tempfile
import unittest
from pathlib import Path
from studio.core_state import WorldLedger, apply_events, compile_timeline, state_at
from studio.core_runtime import Runtime, compile_jobs


def create(eid, kind='prop'):
    return {'op':'create','entity':eid,'kind':kind,'asset_revision':'r1'}


def relation(eid, name, previous, target):
    return {'op':'relate','entity':eid,'name':name,'previous':previous,'target':target}


class CoreTests(unittest.TestCase):
    def test_history_and_stale_revision(self):
        with tempfile.TemporaryDirectory() as d:
            w=WorldLedger(Path(d)/'world.db')
            try:
                w.commit(0,0,[create('actor','character'),create('prop')],operator='test',evidence='fixture')
                w.commit(1,10,[relation('prop','held_by',None,'actor')],operator='test',evidence='fixture')
                self.assertIsNone(w.read(9)['entities']['prop']['relations'].get('held_by'))
                self.assertEqual(w.read(10)['entities']['prop']['relations']['held_by'],'actor')
                with self.assertRaises(ValueError):
                    w.commit(1,11,[create('another')],operator='test',evidence='fixture')
                self.assertEqual(w.read()['revision'],2)
            finally: w.close()
    def test_snapshot_and_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'world.db'; w=WorldLedger(p)
            for i in range(20):
                w.commit(i,i,[create('p'+str(i))],operator='test',evidence='fixture')
            w.close(); w=WorldLedger(p)
            try:
                self.assertEqual(len(w.read()['entities']),20)
                self.assertEqual(len(w.read(14)['entities']),15)
            finally: w.close()
    def test_contact_and_ownership(self):
        s=apply_events({},[create('a','character'),create('p'),create('table')])
        s=apply_events(s,[relation('p','owned_by',None,'a'),relation('p','held_by',None,'a')])
        with self.assertRaises(ValueError): apply_events(s,[relation('p','supported_by',None,'table')])
        s=apply_events(s,[relation('p','held_by','a',None),relation('p','supported_by',None,'table')])
        self.assertEqual(s['p']['relations']['owned_by'],'a')
        with self.assertRaises(ValueError): apply_events(s,[relation('table','supported_by',None,'p')])
    def test_completion_time(self):
        s=apply_events({},[create('a','character'),create('p')])
        cue={'start':1,'end':10,'event':relation('p','held_by',None,'a')}
        p=compile_timeline(s,[cue],20)
        self.assertIsNone(state_at(s,p,5)['p']['relations'].get('held_by'))
        self.assertEqual(state_at(s,p,10)['p']['relations']['held_by'],'a')
        with self.assertRaises(ValueError): compile_timeline(s,[cue,cue],20)
    def plan(self, text='hello'):
        return compile_jobs({'jobs':{
            'a':{'deps':[],'payload':{'stage':'make','text':text}},
            'review':{'deps':['a'],'payload':{'stage':'creator_review'}},
            'final':{'deps':['review'],'payload':{'stage':'make','text':'final'}},
            'independent':{'deps':[],'payload':{'stage':'make','text':'other'}}}},code_revision='r1',world_revision=0)
    def test_runtime_resume_and_review(self):
        with tempfile.TemporaryDirectory() as d:
            handlers={'make':lambda p, deps:p['text'].encode()}
            r=Runtime(d,handlers); p=self.plan()
            self.assertEqual(r.run(p)['status']['review'],'review_required')
            self.assertEqual(r.inspect(p)[0]['final'],'waiting')
            r.approve(p,'review',operator='creator',evidence=b'reviewed')
            self.assertEqual(r.run(p)['executed'],['final'])
            self.assertEqual(Runtime(d,handlers).run(p)['executed'],[])
            self.assertEqual(r.inspect(self.plan('changed'))[0]['review'],'waiting')
            self.assertEqual(r.inspect(self.plan('changed'))[0]['independent'],'completed')
    def test_tampered_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.plan(); r=Runtime(d,{'make':lambda p,deps:p['text'].encode()})
            r.run(p); artifact=r.inspect(p)[1]['a']['artifact']
            r.approve(p,'review',operator='creator',evidence=b'checked'); r.run(p)
            (Path(d)/'artifacts'/artifact).write_bytes(b'broken')
            self.assertEqual(r.inspect(p)[0]['review'],'waiting')
            self.assertEqual(r.inspect(p)[0]['final'],'waiting')
    def test_failed_and_unsupported(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.plan()
            self.assertEqual(Runtime(d,{}).run(p)['status']['a'],'unsupported')
            def fail(p,deps): raise RuntimeError('failed fixture')
            r=Runtime(d,{'make':fail}).run(p)
            self.assertEqual(r['status']['a'],'failed')
            self.assertEqual(r['status']['review'],'waiting')
    def test_json_roundtrip(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            p=json.loads(json.dumps(self.plan(),sort_keys=True))
            r=Runtime(d,{'make':lambda p,deps:p['text'].encode()})
            r.run(p)
            self.assertEqual(r.inspect(p)[0]['review'],'review_required')
    def test_cycle(self):
        with self.assertRaises(ValueError):
            compile_jobs({'jobs':{'a':{'deps':['a'],'payload':{}}}},code_revision='r',world_revision=0)

if __name__=='__main__': unittest.main()
