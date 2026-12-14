import unittest,tempfile,json
from pathlib import Path
import numpy as np
from studio.fursona_v7 import build,export,BUDGET
from studio.fursona_v7_rig import bind,pose,review
from studio.fursona_v5 import spirit,emission
class FursonaV7Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.assets={n:build(n) for n in BUDGET}
    def test_geometry(self):
        for n,a in self.assets.items():
            r=a.audit();self.assertLessEqual(r['triangles'],BUDGET[n]);self.assertEqual(r['nonmanifold_edges'],0);self.assertGreater(r['components'],1);self.assertTrue(all(p['surface_gap_m']<=.09 for p in r['parts']))
    def test_feather_families(self):
        roles=[p[1] for p in self.assets['phoenix'].parts];self.assertEqual(roles.count('primary'),20);self.assertEqual(roles.count('secondary'),18);self.assertEqual(roles.count('covert'),24)
    def test_rig(self):
        for a in self.assets.values():
            v,f,c=a.mesh();b,ids,w=bind(a);self.assertTrue(np.all(w>=0));self.assertTrue(np.allclose(w.sum(1),1));self.assertTrue(np.allclose(v,pose(v,b,ids,w,{})));p,r=review(a);self.assertTrue(r['diagnostics']['finite_pose']);self.assertGreater(float(np.max(abs(p[0]-v))),.001)
    def test_aura(self):
        for n,a in self.assets.items():
            m=a.mesh();v=m[0].copy();self.assertEqual(spirit(n,m,time=.2),spirit(n,m,time=.2));self.assertNotEqual(spirit(n,m,time=.2),spirit(n,m,time=.5));self.assertFalse(emission(n,v,'natural').any());self.assertTrue(np.array_equal(v,m[0]))
    def test_repeatability(self):
        for n,a in self.assets.items():
            for x,y in zip(a.mesh(),build(n).mesh()):self.assertTrue(np.array_equal(x,y))
    def test_exports(self):
        with tempfile.TemporaryDirectory() as d:
            for n,a in self.assets.items():
                path=Path(d)/n;r=export(a,path);self.assertEqual(r['approval'],'review_only');self.assertTrue((path/'creature.ply').exists());self.assertEqual(len(json.loads((path/'aura.json').read_text())['vertex_emission']),r['vertices']);self.assertTrue((path/'creature.obj').exists())
if __name__=='__main__':unittest.main()
