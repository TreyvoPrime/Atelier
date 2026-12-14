"""Geometry and export regression checks for V6; run from checkout root."""
import json, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from studio.fursona_v6 import BUDGETS,sculpt,checked,export,blade
from studio.fursona_v6_review import read_mesh,panel
from studio.fursona_v5 import emission,spirit

class FursonaV6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models={name:sculpt(name) for name in BUDGETS}
    def test_budgets_and_topology(self):
        for name,(mesh,report) in self.models.items():
            r=checked(*mesh[:2]); self.assertEqual(r['components'],1); self.assertEqual(r['nonmanifold_edges'],0)
            self.assertLessEqual(r['triangles'],BUDGETS[name]); self.assertEqual(mesh[0].shape,mesh[2].shape)
        self.assertLess(self.models['phoenix'][1]['triangles'],81586)
    def test_aura_preserved(self):
        for name,(mesh,_) in self.models.items():
            self.assertFalse(emission(name,mesh[0],'natural').any()); self.assertGreater(emission(name,mesh[0],'ascended').max(),.1)
            self.assertEqual(spirit(name,mesh,'natural')['trails'],[]); self.assertNotEqual(spirit(name,mesh,time=.2),spirit(name,mesh,time=.8))
    def test_export_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name,(mesh,report) in self.models.items():
                out=Path(tmp)/name; result=export(name,out,mesh,report); loaded=read_mesh(out/'creature.ply')
                self.assertEqual(result['version'],'6.0-review'); self.assertEqual(result['approval'],'review_only')
                self.assertTrue(np.allclose(mesh[0],loaded[0],atol=1e-7)); self.assertTrue(np.array_equal(mesh[1],loaded[1]))
    def test_preview(self):
        mesh=self.models['black_wolf'][0]; a=panel('black_wolf',mesh,(2,3,1),'natural',size=(320,200)); b=panel('black_wolf',mesh,(2,3,1),'ascended',size=(320,200))
        self.assertEqual(a.size,(320,200)); self.assertFalse(np.array_equal(a,b))
    def test_invalid(self):
        with self.assertRaises(ValueError): sculpt('unknown')

if __name__=='__main__': unittest.main()
