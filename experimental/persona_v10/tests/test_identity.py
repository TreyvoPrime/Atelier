import json, unittest
from pathlib import Path
from dataclasses import replace
import numpy as np
from persona import identity, harmony
from persona.core import scene
ROOT=Path(__file__).resolve().parent.parent
class IdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d,cls.i=identity.load(json.loads((ROOT/'designs_v7/rosery.json').read_text()));cls.base,_,_,_=harmony.generate(cls.d);cls.parts,cls.d,cls.head,_=identity.generate(cls.d,cls.i);cls.report=identity.inspect(cls.parts,cls.d,cls.head,cls.i)
    def test_schema_rejects_invalid(self):
        with self.assertRaises(ValueError):replace(self.i,hair_flow=99).validate()
    def test_eyes_unchanged(self):
        for k,m in self.base.items():
            if k.startswith(('eye_white','iris','pupil','glint','upper_lid','lower_lid','brow')):np.testing.assert_array_equal(m.vertices,self.parts[k].vertices)
    def test_face_edit(self):self.assertFalse(np.array_equal(self.base['face'].vertices,self.parts['face'].vertices))
    def test_hair_edit(self):self.assertFalse(np.array_equal(self.base['hair_back_00'].vertices,self.parts['hair_back_00'].vertices))
    def test_costume_components(self):
        for k in ('identity_corset','identity_skirt_panel_L','identity_skirt_panel_R','identity_flower_center','identity_brooch_gem'):self.assertIn(k,self.parts)
    def test_checks_and_no_approval(self):
        self.assertTrue(self.report['harmony']['style_checks_pass']);self.assertEqual(self.report['errors'],0);self.assertEqual(self.report['post_identity_head_audit']['errors'],0);self.assertFalse(self.report['identity']['approval'])
    def test_skirt_and_ornament(self):
        self.assertTrue(all(v['inside']==0 for v in self.report['overlay_inside_underskirt_sample_counts'].values()))
        self.assertTrue(all(v['blocked_fraction']==0 for v in self.report['hair_and_ornament_eye_visibility']))
    def test_determinism(self):
        p,*_=identity.generate(self.d,self.i);self.assertEqual(scene(p).export(file_type='glb'),scene(self.parts).export(file_type='glb'))
