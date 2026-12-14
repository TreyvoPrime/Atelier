import tempfile
import unittest
from pathlib import Path
import numpy as np
from studio.fursona_v3 import sculpt, audit, export

class FursonaV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes={n:sculpt(n) for n in ('black_wolf','phoenix')}
    def test_connected_closed_meshes(self):
        for n,(v,f,c) in self.meshes.items():
            with self.subTest(n=n):
                r=audit(v,f)
                self.assertTrue(r['finite'])
                self.assertEqual(r['components'],1)
                self.assertEqual(r['nonmanifold_edges'],0)
                self.assertGreater(r['triangles'],10000)
                self.assertEqual(v.shape,c.shape)
                self.assertTrue(np.all(np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)>1e-12))
    def test_repeatable(self):
        for n,m in self.meshes.items():
            for a,b in zip(m,sculpt(n)): self.assertTrue(np.array_equal(a,b))
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'wolf'; *_,r=export('black_wolf',p)
            self.assertEqual(r['approval'],'review_only')
            self.assertTrue((p/'creature.ply').is_file())
            self.assertTrue((p/'manifest.json').is_file())
    def test_invalid_step(self):
        with self.assertRaises(ValueError): sculpt('phoenix',.2)

if __name__=='__main__': unittest.main()
