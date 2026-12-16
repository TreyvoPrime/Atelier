import unittest
import numpy as np
from studio.pose_intelligence import pose,face,pose_diagnostics,POSES,pelvis_reach_drop
from studio.performance_contrast import sample
class PoseTests(unittest.TestCase):
    def test_finite_bounded(self):
        for t in np.linspace(0,8,241):
            p=pose(t);self.assertTrue(np.isfinite(list(p.values())).all());self.assertTrue(0<=p['left']<=1 and 0<=p['right']<=1);self.assertTrue(all(0<=v<=1 for v in face(t).values()))
    def test_preserves_energy_and_foot_schedule(self):
        for t in np.linspace(0,8,61):
            for k in ('energy','step','return_step','phoenix'):self.assertEqual(pose(t)[k],sample(t)[k])
    def test_disabled_pose(self):
        for t in [0,.88,1.48,2.32,4.03,8]:
            for k in ('shift','left','right','energy','yaw'):self.assertEqual(pose(t,0)[k],sample(t)[k])
            self.assertEqual(max(face(t,0).values()),0)
    def test_seconds_invariant(self):
        for frame in range(241):self.assertEqual(pose(frame/30),pose((frame*2)/60))
    def test_blink_and_gaze(self):
        self.assertEqual(face(1.28)['blink'],1);self.assertEqual(face(1.28)['squint'],0)
        for t in np.linspace(0,8,101):
            f=face(t);self.assertEqual(f['gaze_left']*f['gaze_right'],0);self.assertEqual(f['gaze_up']*f['gaze_down'],0)
    def test_bounds_invalid(self):
        for t,s in [(float('nan'),1),(1,-.2),(1,1.1)]:
            with self.assertRaises(ValueError):pose(t,s)
            with self.assertRaises(ValueError):face(t,s)
    def test_pose_diagnostics(self):
        d=pose_diagnostics(dict(hips=[0,0,1],head=[.1,0,2],hand_L=[-1,0,1],hand_R=[1,0,1],foot_L=[-.2,0,0],foot_R=[.2,0,0]));self.assertEqual(d['pelvis_outside_lateral_support_m'],0);self.assertEqual(d['hand_separation_m'],2)
    def test_reach_drop(self):
        h=np.array([[-.1,0,.83],[.1,0,.81]]);f=np.array([[-.1,0,0],[.1,0,0]]);l=[[.4,.4],[.4,.4]];d=pelvis_reach_drop(h,f,l);self.assertAlmostEqual(d,.031);self.assertLessEqual(np.linalg.norm((h-[0,0,d])-f,axis=1).max(),.8)
        with self.assertRaises(ValueError):pelvis_reach_drop(h,f+[2,0,0],l)
    def test_key_continuity(self):
        for t in POSES[1:-1,0]:
            a,b=pose(t-1e-6),pose(t+1e-6);self.assertLess(abs(a['lean']-b['lean']),1e-5)
if __name__=='__main__':unittest.main()
