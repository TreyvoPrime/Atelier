import json, tempfile, unittest
from pathlib import Path
import numpy as np
from persona import release_v10 as r, performance as p, motion
from persona.run_v9 import build
from test_motion import read
ROOT=Path(__file__).resolve().parent.parent

class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts,cls.d,*_=build(ROOT/'designs_v7/kordian.json',p.Wardrobe())
        cls.fixed,cls.rep,cls.rows=r.repair(cls.parts,cls.d)
    def test_coat_open_hem(self):
        self.assertGreater(sum(r.coat_counts(self.parts).values()),0)
        self.assertEqual(sum(r.coat_counts(self.fixed).values()),0)
        self.assertLess(len(self.fixed['coat_skirt'].faces),len(self.parts['coat_skirt'].faces))
        np.testing.assert_array_equal(self.fixed['face'].vertices,self.parts['face'].vertices)
    def test_gesture_clear(self):
        self.assertEqual(r.score(self.rows),0)
    def test_hair_repair(self):
        parts,d,*_=build(ROOT/'designs_v7/rosery.json',p.Wardrobe())
        self.assertGreater(r.score(r.hair_counts(parts,d)),0)
        fixed,logs,rows=r.repair(parts,d)
        self.assertEqual(r.score(rows),0)
        self.assertEqual(sum(a['accepted'] for a in logs),1)
        np.testing.assert_array_equal(parts['iris_L'].vertices,fixed['iris_L'].vertices)
    def test_timed_cues_blend(self):
        times,states=r.cue_states(r.DEMO,1.8)
        self.assertEqual(states[0],{'squint':0.,'brow_knit':0.,'smile':0.})
        self.assertTrue(any(x.get('mouth_open',0)>.7 and x.get('brow_knit',0)>.2 for x in states))
        self.assertTrue(all(0<=v<=1 for s in states for v in s.values()))
        with self.assertRaises(ValueError):r.cue_states(r.DEMO,.5)
        with self.assertRaises(ValueError):r.cue_states([{'start':0,'end':1,'kind':'speech','name':'bogus'}],1)
    def test_serialized_timed_performance(self):
        b,w,t=r.bind(self.fixed,self.d)
        g=motion.GLB(r.append_performance(p.export(self.fixed,self.d,b,w,t),r.DEMO,1.8))
        clip=g.g['animations'][-1]
        self.assertEqual(clip['name'],'PersonaV10_TimedPerformance')
        c=next(c for c in clip['channels'] if g.g['nodes'][c['target']['node']]['name']=='lip_lower')
        data=read(g.g,g.bin,clip['samplers'][c['sampler']]['output'])
        self.assertGreater(data.max(),.7)
    def test_vault_integrity_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec=ROOT/'designs_v7/kordian.json'
            path,hit=r.generate(spec,p.Wardrobe(),tmp)
            self.assertFalse(hit)
            self.assertEqual(r.generate(spec,p.Wardrobe(),tmp),(path,True))
            self.assertFalse(json.loads((path/'report.json').read_text())['production_ready'])
            (path/'character.glb').write_bytes(b'invalid')
            with self.assertRaises(ValueError):r.generate(spec,p.Wardrobe(),tmp)
