import unittest,json,math
from pathlib import Path
import numpy as np
from persona import wardrobe3 as w, wardrobe2 as w2,identity,release_v10 as rc,performance as p,motion
class Wardrobe3Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  d,i=identity.load(json.loads(Path('designs_v7/rosery.json').read_text()));cls.base,cls.d,_,_=identity.generate(d,i)
  cls.parts=w.wardrobe(cls.base,cls.d,w.Pattern())
 def test_invalid_config(self):
  for q in (w.Pattern(neckline='invalid'),w.Pattern(sleeve='invalid'),w.Pattern(style='invalid')):
   with self.assertRaises(ValueError):q.validate()
 def test_identity_vertices(self):
  for k,m in self.base.items():
   if k.startswith(('face','iris','pupil','hair','bang','body_core','neck')) and k in self.parts:np.testing.assert_array_equal(m.vertices,self.parts[k].vertices)
 def test_closed_ring_open_ends(self):
  s=w.Surface([(0,.2,.15,0),(1,.1,.1,0)],.01);m=s.section(0,1,-math.pi,math.pi,'#ddaa66',nz=8,na=24,closed=True)
  self.assertEqual(len(m.faces),2*7*24);self.assertEqual(int(np.sum(np.bincount(m.edges_unique_inverse)==1)),48);self.assertTrue(np.all(m.area_faces>0))
 def test_nesting(self):
  rows=[(.1,.4,.22,0),(1,.16,.12,0)];a=np.linspace(-math.pi,math.pi,60);s=w.Surface(rows,.02);o=w.Surface(rows,.02,.028);v=o.xyz(.5,a)-s.xyz(.5,a);np.testing.assert_allclose(np.linalg.norm(v,axis=1),.028,atol=1e-8)
 def test_necklines(self):
  a=np.linspace(-math.pi,math.pi,121);q=w.neckline(a,'scoop');self.assertGreaterEqual(q.min(),1.36);self.assertLess(q.min(),w.neckline(a,'high').min())
 def test_rolled_sleeve_binding(self):
  parts=w.wardrobe(self.base,self.d,w.Pattern(sleeve='rolled'));b,weights,t=rc.bind(parts,self.d)
  for side in ('L','R'):
   k='sleeve_skin_'+side;self.assertIn(k,parts);self.assertTrue(np.allclose(weights[k][1].sum(1),1));self.assertGreater(np.linalg.norm(p.deform(parts,b,weights,t,angles=motion.pose(.75))[k].vertices-parts[k].vertices),0 if side=='R' else -1)
 def test_garment_motion(self):
  b,weights,t=rc.bind(self.parts,self.d);report=w2.check(self.parts,self.d,b,weights,t,w2.Pattern(material='silk'));self.assertFalse(report['invalid_meshes']);self.assertLess(report['rest_error_m'],1e-7);self.assertFalse(any(n for row in report['cloth_samples'] for n in row['sampled_leg_penetrations'].values()));self.assertIn('cloth_x_pos',t['identity_vine_leaf_L0'])
