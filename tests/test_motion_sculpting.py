import unittest
import numpy as np
from director.motion_sculpting import Rig, Genome, exp, log, mul, inv, fk, sculpt, analyse, silhouette, norm


def fixture(frames=121):
    r=Rig(('root','foot','torso','arm','hand','head'),(-1,0,0,2,3,2),np.array([[0,0,0],[0,0,-1],[0,0,.3],[.2,0,.25],[.45,0,0],[0,0,.45]]),np.array([0,0,.5,1,1,0]),np.array([0,0,.2,.5,.4,0]),(1,))
    t=np.linspace(0,4,frames); v=np.zeros((frames,6,3)); v[:,3,1]=.7*np.sin(2*np.pi*t); v[:,2,1]=.15*np.sin(np.pi*t); v[:,4,0]=.5*np.sin(3*np.pi*t); root=np.tile([0.,0.,1.],(frames,1)); return r,exp(v),root

class Tests(unittest.TestCase):
    def test_quaternion(self):
        v=np.array([[.2,.3,.4],[0.,0.,0.]])
        np.testing.assert_allclose(log(exp(v)),v,atol=1e-12)
        np.testing.assert_allclose(mul(exp(v),inv(exp(v))),[[1,0,0,0],[1,0,0,0]],atol=1e-12)
    def test_source_and_determinism(self):
        r,q,x=fixture(); saved=q.copy(); a,_=sculpt(r,q,x,30); b,_=sculpt(r,q,x,30)
        np.testing.assert_array_equal(q,saved); np.testing.assert_array_equal(a,b); self.assertGreater(np.max(abs(a-q)),.001)
    def test_identity_endpoints_and_lengths(self):
        r,q,x=fixture(); a,m=sculpt(r,q,x,30); p=m['positions']; np.testing.assert_allclose(a[:,5],q[:,5]); np.testing.assert_allclose(a[[0,-1]],q[[0,-1]])
        for i,j in enumerate(r.parents[1:],1): np.testing.assert_allclose(norm(p[:,i]-p[:,j]),norm(r.offsets[i]),atol=1e-10)
    def test_contacts(self):
        r,q,x=fixture(); a,m=sculpt(r,q,x,30); self.assertEqual(m['contact_samples'],len(q)); self.assertLess(m['max_contact_drift_m'],1e-9)
    def test_profiles(self):
        r,q,x=fixture(); a,_=sculpt(r,q,x,30,Genome(.3)); b,_=sculpt(r,q,x,30,Genome(1.5)); self.assertGreater(np.max(abs(a-b)),.001)
    def test_zero_intensity(self):
        r,q,x=fixture(); a,_=sculpt(r,q,x,30,Genome(0)); np.testing.assert_allclose(a,q,atol=1e-12)
    def test_invalid(self):
        r,q,x=fixture(); q[0,0]=0
        with self.assertRaises(ValueError): sculpt(r,q,x,30)
    def test_sign_invariance(self):
        r,q,x=fixture(); a,_=sculpt(r,q,x,30); q[::2]*=-1; b,_=sculpt(r,q,x,30); np.testing.assert_allclose(abs(np.sum(a*b,axis=-1)),1,atol=1e-10)
    def test_bounds(self):
        r,q,x=fixture(); a,_=sculpt(r,q,x,30,Genome(2,10,2)); self.assertTrue(np.all(norm(log(mul(inv(q),a)))<=r.limits+1e-10))
    def test_diagnostics(self):
        r,q,x=fixture(); m=analyse(r,q,x,30); self.assertEqual(m['angular_velocity'].shape,(len(q)-1,6,3)); self.assertEqual(silhouette(m['positions'],[1,0,0],[0,0,1])['extent'].shape,(len(q),2))

if __name__=='__main__': unittest.main()
