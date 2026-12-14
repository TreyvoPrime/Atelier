import unittest
import numpy as np
from studio.fursona_v3 import audit
from studio.fursona_v4 import sculpt, NAMES, feather

class FursonaV4Tests(unittest.TestCase):
    def test_connected_geometry(self):
        for name in NAMES:
            with self.subTest(name=name):
                v,f,c=sculpt(name); r=audit(v,f)
                self.assertTrue(r['finite']); self.assertEqual(r['components'],1)
                self.assertEqual(r['nonmanifold_edges'],0); self.assertEqual(v.shape,c.shape)
                self.assertTrue(np.all(np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)>1e-12))
    def test_feather_relief(self):
        x=np.linspace(.4,2.2,100); t=np.full_like(x,.6)
        seam,row,fade=feather(x,t)
        for a in (seam,row,fade): self.assertTrue(np.all((a>=0)&(a<=1)))
        self.assertGreater(float(np.ptp(seam)),.8)
    def test_deterministic_wolf(self):
        for a,b in zip(sculpt('black_wolf'),sculpt('black_wolf')): self.assertTrue(np.array_equal(a,b))
    def test_invalid(self):
        for name,step in [('unknown',.024),('phoenix',float('nan')),('black_wolf',.1)]:
            with self.assertRaises(ValueError): sculpt(name,step)

if __name__=='__main__': unittest.main()
