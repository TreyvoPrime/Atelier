import unittest
import numpy as np
from studio.fursona_v3 import audit
from studio.fursona_v5 import PROFILES, sculpt, spirit, emission
from studio.fursona_v5_review import panel

class FursonaV5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.meshes={name:sculpt(name) for name in PROFILES}
    def test_geometry(self):
        for name,(v,f,c) in self.meshes.items():
            r=audit(v,f); self.assertTrue(r['finite']); self.assertEqual(r['components'],1); self.assertEqual(r['nonmanifold_edges'],0)
            self.assertTrue(np.all(np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)>1e-12))
            self.assertEqual(v.shape,c.shape)
        self.assertLess(len(self.meshes['black_wolf'][1]),31420)
    def test_natural_is_disabled(self):
        for n,m in self.meshes.items():
            e=spirit(n,m,'natural'); self.assertEqual(e['particles'],[]); self.assertEqual(e['trails'],[]); self.assertFalse(emission(n,m[0],'natural').any())
    def test_intensity(self):
        for n,m in self.meshes.items():
            self.assertLess(len(spirit(n,m,'dormant')['particles']),len(spirit(n,m,'ascended')['particles']))
            a=emission(n,m[0],'awakened'); b=emission(n,m[0],'ascended'); self.assertTrue(np.all(a<=b)); self.assertGreater(b.max(),.1)
    def test_time_and_repeatability(self):
        for n,m in self.meshes.items():
            v=m[0].copy(); a=spirit(n,m,time=.25); self.assertEqual(a,spirit(n,m,time=.25)); self.assertNotEqual(a,spirit(n,m,time=.75)); self.assertTrue(np.array_equal(v,m[0]))
    def test_preview(self):
        m=self.meshes['black_wolf']; a=panel('black_wolf',m,(2,3,1),'natural',size=(300,220)); b=panel('black_wolf',m,(2,3,1),'ascended',size=(300,220)); self.assertEqual(a.size,b.size); self.assertFalse(np.array_equal(a,b))
    def test_invalid(self):
        with self.assertRaises(ValueError): spirit('black_wolf',self.meshes['black_wolf'],'bad')
        with self.assertRaises(ValueError): spirit('black_wolf',self.meshes['black_wolf'],time=float('nan'))

if __name__=='__main__': unittest.main()
