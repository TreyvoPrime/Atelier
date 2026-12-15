import copy
import unittest
from director.actors_guilde_v2 import compile_performance, VERSION, angles, gaze_solution, EMOTIONS
from director.actors_guilde_blender import validate_plan


def scene():
    def actor(profile, x):
        return {'profile':profile,'head':[[1,[x,0,1.6]],[120,[x,0,1.6]]], 'eyes':[[-.03,.05,0],[.03,.05,0]],'heading':0,'initial':{'sadness':.6},'events':[], 'speech':{'source':'none','intervals':[]}}
    a=actor('reserved',0); b=actor('warm',.5)
    a['events']=[{'frame':1,'internal':{'sadness':.8,'determination':.7},'external':{'determination':.8},'gaze':'point','intent':'speak','still':False},{'frame':61,'internal':{'sadness':.8,'affection':.5},'external':{'affection':.5},'gaze':'point','intent':'reflect','still':True}]
    a['speech']={'source':'authored','intervals':[[10,20,'PP'],[21,35,'AA'],[36,45,'OO']]}
    b['events']=[{'frame':30,'internal':{'concern':.7},'external':{'concern':.7},'gaze':'point','intent':'react','still':False}]
    return {'version':VERSION,'fps':24,'frames':120,'actors':{'A':a,'B':b},'targets':{'point':[[1,[1,3,1.6]],[120,[1,3,1.6]]]}}

class Tests(unittest.TestCase):
    def setUp(self): self.s=scene(); self.p=compile_performance(self.s)
    def a(self): return self.p['actors']['A']['samples']
    def test_deterministic(self): self.assertEqual(self.p,compile_performance(copy.deepcopy(self.s)))
    def test_persistence(self): self.assertGreater(self.a()[60]['emotion']['sadness'],.75)
    def test_mixed(self): self.assertGreater(self.a()[30]['emotion']['determination'],.65); self.assertGreater(self.a()[30]['emotion']['sadness'],.75)
    def test_subtext(self): self.assertGreater(self.a()[30]['emotion']['sadness'],self.a()[30]['controls']['mouthFrown'])
    def test_delayed_listener(self):
        b=self.p['actors']['B']['samples']; self.assertEqual(b[29]['target'],None); self.assertEqual(b[36]['target'],'point')
    def test_visemes(self): self.assertGreater(self.a()[26]['controls']['jawOpen'],.6); self.assertGreater(self.a()[39]['controls']['mouthFunnel'],.7); self.assertEqual(self.a()[79]['controls']['jawOpen'],0)
    def test_silent_listener(self): self.assertTrue(all(x['controls']['jawOpen']==0 for x in self.p['actors']['B']['samples']))
    def test_still(self): self.assertLess(max(abs(x['controls']['breath']) for x in self.a()[90:]),.02)
    def test_eye_lead(self): self.assertGreater(self.a()[0]['gaze_degrees']['eyeL_yaw'],self.a()[0]['gaze_degrees']['head_yaw'])
    def test_gaze_convergence(self): self.assertNotEqual(self.a()[50]['gaze_degrees']['eyeL_yaw'],self.a()[50]['gaze_degrees']['eyeR_yaw'])
    def test_angles(self): self.assertEqual(angles([0,0,0],[1,1,0],0),(45.,0.)); self.assertEqual(gaze_solution([0,0,0],[0,1,0],0),((0.,0.),(0.,0.)))
    def test_limit(self): self.assertLessEqual(abs(gaze_solution([0,0,0],[0,-1,0],0)[0][0]),55)
    def test_reject_nan(self): self.s['actors']['A']['initial']['sadness']=float('nan'); self.assertRaises(ValueError,compile_performance,self.s)
    def test_reject_overlap(self): self.s['actors']['A']['speech']['intervals'].append([40,55,'AA']); self.assertRaises(ValueError,compile_performance,self.s)
    def test_reject_unknown_gaze(self): self.s['actors']['A']['events'][0]['gaze']='missing'; self.assertRaises(ValueError,compile_performance,self.s)
    def test_reject_short_track(self): self.s['targets']['point'].pop(); self.assertRaises(ValueError,compile_performance,self.s)
    def test_digest(self): validate_plan(self.p); self.p['frames']=121; self.assertRaises(ValueError,validate_plan,self.p)
    def test_bounds(self):
        for a in self.p['actors'].values():
            self.assertEqual(set(a['terminal']),set(EMOTIONS))
            for s in a['samples']: self.assertTrue(all(-1<=v<=1 for v in s['controls'].values()))

if __name__=='__main__': unittest.main()
