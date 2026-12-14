import unittest,json
from dataclasses import replace
from pathlib import Path
import numpy as np
import trimesh
from persona.v5 import Design,generate,inspect,anime_eyes,transform_head
from persona.core import scene
from persona.audit import eye_audit

class AnimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=Design(**json.loads(Path('designs_v5/court-long.json').read_text()));cls.parts,cls.head=generate(cls.d)
    def test_invalid_style(self):
        for update in ({'eye_openness':2},{'iris_secondary':'#xyzzzz'},{'hair_sheen':float('nan')}):
            with self.assertRaises(ValueError):replace(self.d,**update).validate()
    def test_gradient_and_catchlights(self):
        for side in ('L','R'):
            self.assertGreater(len(np.unique(self.parts['iris_'+side].visual.vertex_colors,axis=0)),25)
            for j in (0,1):self.assertIn(f'glint_{side}_{j}',self.parts)
    def test_iris_edit_is_local(self):
        a=anime_eyes(self.d);b=anime_eyes(replace(self.d,iris='#17cabc',iris_secondary='#ffeac1'))
        self.assertTrue(np.array_equal(a['iris_L'].vertices,b['iris_L'].vertices));self.assertFalse(np.array_equal(a['iris_L'].visual.vertex_colors,b['iris_L'].visual.vertex_colors));self.assertTrue(np.array_equal(a['upper_lid_L'].visual.vertex_colors,b['upper_lid_L'].visual.vertex_colors))
    def test_hair_has_pigment_variation(self):
        self.assertTrue(any(len(np.unique(m.visual.vertex_colors,axis=0))>8 for k,m in self.parts.items() if k.startswith('bang_')))
    def test_eye_visibility_and_geometry(self):
        r=inspect(self.parts,self.d,self.head);self.assertEqual(r['errors'],0);self.assertFalse(r['eye_issues']);self.assertFalse(r['artistic_approval'])
    def test_glb_color_transport(self):
        import io
        raw=scene(self.parts).export(file_type='glb');reopened=trimesh.load(io.BytesIO(raw),file_type='glb',force='scene');iris=reopened.geometry['iris_L'];self.assertGreater(len(np.unique(iris.visual.vertex_colors,axis=0)),25)
    def test_finite_and_deterministic_eye(self):
        a,b=anime_eyes(self.d),anime_eyes(self.d)
        self.assertEqual(set(a),set(b))
        for k in a:
            self.assertTrue(np.isfinite(a[k].vertices).all());self.assertTrue(np.array_equal(a[k].vertices,b[k].vertices))
if __name__=='__main__':unittest.main()
