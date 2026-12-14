import unittest
from forge.facade_layout import centers


class FacadeLayoutTests(unittest.TestCase):
    def test_wide_windows_not_dropped(self):
        c=centers(6,1.35,2.15)
        self.assertGreaterEqual(len(c),2)
        self.assertTrue(all(.35<=x-.675 and x+.675<=5.65 for x in c))
    def test_door_symmetric(self):
        c=centers(6,1.1,2.2,[{"u0":2.3,"u1":3.7}],pier=.36)
        self.assertEqual(len(c),2)
        self.assertAlmostEqual(c[0]+c[1],6)
        self.assertLessEqual(c[0]+.55,1.94)
        self.assertGreaterEqual(c[1]-.55,4.06)
    def test_short_wall(self):
        self.assertEqual(centers(1.2,1.0,2.0),[])
    def test_no_window_overlap(self):
        c=centers(14,1.2,1.0)
        self.assertTrue(all(b-a>=1.5-1e-8 for a,b in zip(c,c[1:])))
