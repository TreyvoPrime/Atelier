import unittest
import numpy as np
from director.motion_sculpting_v2 import Field,Material,length


def mesh(rows=16, cols=24):
    # Closed, outward-oriented cylindrical test shell, with two cap centres.
    z=np.linspace(0,1,rows); a=np.arange(cols)*2*np.pi/cols
    v=np.stack(np.broadcast_arrays(.22*np.cos(a)[None,:],.22*np.sin(a)[None,:],z[:,None]),axis=-1).reshape(-1,3)
    f=[]
    for i in range(rows-1):
        for j in range(cols):
            k=i*cols+j; l=i*cols+(j+1)%cols; f.extend([(k,l,k+cols),(l,l+cols,k+cols)])
    n=len(v); v=np.vstack((v,[0,0,0],[0,0,1]))
    for j in range(cols):
        k=(j+1)%cols; f.extend([(n,k,j),(n+1,n-cols+j,n-cols+k)])
    return v,np.array(f)


def fixture(rows=16,cols=24,mat=None):
    v,f=mesh(rows,cols); n=len(v); lock=v[:,2]>.8
    w=np.clip(v[:,2],0,1); mix=np.stack((1-w,w),axis=1)
    field=Field(v,f,np.zeros((n,1),int),np.ones((n,1)),[mat or Material(.08,.12,.15,.08,1),Material(.025,.04,.05,.12,.5)],mix,lock)
    return field,v


def target(field,v,intensity=1):
    return field.target(v,[[0,0,.4]],[[1.2,0,0]],[[0,1.8,0]],intensity)


class MeshTests(unittest.TestCase):
    def test_closed(self):
        f,v=fixture(); self.assertTrue(f.closed); self.assertGreater(f._geometry(v)[3],0)
    def test_zero(self):
        f,v=fixture(); np.testing.assert_array_equal(target(f,v,0),0)
    def test_lock_and_bound(self):
        f,v=fixture(); d=target(f,v,3); self.assertGreater(length(d).max(),.01); np.testing.assert_array_equal(d[f.lock],0); self.assertTrue(np.all(length(d)<=f.params[:,2]+1e-12))
    def test_source_and_repeat(self):
        f,v=fixture(); before=v.copy(); a,m=f.guard(v,target(f,v)); b,n=f.guard(v,target(f,v)); np.testing.assert_array_equal(a,b); np.testing.assert_array_equal(v,before); self.assertEqual(m,n)
    def test_volume_and_edges(self):
        f,v=fixture(); q,m=f.guard(v,target(f,v,3)); self.assertLessEqual(m['volume_change'],.04); self.assertLessEqual(m['edge_change'],.25); self.assertGreaterEqual(m['min_area_ratio'],.5); self.assertGreater(m['peak_m'],0)
    def test_backtracking(self):
        f,v=fixture(); d=np.zeros_like(v); d[1]=[.15,0,0]; _,m=f.guard(v,d,edge_limit=.03); self.assertLess(m['scale'],1)
    def test_ground(self):
        f,v=fixture(); d=np.tile([0,0,-.1],(len(v),1)); q,m=f.guard(v,d,ground=0); self.assertGreaterEqual(q[:,2].min(),-1e-8)
    def test_temporal_rate(self):
        f,v=fixture(); z=np.zeros_like(v); d=target(f,v); one=f.recover(z,z,d,.1); half=f.recover(z,z,d/2,.05); two=f.recover(half,d/2,d,.05); np.testing.assert_allclose(one,two,atol=1e-12)
    def test_recovery(self):
        f,v=fixture(); d=target(f,v); z=np.zeros_like(v); a=f.recover(d,z,z,2); self.assertLess(length(a).max(),1e-7)
    def test_blend(self):
        f,v=fixture(); free=~f.lock; near=free & (v[:,2]>.7); far=v[:,2]<.2; self.assertLess(f.params[near,4].mean(),f.params[far,4].mean())
    def test_invalid_driver(self):
        f,v=fixture(); self.assertRaises(ValueError,f.target,v,[[0,0,0]],[[np.nan,0,0]],[[0,0,0]])
    def test_degenerate(self):
        f,v=fixture(); v[1]=v[0]; self.assertRaises(ValueError,f.guard,v,np.zeros_like(v))
    def test_open_volume_unknown(self):
        v,f=mesh(); field=Field(v,f[:-1],np.zeros((len(v),1),int),np.ones((len(v),1)),[Material()],np.ones((len(v),1)),np.zeros(len(v),bool)); self.assertFalse(field.closed); self.assertIsNone(field.guard(v,np.zeros_like(v))[1]['volume_change'])
    def test_root_relative_input(self):
        f,v=fixture(); offset=np.array([4.,-2.,3.]); a=target(f,v); b=f.target(v+offset,[[4,-2,3.4]],[[1.2,0,0]],[[0,1.8,0]]); np.testing.assert_allclose(a,b,atol=1e-12)
    def test_invalid_dt(self):
        f,v=fixture(); z=np.zeros_like(v); self.assertRaises(ValueError,f.recover,z,z,z,0)



class StepTests(unittest.TestCase):
    def test_feedback_and_hard_bypass(self):
        f,v=fixture(); z=np.zeros_like(v)
        p,state,prev,r=f.step(v,[[0,0,.4]],[[1.2,0,0]],[[0,1.8,0]],z,z,.1,3,edge_limit=.02)
        np.testing.assert_array_equal(state,p-v); self.assertLessEqual(r['edge_change'],.02)
        p,state,prev,r=f.step(v,[[0,0,.4]],[[1.2,0,0]],[[0,1.8,0]],state,prev,.1,0)
        np.testing.assert_array_equal(p,v); np.testing.assert_array_equal(state,0); np.testing.assert_array_equal(prev,0)
    def test_feedback_locks(self):
        f,v=fixture(); z=np.zeros_like(v)
        p,state,prev,r=f.step(v,[[0,0,.4]],[[1.2,0,0]],[[0,1.8,0]],z,z,.1)
        np.testing.assert_array_equal(p[f.lock],v[f.lock]); self.assertGreater(r['peak_m'],0)

if __name__=="__main__": unittest.main()
