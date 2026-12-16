import unittest, math, random
from animation.temporal_sculpting_v2 import analyze, sculpt, slerp, rotation_track
from animation.temporal_sculpting import digest

def motion(start=25):
    return [(min(1,max(0,(i-start)/25))**2,) for i in range(97)]

class V2(unittest.TestCase):
    def test_phases(self):
        a=analyze(motion()); self.assertIn('rest',a['phases']); self.assertIn('peak',a['phases'])
    def test_auto(self):
        p=sculpt(motion())['plan']; self.assertGreater(max(abs(i-t) for i,t in enumerate(p['source_frames'])),3)
    def test_content(self):
        self.assertNotEqual(sculpt(motion(5))['plan']['source_frames'],sculpt(motion(40))['plan']['source_frames'])
    def test_repeat(self): self.assertEqual(sculpt(motion()),sculpt(motion()))
    def test_immutable(self):
        t=motion(); d=digest(t); sculpt(t); self.assertEqual(d,digest(t))
    def test_signature(self): self.assertNotEqual(sculpt(motion(),'Rosery')['plan']['source_frames'],sculpt(motion(),'Flamora')['plan']['source_frames'])
    def test_anchors(self):
        p=sculpt(motion(),anchors=((35,40),),protected=(18,))['plan']; self.assertEqual(p['source_frames'][35],40); self.assertEqual(p['exposure'][18],18)
    def test_invalid_anchors(self):
        with self.assertRaises(ValueError): sculpt(motion(),anchors=((30,50),(40,20)))
    def test_contact(self):
        r=sculpt(motion(),contacts=((0,96,(3,),0),)); self.assertEqual(r['status'],'infeasible')
    def test_weights(self):
        t=[(x[0],y[0]) for x,y in zip(motion(5),motion(40))]; self.assertNotEqual(sculpt(t,screen_weights=(1,0))['plan']['source_frames'],sculpt(t,screen_weights=(0,1))['plan']['source_frames'])
    def test_zero_strength(self):
        p=sculpt(motion(),strength=0)['plan']; self.assertEqual(p['source_frames'],list(range(97))); self.assertEqual(p['pose_updates'],97)
    def test_flat(self): self.assertEqual(sculpt([(0,)]*30)['status'],'feasible')
    def test_invalid_inputs(self):
        for kwargs in ({'strength':float('nan')},{'screen_weights':[0]},{'signature':'bad'}):
            with self.assertRaises(ValueError): sculpt(motion(),**kwargs)
    def test_slerp(self):
        q=slerp((1,0,0,0),(0,0,0,1),.5); self.assertAlmostEqual(q[0],math.sqrt(.5)); self.assertAlmostEqual(sum(v*v for v in q),1)
    def test_antipodal(self): self.assertEqual(slerp((1,0,0,0),(-1,0,0,0),.5),(1,0,0,0))
    def test_field(self):
        q=[(math.cos(i/10),0,0,math.sin(i/10)) for i in range(30)]; a=rotation_track(q,range(30)); b=rotation_track(q,range(30),offset=2); self.assertNotEqual(a,b); self.assertEqual(a[0],b[0]); self.assertEqual(a[-1],b[-1])
    def test_protected_field(self):
        with self.assertRaises(ValueError): rotation_track([(1,0,0,0)]*3,[0,1,2],1,protected=(1,))
    def test_reverse_clock(self):
        with self.assertRaises(ValueError): rotation_track([(1,0,0,0)]*3,[1,1,1],2)
    def test_random(self):
        r=random.Random(12)
        for _ in range(10):
            t=[(r.random(),r.random()) for _ in range(30)]; p=sculpt(t)['plan']; self.assertTrue(all(0<=y-x<=3.0000001 for x,y in zip(p['source_frames'],p['source_frames'][1:])))
if __name__=='__main__': unittest.main()
