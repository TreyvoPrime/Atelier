import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from studio.accelerator_v8 import capsule, reconstruct, digest, apply_patch, revision_gate, image_delta


class CapsuleTests(unittest.TestCase):
    def setUp(self):
        self.records={'canon':{'data':'required canon','requires':[]},'shot':{'data':{'lens':35},'requires':['canon']},'other':{'data':'irrelevant'*200,'requires':[]}}
    def test_closure(self):
        r=capsule(self.records,['shot'],'revise lens'); self.assertEqual(set(r['packet']['records']),{'shot','canon'}); self.assertLess(r['packet_bytes'],r['full_registry_bytes'])
    def test_acknowledged(self):
        r=capsule(self.records,['shot'],'revise',acknowledged={'canon':digest(self.records['canon'])}); self.assertEqual(set(r['packet']['references']),{'canon'}); self.assertEqual(set(reconstruct(r['packet'],self.records)),{'shot','canon'})
        with self.assertRaises(ValueError): reconstruct(r['packet'],{})
    def test_changed(self):
        r=capsule(self.records,['shot'],'revise',acknowledged={'canon':'wrong'}); self.assertIn('canon',r['packet']['records'])
    def test_budget_and_cycle(self):
        with self.assertRaises(ValueError): capsule(self.records,['shot'],'revise',max_bytes=10)
        self.records['canon']['requires']=['shot']
        with self.assertRaises(ValueError): capsule(self.records,['shot'],'revise')


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.source={'id':'lakstin','seed':423,'locks':['seed','spacing'],'spacing':10,'beats':[{'override':{'lens':35,'eye':[1.2,-16.5,3.6]}}]}; self.path=['beats',0,'override','lens']
    def patch(self,path,before,after,expected=None): return apply_patch(self.source,expected or digest(self.source),[{'path':path,'before':before,'after':after}],[path])
    def test_exact_patch(self):
        r=self.patch(self.path,35,50); self.assertEqual(r['draft']['beats'][0]['override']['lens'],50); self.assertEqual(self.source['beats'][0]['override']['lens'],35); self.assertFalse(r['delivery_approved'])
    def test_stale_and_wrong_before(self):
        for old,expected in [(34,None),(35,'wrong')]:
            with self.assertRaises(ValueError): self.patch(self.path,old,50,expected)
    def test_protected(self):
        for path,old,new in [(['seed'],423,424),(['spacing'],10,11),(['id'],'lakstin','other')]:
            with self.assertRaises(ValueError): self.patch(path,old,new)
    def test_scope_and_noop(self):
        with self.assertRaises(ValueError): apply_patch(self.source,digest(self.source),[{'path':self.path,'before':35,'after':50}],[['spacing']])
        with self.assertRaises(ValueError): self.patch(self.path,35,35)
    def test_array_element(self):
        r=self.patch(['beats',0,'override','eye',0],1.2,2.0); self.assertEqual(r['draft']['beats'][0]['override']['eye'],[2.,-16.5,3.6])


class GateTests(unittest.TestCase):
    def row(self,key,outcome='failed',blocker='geometry'): return {'draft_sha256':digest(key),'outcome':outcome,'blocker':blocker}
    def test_stop(self):
        self.assertTrue(revision_gate([self.row(1)])['continue']); self.assertIn('repeated_blocker',revision_gate([self.row(1),self.row(2)])['reasons']); self.assertIn('duplicate_candidate',revision_gate([self.row(1),self.row(1)])['reasons'])
    def test_usage(self): self.assertFalse(revision_gate([],observed_usage=95,usage_ceiling=90)['continue'])
    def test_accepted(self): self.assertFalse(revision_gate([self.row(1,'accepted','')])['continue'])
    def test_image(self):
        from PIL import Image
        with TemporaryDirectory() as tmp:
            a=Path(tmp)/'a.png'; b=Path(tmp)/'b.png'; im=Image.new('RGBA',(10,10),(0,0,0,255)); im.save(a); im.putpixel((2,3),(0,0,0,100)); im.save(b)
            r=image_delta(a,b); self.assertEqual(r['changed_pixels'],1); self.assertEqual(r['bbox'],(2,3,3,4)); self.assertEqual(image_delta(a,a)['changed_pixels'],0)


if __name__=='__main__': unittest.main()
