import unittest
from forge.urban_grammar import plan_ward,audit,overlaps,rect,terrain_samples,spec_overrides

SPINE=[(0,0),(1,8),(2,16),(1,24),(0,32),(-1,40),(0,48)]

class UrbanGrammarTests(unittest.TestCase):
    def test_wards(self):
        for mode in ('lower','market','upper'):
            for seed in range(20):
                p=plan_ward(SPINE,mode=mode,seed=seed)
                r=audit(p)
                self.assertTrue(r['passed'],r)
                self.assertGreaterEqual(r['buildings'],6)
                self.assertEqual(p,plan_ward(SPINE,mode=mode,seed=seed))
    def test_frontage(self):
        p=plan_ward([(0,0),(0,48)])
        for b in p['buildings']:
            self.assertEqual(b['yaw_deg'],90 if b['side']==1 else 270)
    def test_terrain(self):
        p=plan_ward(SPINE,height=lambda x,y:10+x*.02)
        self.assertTrue(p['buildings'])
        for b in p['buildings']:
            self.assertEqual(b['z'],terrain_samples(b,lambda x,y:10+x*.02)['max_z'])
        self.assertFalse(plan_ward(SPINE,height=lambda x,y:100*x)['buildings'])
    def test_overlap_detection(self):
        self.assertTrue(overlaps(rect((0,0),45,4,4),rect((1,1),0,2,2)))
        self.assertFalse(overlaps(rect((0,0),45,4,4),rect((8,0),0,2,2)))
        p=plan_ward(SPINE); p['buildings'].append(dict(p['buildings'][0],id='duplicate-location'))
        self.assertFalse(audit(p)['passed'])
    def test_spec_contract(self):
        p=plan_ward(SPINE)
        for b in p['buildings']:
            s=spec_overrides(b)
            self.assertEqual(s['dimensions']['floor_count'],len(s['dimensions']['floor_heights']))
            self.assertEqual(s['architecture']['doors'][0]['wall'],0)
            self.assertEqual(s['architecture']['roof_type'],b['roof_type'])
    def test_invalid_street(self):
        with self.assertRaises(ValueError): plan_ward([(0,0),(0,0)])
