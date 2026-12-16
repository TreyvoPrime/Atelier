import copy
import unittest
from director.actors_guilde_v2 import compile_performance
from director.actors_guilde_review import inspect, changed_ranges
from test_actors_guilde_v2 import scene

class ReviewTests(unittest.TestCase):
    def test_no_limits(self):
        r=inspect(compile_performance(scene())); self.assertTrue(all(not a['limit_violations'] for a in r['actors'].values()))
    def test_identical(self):
        p=compile_performance(scene()); self.assertEqual(changed_ranges(p,p),{})
    def test_selective(self):
        s=scene(); a=compile_performance(s); s['actors']['A']['events'][1]['external']['affection']=.1; b=compile_performance(s)
        self.assertEqual(changed_ranges(a,b),{'A':[[61,120]]})
    def test_timeline_mismatch(self):
        p=compile_performance(scene()); q=copy.deepcopy(p); q['frames']=100
        self.assertRaises(ValueError,changed_ranges,p,q)

if __name__=='__main__': unittest.main()
