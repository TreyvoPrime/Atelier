import copy
import unittest
from studio.accelerator_v8 import digest
from studio.accelerator_v9 import compile_revision, compact_report


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.plan={'fps':24,'world':{'seed':423,'locks':['seed']},'shots':[{'id':'a','seconds':2,'lens':35,'aperture':5.6,'shift':0.0},{'id':'b','seconds':3,'lens':50}]}
        self.req={'expected_plan':digest(self.plan),'edits':[{'shot':'a','field':'lens','before':35,'after':50}], 'max_panels':2,'max_frames':120}
    def compile(self): return compile_revision(self.plan,self.req)
    def test_preserves_scene(self):
        original=copy.deepcopy(self.plan); result=self.compile(); self.assertEqual(self.plan,original); self.assertEqual(result['draft']['world'],original['world']); self.assertEqual(result['draft']['shots'][1],original['shots'][1]); self.assertEqual(result['draft']['shots'][0]['lens'],50); self.assertEqual(result['native_asset_rebuilds_requested'],0)
    def test_bundle(self):
        self.req['edits'].append({'shot':'b','field':'lens','before':50,'after':65}); r=self.compile(); self.assertEqual(r['changed_shots'],['a','b']); self.assertEqual(r['review_panels'],2); self.assertEqual(r['timeline_frames'],120)
    def test_stale(self):
        self.plan['shots'][0]['lens']=45
        with self.assertRaises(ValueError): self.compile()
    def test_wrong_before(self):
        self.req['edits'][0]['before']=34
        with self.assertRaises(ValueError): self.compile()
    def test_budget(self):
        for key,value in [('max_panels',1),('max_frames',119)]:
            saved=self.req[key]; self.req[key]=value
            with self.assertRaises(ValueError): self.compile()
            self.req[key]=saved
    def test_unapproved_field(self):
        self.req['edits'][0]['field']='seconds'
        with self.assertRaises(ValueError): self.compile()
    def test_duplicate_and_noop(self):
        self.req['edits']*=2
        with self.assertRaises(ValueError): self.compile()
        self.req['edits']=self.req['edits'][:1]; self.req['edits'][0]['after']=35
        with self.assertRaises(ValueError): self.compile()
    def test_range_and_nonfinite(self):
        for value in [201,float('nan'),True]:
            self.req['edits'][0]['after']=value
            with self.assertRaises(ValueError): self.compile()
    def test_unknown_shot(self):
        self.req['edits'][0]['shot']='c'
        with self.assertRaises(ValueError): self.compile()
    def test_orthographic(self):
        self.plan['shots'][0]['projection']='ORTHO'; self.req['expected_plan']=digest(self.plan)
        with self.assertRaises(ValueError): self.compile()
    def test_report(self):
        c=self.compile(); r=compact_report(c,['material','material'],{},1.2); self.assertEqual(r['blockers'],['material']); self.assertFalse(r['delivery_approved']); self.assertEqual(r['state'],'technical_review_blocked'); self.assertEqual(compact_report(c,[],{},0)['state'],'artist_review_required')

if __name__=='__main__': unittest.main()
