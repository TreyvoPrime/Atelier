import unittest
from types import SimpleNamespace
from studio.draftwire_v2 import (relationship_graph,sample_path,segment_box,
    swept_clearance,grade_path,impact,extra_pairs)


def edge(a,b,status='contact'):
    return {'child':a,'support':b,'status':status}


def box(lo,hi):
    return SimpleNamespace(lo=lo,hi=hi,overlap=lambda b:tuple(min(x,y)-max(z,w) for x,y,z,w in zip(hi,b.hi,lo,b.lo)))


class DraftWireV2Tests(unittest.TestCase):
    def test_graph(self):
        g=relationship_graph(['earth','wall','roof','a','b'],['earth'],[edge('wall','earth'),edge('roof','wall'),edge('a','b'),edge('b','a')])
        self.assertEqual(g['connected'],['earth','roof','wall'])
        self.assertEqual(g['unrooted'],['a','b'])
    def test_broken_link(self):
        self.assertEqual(relationship_graph(['a','b'],['a'],[edge('b','a','gap')])['unrooted'],['b'])
    def test_sampling(self):
        self.assertEqual(sample_path([(0,0,0),(1,0,0)],.4,4)[-1],(1.,0.,0.))
        with self.assertRaises(ValueError): sample_path([(0,0,0),(10,0,0)],.1,10)
    def test_segment(self):
        self.assertEqual(segment_box((0,0,0),(4,0,0),(1,-1,-1),(2,1,1)),(.25,.5))
        self.assertIsNone(segment_box((0,2,0),(4,2,0),(1,-1,-1),(2,1,1)))
    def test_swept_actor(self):
        obs={'crate':((4,.3,0),(4.1,.5,1)),'above':((4,-1,3),(5,1,4))}
        hits=swept_clearance([(0,0,0),(10,0,0)],obs,.4,1.8,10)
        self.assertEqual([h['object'] for h in hits],['crate'])
        self.assertAlmostEqual(hits[0]['t'],.36)
        with self.assertRaises(ValueError): swept_clearance([(0,0,0),(10,0,0)],obs,.4,1.8,1)
    def test_support(self):
        s=[{'point':(0,0,0),'support_z':0},{'point':(1,0,0),'support_z':.5},{'point':(2,0,0),'support_z':None}]
        self.assertEqual({i['status'] for i in grade_path(s,.1,.2,.3)},{'support_gap','step_exceeded','grade_exceeded','missing_support'})
    def test_impact(self):
        shots=[{'id':'a','start':1,'end':10,'objects':['wall']},{'id':'b','start':1,'end':10},{'id':'c','start':1,'end':10,'objects':['other']},{'id':'d','start':11,'end':20}]
        self.assertEqual(impact(shots,['wall'],5),['a','b'])
    def test_planar_candidates(self):
        b={'floor':box((0,0,0),(2,2,0)),'wall':box((1,1,-1),(3,3,1)),'far':box((5,5,5),(6,6,6))}
        self.assertEqual(extra_pairs(b,.001,100),[('floor','wall')])
        with self.assertRaises(ValueError): extra_pairs({str(i):b['floor'] for i in range(5)},.001,2)


if __name__=='__main__': unittest.main()
