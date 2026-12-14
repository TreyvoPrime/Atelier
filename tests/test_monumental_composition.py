import unittest
from forge.monumental_composition import column,arch_segments,mesh_audit,compose

class MonumentTests(unittest.TestCase):
    def test_column_mesh(self):
        m=mesh_audit(*column(3,.2))
        self.assertTrue(m['closed'] and m['oriented']); self.assertGreater(m['volume'],0)
    def test_arch_meshes(self):
        for v,f in arch_segments(3,1.5,.2,.4):
            m=mesh_audit(v,f)
            self.assertTrue(m['closed'] and m['oriented']); self.assertGreater(m['volume'],0)
            self.assertTrue(all((x/1.5)**2+(z/1.5)**2>=1-1e-8 for x,y,z in v))
    def test_composition(self):
        p=compose({'id':'hall','width_m':32,'depth_m':18})
        self.assertEqual(len(p['masses']),3); self.assertEqual(len(p['galleries']),2)
        spans=sorted((m['center'][0]-m['width']/2,m['center'][0]+m['width']/2) for m in p['masses'])
        self.assertTrue(all(a[1]<b[0] for a,b in zip(spans,spans[1:])))
        self.assertAlmostEqual(spans[0][0],-16); self.assertAlmostEqual(spans[-1][1],16)
    def test_small_parcel(self):
        with self.assertRaises(ValueError): compose({'id':'hall','width_m':14,'depth_m':12})
