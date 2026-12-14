import unittest
from collections import Counter
from forge.roof_profiles import profiled_roof


class RoofProfileTests(unittest.TestCase):
    def test_closed_oriented_shells(self):
        for kind in ('mansard','gambrel'):
            for width,depth in ((6,8),(8,6),(6,6)):
                vertices,faces=profiled_roof(kind,width,depth,2.6)
                edges=Counter(); oriented=Counter(); volume=0.
                for f,material in faces:
                    self.assertEqual(len(f),len(set(f)))
                    for i,j in zip(f,f[1:]+f[:1]):
                        edges[tuple(sorted((i,j)))]+=1; oriented[(i,j)]+=1
                    a=vertices[f[0]]
                    for i in range(1,len(f)-1):
                        b,c=vertices[f[i]],vertices[f[i+1]]
                        volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
                self.assertTrue(all(n==2 for n in edges.values()))
                self.assertTrue(all(oriented[(j,i)]==n for (i,j),n in oriented.items()))
                self.assertGreater(volume,0)
                self.assertAlmostEqual(max(v[2] for v in vertices),2.6)
                self.assertAlmostEqual(max(v[0] for v in vertices)-min(v[0] for v in vertices),width)
                self.assertAlmostEqual(max(v[1] for v in vertices)-min(v[1] for v in vertices),depth)
    def test_mansard_two_slopes(self):
        v,f=profiled_roof('mansard',8,6,3)
        self.assertEqual(len({p[2] for p in v}),3)
        self.assertEqual(sum(mat==0 for _,mat in f),9)
    def test_invalid(self):
        with self.assertRaises(ValueError): profiled_roof('flat',5,6,2)
