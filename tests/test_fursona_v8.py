import unittest,json,hashlib,tempfile
from pathlib import Path
import numpy as np
from studio import fursona_v8 as v8,fursona_v7 as v7,fursona_v7_rig as r7
class V8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gs=[v8.Genome('black_wolf','black_wolf'),v8.Genome('phoenix','phoenix',element='fire')];cls.base=[v7.build(g.species) for g in cls.gs];cls.assets=[v8.refine(a,g) for a,g in zip(cls.base,cls.gs)]
    def test_geometry(self):
        for a in self.assets:self.assertEqual(a.audit()['nonmanifold_edges'],0)
    def test_binding_and_pose(self):
        for a,b in zip(self.assets,self.base):
            v,f,_=a.mesh();bones,w=v8.binding(a);self.assertTrue(np.allclose(w.sum(1),1));self.assertTrue(np.all(w>=0));self.assertTrue(np.allclose(v8.pose(v,bones,w,{}),v));_,old=r7.review(b);p=v8.pose(v,bones,w,old['sample_angles_degrees']);self.assertLess(v8.stretch(v,f,p)['max'],old['diagnostics']['edge_stretch_max']);self.assertLess(v8.stretch(v,f,p)['max'],1.5)
    def test_motion_loop(self):
        for a in self.assets:
            v,f,_=a.mesh();bones,w=v8.binding(a)
            for clip in v8.MOTIONS[a.name]:
                self.assertTrue(np.allclose(v8.pose(v,bones,w,v8.motion(a.name,clip,0)),v8.pose(v,bones,w,v8.motion(a.name,clip,1))));self.assertTrue(np.isfinite(v8.pose(v,bones,w,v8.motion(a.name,clip,.25))).all())
    def test_lod(self):
        for a in self.assets:
            b=v8.lod(a);self.assertLess(b.audit()['triangles'],a.audit()['triangles'])
    def test_aura(self):
        for g,a in zip(self.gs,self.assets):
            m=a.mesh();x=v8.aura(g,m,'natural');self.assertFalse(x['particles']);self.assertFalse(any(x['vertex_emission']));self.assertEqual(v8.aura(g,m,'awakened',.3),v8.aura(g,m,'awakened',.3));self.assertNotEqual(v8.aura(g,m,'awakened',.3),v8.aura(g,m,'awakened',.6))
    def test_recipe_population(self):
        p=v8.population(self.gs);self.assertEqual(len(p['instances']),111);self.assertEqual(p['unique_recipes'],2);self.assertEqual(len({x['id'] for x in p['instances']}),111);self.assertEqual(p['instances'],v8.population(self.gs)['instances']);self.assertEqual(self.gs[0].key,v8.Genome('black_wolf','black_wolf').key)
        with self.assertRaises(ValueError):v8.Genome('../x','black_wolf')
    def test_bundle(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'wolf';m=v8.bundle(self.gs[0],self.assets[0],out);self.assertFalse(m['production_approved']);self.assertEqual(m['schema'],'atelier.asset/0.1');self.assertEqual(m['revision'],v8.digest(m['files']));self.assertTrue(all(hashlib.sha256((out/k).read_bytes()).hexdigest()==h for k,h in m['files'].items()))
if __name__=='__main__':unittest.main()
