import unittest
from studio.core_navigation import route, segment_hits


class NavigationTests(unittest.TestCase):
    def test_thin_obstacle(self):
        box=((.503,-.1),(.504,.1))
        path=route((0,0),(1,0),[box],((-2,-2),(2,2)),clearance=0)
        self.assertGreater(len(path),2)
        self.assertTrue(all(not segment_hits(a,b,box) for a,b in zip(path,path[1:])))
    def test_two_obstacles(self):
        boxes=[((1,-1),(2,.5)),((3,-.5),(4,1))]
        path=route((0,0),(5,0),boxes,((-1,-3),(6,3)),clearance=.1)
        expanded=[((a[0]-.1,a[1]-.1),(b[0]+.1,b[1]+.1)) for a,b in boxes]
        self.assertTrue(all(not segment_hits(a,b,box) for a,b in zip(path,path[1:]) for box in expanded))
    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            route((0,0),(4,0),[((1,-2),(2,2))],((-1,-1),(5,1)),clearance=0)
    def test_endpoint(self):
        with self.assertRaises(ValueError):
            route((0,0),(1,0),[((.8,-.1),(1.2,.1))],((-2,-2),(2,2)))
    def test_sample_path(self):
        from studio.core_navigation import sample_path
        self.assertEqual(sample_path([(0,0),(3,0),(3,1)],1,9,5),(2,0))
        self.assertEqual(sample_path([(0,0),(3,0),(3,1)],1,9,9),(3,1))
