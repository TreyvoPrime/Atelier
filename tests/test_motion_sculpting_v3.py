import unittest
import numpy as np
from director.motion_sculpting_v3 import Graph, Material, MATERIALS, acceleration, sphere_guard, deform
from test_motion_sculpting_v2 import fixture

class GraphTests(unittest.TestCase):
    def setUp(self):
        self.g=Graph([MATERIALS['rigid'],MATERIALS['hair'],MATERIALS['light_cloth']],[(0,1,5),(1,2,20)],(0,)); self.d=np.array([[0.,0,0],[2,0,0],[0,0,0]])
    def test_transfer(self):
        s=self.g.reset()
        for _ in range(30): s=self.g.step(s,self.d,1/60)
        self.assertGreater(abs(s.x[2,0]),.001); np.testing.assert_array_equal(s.x[0],0)
    def test_zero(self):
        s=self.g.step(self.g.reset(),self.d,.1); s=self.g.step(s,self.d,.1,0); np.testing.assert_array_equal(s.x,0); np.testing.assert_array_equal(s.v,0)
    def test_replay(self):
        s=self.g.step(self.g.reset(),self.d,.1); a=self.g.step(s,self.d,.1); b=self.g.step(self.g.restore(self.g.checkpoint(s)),self.d,.1); np.testing.assert_array_equal(a.x,b.x)
    def test_exact_no_echo(self):
        s=self.g.reset(); a=self.g.step(s,self.d,.1,echo=False); b=self.g.step(self.g.step(s,self.d,.04,echo=False),self.d,.06,echo=False); np.testing.assert_allclose(a.x,b.x,atol=1e-12); np.testing.assert_allclose(a.v,b.v,atol=1e-12)
    def test_echo_differs(self):
        s=self.g.reset(); a=self.g.step(s,self.d,.05); b=self.g.step(s,self.d,.05,echo=False); self.assertGreater(np.max(abs(a.x-b.x)),1e-4)
    def test_energy(self):
        s=self.g.step(self.g.reset(),self.d,.1,echo=False); z=np.zeros_like(self.d)
        for _ in range(120):
            e=self.g.energy(s); s=self.g.step(s,z,1/60,echo=False); self.assertLessEqual(self.g.energy(s),e+1e-12)
        self.assertLess(np.max(abs(s.x)),1e-7)
    def test_long_bounded(self):
        s=self.g.reset()
        for i in range(600): s=self.g.step(s,self.d*100*(-1)**(i//10),1/60,3)
        self.assertTrue(np.isfinite(s.v).all()); self.assertTrue(np.all(np.linalg.norm(s.x,axis=1)<=self.g.params[:,4]+1e-12))
    def test_invalid(self):
        with self.assertRaises(ValueError): Graph([Material(),Material()],[(0,1,-1)])
        with self.assertRaises(ValueError): self.g.step(self.g.reset(),self.d,0)
    def test_material(self):
        g=Graph([MATERIALS['hair'],MATERIALS['heavy_cloth']],[]); s=g.step(g.reset(),np.ones((2,3)),.1); self.assertGreater(np.linalg.norm(s.x[0]-s.x[1]),.001)
    def test_acceleration(self):
        t=np.arange(10)*.1; p=np.zeros((10,1,3)); p[:,0,0]=t*t; np.testing.assert_allclose(acceleration(p,.1)[2:-2,0,0],2,atol=1e-12)
    def test_proxy(self):
        p=np.array([[-2.,0,0],[2,2,0]]); d=np.array([[4.,0,0],[0,0,1]]); a,n=sphere_guard(p,d,[([0,0,0],1)]); self.assertEqual(n,1); self.assertLess((p+a)[0,0],-1); np.testing.assert_array_equal(a[1],d[1])
    def test_mesh(self):
        f,p=fixture(); s=self.g.step(self.g.reset(),self.d,.1); ids=np.ones((len(p),1),int); q,r=deform(f,p,s,ids,np.ones_like(ids,float)); self.assertGreater(r['peak_m'],0); np.testing.assert_array_equal(q[f.lock],p[f.lock]); self.assertLessEqual(r['volume_change'],.04)
    def test_mesh_zero(self):
        f,p=fixture(); s=self.g.step(self.g.reset(),self.d,.1); q,r=deform(f,p,s,np.ones((len(p),1),int),np.ones((len(p),1)),intensity=0); np.testing.assert_array_equal(q,p)

if __name__=='__main__': unittest.main()
