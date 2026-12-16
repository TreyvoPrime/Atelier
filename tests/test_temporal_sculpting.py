import unittest, random, json
from animation.temporal_sculpting import Warp, plan, analyze, contact_drift, digest, solve

class TemporalTests(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(Warp(((0,0),(24,24))).samples(),tuple(float(i) for i in range(25)))
    def test_exact_anchors(self):
        w=Warp(((0,0),(4,2),(8,9),(12,12)))
        for x,y in w.anchors: self.assertAlmostEqual(w(x),y)
    def test_hold(self):
        w=Warp(((0,0),(3,2),(7,2),(10,9)))
        self.assertEqual([w(i) for i in range(3,8)],[2]*5)
    def test_monotone(self):
        r=random.Random(731)
        for _ in range(100):
            a=[(0,0)]
            for j in range(1,10): a.append((a[-1][0]+r.randint(1,8),a[-1][1]+r.randint(0,8)))
            w=Warp(tuple(a)); samples=[w(i/10) for i in range(a[-1][0]*10+1)]
            self.assertTrue(all(x<=y+1e-10 for x,y in zip(samples,samples[1:])))
    def test_invalid(self):
        for a in [((0,0),(1,-1)),((0,0),(0,1)),((0,0),(1,float('nan')))]:
            with self.assertRaises(ValueError): Warp(a)
    def test_source_immutable(self):
        t=[[i*.01] for i in range(25)]; d=digest(t)
        plan(t,Warp(((0,0),(24,24))))
        self.assertEqual(digest(t),d)
    def test_anchor_exposure(self):
        p=plan([[0]]*25,Warp(((0,0),(7,7),(24,24))),protected=(9,10,11))
        for i in (0,7,9,10,11,24): self.assertEqual(p['exposure'][i],i)
    def test_cadence(self):
        t=[[0]]*25; w=Warp(((0,0),(24,24)))
        for cap in (1,2,3):
            p=plan(t,w,max_exposure=cap)
            self.assertEqual(p['pose_updates'],(24+cap-1)//cap+1)
    def test_readability_bound(self):
        p=plan([[i*.1] for i in range(25)],Warp(((0,0),(24,24))),tolerance=.02)
        self.assertEqual(p['pose_updates'],25)
    def test_deterministic(self):
        t=[[i*.01] for i in range(25)]; w=Warp(((0,0),(24,24)))
        self.assertEqual(plan(t,w),plan(t,w))
    def test_json_roundtrip(self):
        p=plan([[0]]*25,Warp(((0,0),(24,24))))
        self.assertEqual(digest(p),digest(json.loads(json.dumps(p))))
    def test_contact_drift(self):
        p=plan([[1,2,0]]*25,Warp(((0,0),(24,24))),protected=range(5,9))
        self.assertEqual(contact_drift(p['poses'],5,8,(1,2,0)),0)
    def test_speed_limit(self):
        with self.assertRaises(ValueError): plan([[0]]*25,Warp(((0,0),(2,24))))
    def test_outside_source(self):
        with self.assertRaises(ValueError): plan([[0]]*25,Warp(((0,0),(25,25))))
    def test_analyzer(self):
        self.assertEqual(analyze([[0],[0],[1],[1]])['stationary'],[1,3])
    def test_bad_profile(self):
        with self.assertRaises(ValueError): plan([[0]]*25,Warp(((0,0),(24,24))),profile='bad')

    def test_solver_prefers_guide(self):
        t=[[i*.01] for i in range(25)]
        a=Warp(((0,0),(24,24))); b=Warp(((0,0),(12,6),(24,24)))
        result=solve(t,[a,b],b.samples())
        self.assertEqual(result['selected'],1)
    def test_solver_anchor_conflict(self):
        a=Warp(((0,0),(24,24))); b=Warp(((0,0),(12,6),(24,24)))
        r=solve([[i*.01] for i in range(25)],[a,b],b.samples(),anchors=((12,6),))
        self.assertEqual(r['selected'],1); self.assertEqual(len(r['rejected']),1)
    def test_solver_contact_gate(self):
        a=Warp(((0,0),(24,24))); b=Warp(((0,0),(12,6),(24,24)))
        t=[[min(i,6)*.01] for i in range(25)]
        r=solve(t,[a,b],b.samples(),contacts=((6,10,(.06,),1e-8),),protected=range(6,11))
        self.assertEqual(r['selected'],0); self.assertEqual(len(r['rejected']),1)
    def test_solver_infeasible(self):
        a=Warp(((0,0),(24,24)))
        self.assertEqual(solve([[0]]*25,[a],a.samples(),anchors=((12,4),))['status'],'infeasible')
    def test_invalid_reference(self):
        with self.assertRaises(ValueError): contact_drift([(1,2)],0,0,(1,))
    def test_invalid_cadence(self):
        with self.assertRaises(ValueError): plan([[0]]*25,Warp(((0,0),(24,24))),max_exposure=2.0)

if __name__=='__main__': unittest.main()
