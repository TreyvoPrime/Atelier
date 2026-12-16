import unittest
import xml.etree.ElementTree as ET
from studio.draftwire import Bounds, candidates, contact_state, clip_segment, fit_projector, svg


def box(x,y,z,dx=1,dy=1,dz=1):
    return Bounds.of([(x,y,z),(x+dx,y+dy,z+dz)])


class DraftWireTests(unittest.TestCase):
    def test_sweep_touch_overlap_and_distance(self):
        b={'a':box(0,0,0),'b':box(1,0,0),'c':box(.5,.5,.5),'d':box(4,0,0)}
        self.assertEqual(candidates(b,.001,100)[0],[('a','c'),('b','c')])
        self.assertEqual(b['a'].distance(b['d']),3)
    def test_budget(self):
        with self.assertRaises(ValueError):
            candidates({str(i):box(0,0,0) for i in range(5)},0,2)
    def test_contact(self):
        self.assertEqual([contact_state(g,.02) for g in (None,.2,-.2,0,.02)],
                         ['unresolved','floating','penetrating','contact','contact'])
    def test_clip(self):
        self.assertEqual(clip_segment((-2,0,0,1),(0,0,0,1)),((-1.,0.),(0.,0.)))
        self.assertIsNone(clip_segment((2,0,0,1),(3,0,0,1)))
        self.assertIsNotNone(clip_segment((0,0,-2,1),(0,0,0,1)))
        self.assertIsNone(clip_segment((0,0,0,-1),(0,0,0,-2)))
    def test_fit_and_svg(self):
        f=fit_projector({'a':box(0,0,0)},(0,1),200,100)
        self.assertEqual(f((.5,.5,.5)),(0.,0.,0.,1.))
        tree=ET.fromstring(svg(200,100,[('a<&','white',[((-1,0),(1,0))])]))
        self.assertEqual(tree.tag,'{http://www.w3.org/2000/svg}svg')
        self.assertIn('a<&',list(tree.iter('{http://www.w3.org/2000/svg}title'))[0].text)
    def test_invalid(self):
        with self.assertRaises(ValueError): Bounds.of([(0,0,float('nan'))])
        with self.assertRaises(ValueError): contact_state(0,-1)


if __name__=='__main__': unittest.main()
