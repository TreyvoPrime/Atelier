"""Adversarial synthetic tests: exercise nontrivial contact chains and rollback."""
import unittest
import numpy as np
from director.motion_sculpting import Rig, Genome, exp, fk, sculpt, norm, proxy_overlap


class ConstraintTests(unittest.TestCase):
    def test_planted_foot_locks_moving_ancestor(self):
        # A source root trajectory compensates the swinging hip so the foot
        # stays exactly planted. The independent arm remains free to sculpt.
        frames=61
        rig=Rig(('root','hip','foot','arm','hand'),(-1,0,1,0,3),np.array([[0,0,0],[0,0,0],[0,0,-1],[0,0,.3],[.6,0,0]]),np.array([0,1,0,1,0]),np.array([0,.5,0,.5,0]),(2,))
        v=np.zeros((frames,5,3)); t=np.linspace(0,2,frames)
        v[:,1,1]=.35*np.sin(2*np.pi*t); v[:,3,1]=.7*np.sin(3*np.pi*t)
        q=exp(v); p,_=fk(rig,q,np.zeros((frames,3))); root=-p[:,2]
        free,_=sculpt(Rig(rig.names,rig.parents,rig.offsets,rig.weights,rig.limits),q,root,30)
        self.assertGreater(np.max(abs(free[:,1]-q[:,1])),.001)
        a,m=sculpt(rig,q,root,30)
        self.assertEqual(m['contact_samples'],frames)
        np.testing.assert_allclose(a[:,1],q[:,1],atol=1e-12)
        self.assertGreater(np.max(abs(a[:,3]-q[:,3])),.001)
        self.assertLess(m['max_contact_drift_m'],1e-9)

    def test_proxy_overlap_reduces_exaggeration(self):
        r=Rig(('root','arm','tip','obstacle'),(-1,0,1,0),np.array([[0,0,0],[0,0,1],[1,0,0],[np.cos(.8),0,1-np.sin(.8)]]),np.array([0,1,0,0]),np.array([0,1,0,0]),(),(0.,0.,.12,.12))
        v=np.zeros((5,4,3)); v[2,1,1]=.5; q=exp(v); root=np.zeros((5,3))
        a,m=sculpt(r,q,root,30,Genome(1,1,1))
        self.assertLess(m['scale'],1.)
        p,_=fk(r,a,root); baseline,_=fk(r,q,root)
        self.assertTrue(np.all(proxy_overlap(r,p)<=proxy_overlap(r,baseline)+.003))

    def test_static_motion_unchanged(self):
        r=Rig(('root','arm'),(-1,0),np.array([[0,0,0],[1,0,0]]),np.ones(2),np.ones(2))
        v=np.zeros((20,2,3)); v[:,1,1]=.7; q=exp(v); root=np.zeros((20,3))
        a,m=sculpt(r,q,root,30,Genome(2,10,2)); np.testing.assert_allclose(a,q,atol=1e-12)
        self.assertLess(m['max_rotation_deg'],1e-9)

    def test_bad_hierarchy_rejected(self):
        r=Rig(('root','child'),(-1,1),np.zeros((2,3)),np.ones(2),np.ones(2))
        with self.assertRaises(ValueError): sculpt(r,exp(np.zeros((3,2,3))),np.zeros((3,3)),30)

    def test_invalid_profile_rejected(self):
        r=Rig(('root','child'),(-1,0),np.zeros((2,3)),np.ones(2),np.ones(2))
        with self.assertRaises(ValueError): sculpt(r,exp(np.zeros((3,2,3))),np.zeros((3,3)),30,Genome(radius=0))


if __name__=='__main__': unittest.main()
