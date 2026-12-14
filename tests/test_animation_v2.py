import unittest
from studio.motion_plan import plan, measure
from studio.acting_v2 import performance, visemes, damped_response

HUMAN={"L":(-.10,0,.10),"R":(.10,0,.10)}
QUAD={"FL":(-.14,-.45,.12),"FR":(.14,-.45,.12),"HL":(-.14,.45,.12),"HR":(.14,.45,.12)}

class MotionV2Tests(unittest.TestCase):
    def test_walk_contacts(self):
        p=plan([(0,0),(0,-2)],HUMAN,stop=145)
        self.assertEqual(p["frames"][0]["root"][:2],(0,0))
        self.assertEqual(p["frames"][-1]["root"][:2],(0,-2))
        self.assertLess(measure(p)["stance_drift_m"],1e-8)
        self.assertEqual(measure(p)["flight_fraction"],0)
    def test_run_flight(self):
        p=plan([(0,0),(0,-3)],HUMAN,gait="run",stop=145)
        self.assertGreater(measure(p)["flight_fraction"],0)
    def test_turn(self):
        p=plan([(0,0),(0,-1),(1,-2)],HUMAN,stop=181)
        self.assertAlmostEqual(p["frames"][-1]["root"][0],1)
        self.assertGreater(p["frames"][-1]["yaw"],p["frames"][0]["yaw"])
    def test_quadruped(self):
        for mode in ("wolf_walk","wolf_trot","horse_walk","horse_trot"):
            p=plan([(0,0),(0,-2)],QUAD,gait=mode,stop=145)
            self.assertEqual(set(p["frames"][50]["feet"]),set(QUAD))
            self.assertLess(measure(p)["stance_drift_m"],1e-8)
    def test_ground(self):
        p=plan([(0,0),(0,-1)],HUMAN,ground=lambda x,y:-y*.1)
        self.assertAlmostEqual(p["frames"][-1]["root"][2],.1)
    def test_bad_bindings(self):
        with self.assertRaises(ValueError):
            plan([(0,0),(0,-1)],HUMAN,gait="wolf_walk")
    def test_cue(self):
        rows=performance(1,49,cues=[{"channel":"brow","start":9,"end":41,"value":.8}])
        self.assertAlmostEqual(rows[20]["channels"]["brow"],.8)
        self.assertEqual(rows[8]["channels"]["brow"],0)
    def test_viseme(self):
        rows=visemes(1,20,[(3,8,"AA"),(9,15,"OO")])
        self.assertTrue(all(sum(r["channels"].values())<=1.000001 for r in rows))
        self.assertGreater(rows[7]["channels"]["AA"],rows[7]["channels"]["OO"])
    def test_spring(self):
        values=damped_response([10]*48+[0]*96)
        self.assertTrue(all(abs(v)<=20 for v in values))
        self.assertLess(abs(values[-1]),.01)
        self.assertGreater(values[10],0)
