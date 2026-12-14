import unittest,json
from pathlib import Path
import numpy as np
from persona import identity, wardrobe2 as w, release_v10 as rc
class Wardrobe2Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  d,i=identity.load(json.loads(Path('designs_v7/rosery.json').read_text()));cls.base,cls.d,_,_=identity.generate(d,i)
  cls.parts=w.wardrobe(cls.base,cls.d,w.Pattern())
 def test_validation(self):
  for spec in [w.Pattern(style='bad'),w.Pattern(detail=0),w.Pattern(primary='#zzzzzz')]:
   with self.assertRaises(ValueError):spec.validate()
 def test_identity_preserved(self):
  for k in ('face','eye_white_L','iris_R','hair_cap','body_core'):
   if k in self.base:np.testing.assert_array_equal(self.base[k].vertices,self.parts[k].vertices)
 def test_panels_and_trim(self):
  for k in ('skirt','overskirt','apron','apron_hem_trim','bodice_vest_L'):
   self.assertIn(k,self.parts); self.assertFalse(self.parts[k].is_watertight);self.assertTrue(np.all(self.parts[k].area_faces>1e-12))
 def test_variant_independent(self):
  coat=w.wardrobe(self.base,self.d,w.Pattern(style='split_coat'))
  self.assertNotIn('apron',coat);self.assertIn('identity_skirt_panel_L',coat)
  np.testing.assert_array_equal(coat['face'].vertices,self.parts['face'].vertices)
 def test_cloth_binding(self):
  b,weights,targets=rc.bind(self.parts,self.d)
  for k in ('skirt','overskirt','apron','apron_hem_trim','apron_embroidery_0'):
   self.assertIn('cloth_x_pos',targets[k]); self.assertTrue(np.allclose(weights[k][1].sum(1),1))
  rep=w.check(self.parts,self.d,b,weights,targets,w.Pattern())
  self.assertLess(rep['rest_error_m'],1e-7);self.assertFalse(rep['invalid_meshes']);self.assertFalse(any(n for row in rep['cloth_samples'] for n in row['sampled_leg_penetrations'].values()))
