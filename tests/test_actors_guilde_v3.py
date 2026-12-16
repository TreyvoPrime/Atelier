import copy
import unittest
from director.actors_guilde_v3 import compile_motion, inspect, two_bone, norm, sub, VERSION


def scene():
    return {'version':VERSION,'fps':24,'frames':144,'actors':{'Kordian':{'origin':[0,0,0],'heading':0,'stance':.24,'stride':.35,'clearance':.06,'walks':[{'start':1,'end':72,'distance':1.2}],'arms':{'R':{'shoulder':[.2,0,1.4],'rest':[.3,.1,1.05],'pole':[1,0,-1],'upper':.32,'lower':.30}},'reaches':[{'side':'R','start':80,'arrive':95,'release':115,'end':135,'target':[.35,1.55,1.25]}]}}}

class MotionTests(unittest.TestCase):
    def setUp(self): self.s=scene(); self.p=compile_motion(self.s); self.a=self.p['actors']['Kordian']['samples']
    def test_reproducible(self): self.assertEqual(self.p,compile_motion(copy.deepcopy(self.s)))
    def test_frame_coverage(self): self.assertEqual([x['frame'] for x in self.a],list(range(1,145)))
    def test_destination(self): self.assertAlmostEqual(self.a[71]['root'][1],1.2); self.assertEqual(self.a[71]['root'],self.a[-1]['root'])
    def test_support(self): self.assertEqual(inspect(self.p)['actors']['Kordian']['unsupported_frames'],0)
    def test_plant_drift(self): self.assertEqual(inspect(self.p)['actors']['Kordian']['max_consecutive_plant_target_drift_m'],0)
    def test_clearance(self): self.assertGreater(max(x['feet']['L']['target'][2] for x in self.a),.04)
    def test_hand_contact(self): self.assertEqual(self.a[99]['hands']['R']['target'],[.35,1.55,1.25]); self.assertEqual(inspect(self.p)['actors']['Kordian']['hand_contact_intent_frames'],21)
    def test_limb_lengths(self):
        h=self.a[99]['hands']['R']; self.assertAlmostEqual(norm(sub(h['elbow'],h['shoulder'])),.32); self.assertAlmostEqual(norm(sub(h['target'],h['elbow'])),.30)
    def test_recover(self): self.assertAlmostEqual(self.a[134]['hands']['R']['target'][1],1.3)
    def test_unreachable(self): self.s['actors']['Kordian']['reaches'][0]['target']=[10,0,0]; self.assertRaises(ValueError,compile_motion,self.s)
    def test_too_fast(self): self.s['actors']['Kordian']['walks'][0]['end']=5; self.assertRaises(ValueError,compile_motion,self.s)
    def test_duplicate_reach(self): self.s['actors']['Kordian']['reaches']*=2; self.assertRaises(ValueError,compile_motion,self.s)
    def test_candidate_contract(self): self.assertEqual(self.p['actors']['Kordian']['contact_motion_candidates'][0]['travel'],[0.,1.2,0.])
    def test_tamper(self): self.p['frames']=10; self.assertRaises(ValueError,inspect,self.p)
    def test_degenerate_pole(self): self.assertRaises(ValueError,two_bone,[0,0,0],[0,0,.4],[0,0,1],.3,.3)
    def test_expression_pair(self):
        from director.actors_guilde_v2 import compile_performance, VERSION as V2
        a={'profile':'reserved','head':[[1,[0,0,1.6]],[144,[0,0,1.6]]],'eyes':[[-.03,0,0],[.03,0,0]],'heading':0,'initial':{},'events':[],'speech':{'source':'none','intervals':[]}}
        p=compile_performance({'version':V2,'fps':24,'frames':144,'actors':{'Kordian':a},'targets':{}})
        self.assertEqual(compile_motion(self.s,p)['expression_fingerprint'],p['fingerprint'])
        self.s['fps']=30; self.assertRaises(ValueError,compile_motion,self.s,p)

if __name__=='__main__': unittest.main()
