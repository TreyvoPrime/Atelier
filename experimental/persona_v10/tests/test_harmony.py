import json,unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from persona import harmony,v5

class HarmonyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=v5.Design(**json.loads(Path('designs_v5/court-long.json').read_text()));cls.parts,cls.d2,cls.head,cls.changes=harmony.generate(cls.d)
    def test_identity_preserved(self):
        for k in ('id','skin','hair','iris','cloth','hairstyle','outfit','jaw','face_length','face_width','presentation'):
            self.assertEqual(getattr(self.d,k),getattr(self.d2,k))
    def test_preserve_approved_eye(self):
        before=v5.anime_eyes(self.d);after=v5.anime_eyes(self.d2)
        for k in before:self.assertTrue(np.array_equal(before[k].vertices,after[k].vertices))
    def test_idempotent(self):
        self.assertEqual(harmony.normalize(self.d2),(self.d2,{}))
    def test_exaggeration_normalized(self):
        d,changes=harmony.normalize(replace(self.d,eye_openness=1.4,eye_scale=1.2,hair_sheen=1.0));self.assertEqual(d.eye_openness,.92);self.assertEqual(d.eye_scale,1.14);self.assertIn('hair_sheen',changes)
    def test_geometry_measurement_detects_eye_stretch(self):
        p={k:m.copy() for k,m in self.parts.items()};old=harmony.geometry_metrics(p)['eye_height_width']
        for side in ('L','R'):
            m=p['eye_white_'+side];v=m.vertices.copy();v[:,2]=v[:,2].mean()+2*(v[:,2]-v[:,2].mean());m.vertices=v
        self.assertGreater(harmony.geometry_metrics(p)['eye_height_width'],old*1.7)
    def test_harmony_audit_keeps_human_gate(self):
        r=harmony.inspect(self.parts,self.d2,self.head);self.assertFalse(r['harmony']['human_artistic_approval']);self.assertFalse(r['eye_issues']);self.assertEqual(r['errors'],0)
if __name__=='__main__':unittest.main()
