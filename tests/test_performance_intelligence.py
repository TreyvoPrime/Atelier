import copy
import json
import unittest

from director.performance_intelligence import (
    VERSION, compile_graph, inspect, legacy_projection, profile, _choose,
    _claims, state, approach,
)
from director.actors_guilde_blender import validate_plan

N=144

def beat(f, internal=None, visible=None, intents=None, attention=None, react=False, overrides=None):
    return {'frame':f,'internal':internal or {},'visible':visible or {},
            'intents':intents or {'listen':1.},'attention':attention or {},
            'react':react,'overrides':overrides or {}}

def actor(x=0, heading=0, dna=None, beats=None, speech=None):
    return {'dna':dna or {},'head':[[1,[x,0,1.5]],[N,[x,0,1.5]]],
        'eyes':[[-.03,.04,0],[.03,.04,0]],'heading':heading,'initial':{},
        'beats':beats or [],'speech':{'source':'authored' if speech else 'none','intervals':speech or []}}

def graph():
    a=actor(dna={'reaction':.25,'recovery':2.,'leakage':.4},
            beats=[beat(24,{'sadness':.9,'uncertainty':.8},{'sadness':.5},
                        {'react':1.,'conceal':.4},{'letter':.9},True),
                   beat(72,{}, {}, {'reflect':1.},{'letter':.9})])
    b=actor(x=1,dna={'reaction':.1,'expressivity':1.2,'recovery':.4},
            beats=[beat(24,{'sadness':.9,'uncertainty':.8},{'sadness':.5},
                        {'react':1.,'conceal':.4},{'letter':.9},True),
                   beat(72,{}, {}, {'reflect':1.},{'letter':.9})])
    return {'version':VERSION,'fps':24,'frames':N,'actors':{'a':a,'b':b},
            'targets':{'letter':[[1,[.5,2,1.2]],[N,[.5,2,1.2]]]}}

class TestPerformanceIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=graph()
        cls.plan=compile_graph(cls.spec)
        cls.a=cls.plan['actors']['a']['samples']
        cls.b=cls.plan['actors']['b']['samples']

    def test_determinism(self):
        self.assertEqual(self.plan,compile_graph(copy.deepcopy(self.spec)))
    def test_serialization(self):
        self.assertEqual(self.plan,json.loads(json.dumps(self.plan)))
    def test_delay(self):
        self.assertEqual(self.a[28]['emotion']['sadness'],0)
        self.assertGreater(self.a[29]['emotion']['sadness'],0)
        self.assertGreater(self.b[25]['emotion']['sadness'],0)
    def test_inertia(self):
        self.assertGreater(self.a[90]['emotion']['sadness'],self.b[90]['emotion']['sadness'])
        self.assertGreater(self.a[90]['emotion']['sadness'],self.a[-1]['emotion']['sadness'])
    def test_distinct_performances(self):
        self.assertNotEqual([s['controls'] for s in self.a],[s['controls'] for s in self.b])
    def test_hidden_emotion(self):
        self.assertGreater(self.a[59]['emotion']['sadness'],self.a[59]['visible']['sadness'])
    def test_gaze(self):
        self.assertEqual(self.a[60]['target'],'letter')
        for row in self.a:
            for k,v in row['gaze_degrees'].items():
                self.assertLessEqual(abs(v),55 if k=='head_yaw' else 32)
    def test_attention_hysteresis(self):
        self.assertEqual(_choose({'x':.5,'y':.6},'x',30,12),'x')
        self.assertEqual(_choose({'x':.5,'y':.9},'x',30,12),'y')
        self.assertIsNone(_choose({},'x',0,12))
    def test_speech_owner(self):
        r=graph()
        r['actors']['a']['speech']={'source':'authored','intervals':[[30,40,'AA']]}
        p=compile_graph(r)
        self.assertGreater(p['actors']['a']['samples'][34]['controls']['jawOpen'],0)
        self.assertEqual(p['actors']['a']['samples'][34]['owners']['jawOpen'],'speech')
    def test_social_listening(self):
        r=graph()
        r['actors']['a']=actor(beats=[beat(1,intents={'listen':1.})])
        r['actors']['b']=actor(x=.5,speech=[[24,70,'AA']])
        p=compile_graph(r)
        self.assertEqual(p['actors']['a']['samples'][39]['target'],'b')
    def test_selective_revision(self):
        r=graph(); r['actors']['a']['beats'][0]['internal']['sadness']=.7
        p=compile_graph(r,self.plan)
        self.assertIs(p['actors']['b'],self.plan['actors']['b'])
        self.assertNotEqual(p['actors']['a'],self.plan['actors']['a'])
        self.assertEqual(p,compile_graph(r))
    def test_social_dependency_invalidates(self):
        r=graph(); r['actors']['a']['speech']={'source':'authored','intervals':[[30,40,'AA']]}
        p=compile_graph(r,self.plan)
        self.assertIsNot(p['actors']['b'],self.plan['actors']['b'])
    def test_legacy_adapter_contract(self):
        validate_plan(legacy_projection(self.plan))
        self.assertIn('gestureL',legacy_projection(self.plan)['actors']['a']['samples'][0]['controls'])
    def test_bad_inputs(self):
        for raw in ({'reaction':-1},{'recovery':0},{'energy':float('nan')},{'invented':1}):
            with self.assertRaises(ValueError): profile(raw)
        with self.assertRaises(ValueError): state({'valence':-2})
        r=graph(); r['actors']['a']['beats'][0]['attention']={'missing':1}
        with self.assertRaises(ValueError): compile_graph(r)
    def test_overrides(self):
        r=graph(); r['actors']['a']['beats'][0]['overrides']={'gestureL':.3}
        p=compile_graph(r)
        s=p['actors']['a']['samples'][40]
        self.assertEqual(s['owners']['gestureL'],'director')
        self.assertEqual(s['controls']['gestureL'],.3)
        r['actors']['a']['beats'][0]['overrides']={'jawOpen':1}
        with self.assertRaises(ValueError): compile_graph(r)
    def test_inspection_and_tamper(self):
        report=inspect(self.plan)
        self.assertEqual(report['actors']['a']['speech_owner_violations'],0)
        self.assertLessEqual(report['actors']['a']['gaze_max_deg_s'],240.001)
        p=copy.deepcopy(self.plan); p['actors']['a']['samples'][0]['controls']['breath']=10
        with self.assertRaises(ValueError): inspect(p)
    def test_continuous_filter(self):
        self.assertAlmostEqual(approach(approach(0,1,.25,.5),1,.25,.5),approach(0,1,.5,.5))

if __name__=='__main__':
    unittest.main()
