import unittest
from studio.draftwire_v3 import grounding,sweep_blockers,consistent_move,audit_issues,invalidation,digest


def hits(*gaps): return [[('floor',g)] for g in gaps]


class DraftWireV3Tests(unittest.TestCase):
    def test_drop(self):
        r=grounding(hits(.2,.204,.201),.01,.3)
        self.assertEqual(r['status'],'drop_candidate'); self.assertEqual(r['dz'],-.2)
    def test_contact(self):
        self.assertEqual(grounding(hits(0,.001,-.001),.01,.3)['status'],'contact')
    def test_reject_bad_support(self):
        self.assertEqual(grounding(hits(.2,-.1,.2),.01,.3)['status'],'penetration_candidate')
        self.assertEqual(grounding([[],*[ [('floor',.2)] for _ in range(2)]],.01,.3)['status'],'missing_support')
        self.assertEqual(grounding([[('a',.2),('b',.201)]]*3,.01,.3)['status'],'ambiguous_support')
        self.assertEqual(grounding(hits(.1,.2,.2),.01,.3)['status'],'uneven_or_multiple_supports')
        self.assertEqual(grounding(hits(.4,.4,.4),.01,.3)['status'],'outside_repair_limits')
    def test_sweep(self):
        floor=((-5,-5,-1),(5,5,0)); wall=((.9,0,0),(2,1,.1))
        self.assertEqual(sweep_blockers((0,0,.2),(1,1,1.2),-.2,{'floor':floor,'wall':wall},'floor',.01),['wall'])
        self.assertEqual(sweep_blockers((0,0,.2),(1,1,1.2),-.2,{'floor':floor},'floor',.01),[])
        self.assertEqual(sweep_blockers((0,0,.2),(1,1,1.2),-.2,{'floor':((-5,-5,-1),(5,5,.2))},'floor',.01),['floor'])
    def test_multi_frame(self):
        a=grounding(hits(.2,.201,.202),.01,.3); b=grounding(hits(.201,.202,.203),.01,.3)
        self.assertEqual(consistent_move([a,b],.01)['dz'],-.2)
        self.assertIsNone(consistent_move([a,grounding(hits(.25,.25,.25),.01,.3)],.01))
    def test_regression(self):
        base={'collisions':[],'contacts':[],'clearances':[]}
        st={'connections':[],'structure':{'unrooted':[]},'routes':[],'near_intersections':[]}
        old=audit_issues(base,st)
        st['near_intersections']=[{'pair':['prop','floor'],'status':'surface_contact_or_intersection','triangle_pairs':2}]
        self.assertEqual(audit_issues(base,st,['prop','floor']),old)
        st['structure']['unrooted']=['wall']; self.assertTrue(audit_issues(base,st,['prop','floor'])-old)
    def test_invalidation(self):
        shots=[{'id':'a','objects':['prop']},{'id':'b','objects':['wall']},{'id':'c'}]
        self.assertEqual(invalidation(shots,['prop'])['review_shots'],['a','b','c'])
        self.assertEqual(invalidation(shots,['prop'],True)['review_shots'],['a','c'])
        self.assertFalse(invalidation(shots,['prop'],True)['reuse_authorized'])
    def test_digest(self):
        self.assertEqual(digest({'b':1,'a':2}),digest({'a':2,'b':1}))
        self.assertNotEqual(digest({'a':1}),digest({'a':2}))


if __name__=='__main__': unittest.main()
