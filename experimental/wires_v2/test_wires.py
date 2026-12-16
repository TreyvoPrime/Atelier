import copy
import unittest
from wires import digest, evaluate, foundation, terrain, moving_overlap, swept


def fixture():
    geo={'n':3,'step':8,'cells':[{'cell':[x,y],'z':0,'water':False,'receiver':None} for x in range(3) for y in range(3)]}
    growth={'geo_digest':digest(geo),'center':[0,0],'roads':[{'from':[0,0],'to':[1,0]}],
            'lots':[{'id':'lot-a','cell':[1,0],'box':{'lo':[9.5,2,0],'hi':[11,4,3]}}]}
    eco={'geo_digest':digest(geo),'growth_digest':digest(growth),'plants':[{'id':'tree','cell':[2,2],'position':[16,16,0],'height':3,'canopy_radius':1}]}
    anatomy=[{'family':'test','joints':[{'id':'root','parent':None},{'id':'child','parent':'root','length':1}]}]
    return geo,growth,eco,anatomy


def rebind(g,s,e):
    s['geo_digest']=digest(g); e['geo_digest']=digest(g); e['growth_digest']=digest(s)


def codes(result,status='FAIL'):
    return {f['code'] for f in result['findings'] if f['status']==status}


class QA(unittest.TestCase):
    def test_clean_proxy_not_release(self):
        r=evaluate(*fixture()); self.assertFalse(codes(r)); self.assertEqual(r['gate'],'BLOCKED'); self.assertFalse(r['release_eligible'])
    def test_stale(self):
        g,s,e,a=fixture(); g['cells'][0]['z']=1
        self.assertIn('DEP-STALE',codes(evaluate(g,s,e,a)))
    def test_bad_foundation(self):
        g,s,e,a=fixture(); g['cells'][4]['z']=2; rebind(g,s,e)
        r=evaluate(g,s,e,a); self.assertIn('GROW-FOUNDATION',codes(r)); self.assertGreater(r['foundation_proposals'][0]['max_foundation_depth'],0)
    def test_grid_crossing_extremum(self):
        g,s,e,a=fixture(); g['cells'][4]['z']=4
        lot={'id':'large','box':{'lo':[1,1,0],'hi':[15,15,3]}}
        self.assertEqual(foundation(g,terrain(g),lot)['proposed_base'],4)
    def test_disconnected(self):
        g,s,e,a=fixture(); s['roads']=[]; rebind(g,s,e)
        self.assertIn('GROW-ACCESS',codes(evaluate(g,s,e,a)))
    def test_corridor(self):
        g,s,e,a=fixture(); s['lots'][0]['box']['lo']=[7.5,.5,0]; rebind(g,s,e)
        self.assertIn('GROW-CORRIDOR',codes(evaluate(g,s,e,a)))
    def test_bad_drain(self):
        g,s,e,a=fixture(); g['cells'][0]['receiver']=[1,1]; rebind(g,s,e)
        self.assertIn('GEO-DRAIN',codes(evaluate(g,s,e,a)))
    def test_tree_support(self):
        g,s,e,a=fixture(); e['plants'][0]['position'][2]=2
        self.assertIn('ECO-SUPPORT',codes(evaluate(g,s,e,a)))
    def test_anatomy_cycle(self):
        g,s,e,a=fixture(); a[0]['joints'][1]['parent']='child'
        self.assertIn('ANA-TREE',codes(evaluate(g,s,e,a)))
    def test_motion_through_lot(self):
        m=[{'id':'actor','start':[7,3,1],'end':[13,3,1],'half_extents':[.2,.2,.5]}]
        self.assertIn('DRAFT-SWEEP',codes(evaluate(*fixture(),m)))
    def test_dynamic_tunneling(self):
        self.assertTrue(moving_overlap((-2,0,0),(2,0,0),(2,0,0),(-2,0,0),(.2,.2,.2),(.2,.2,.2)))
        self.assertFalse(moving_overlap((-2,0,0),(2,0,0),(2,1,0),(-2,1,0),(.2,.2,.2),(.2,.2,.2)))
    def test_dynamic_gate(self):
        m=[{'id':'actor1','start':[0,5,1],'end':[4,5,1],'half_extents':[.2,.2,.5]}, {'id':'actor2','start':[4,5,1],'end':[0,5,1],'half_extents':[.2,.2,.5]}]
        self.assertIn('DRAFT-DYNAMIC',codes(evaluate(*fixture(),m)))
    def test_bad_grid(self):
        g,s,e,a=fixture(); g['cells'].pop()
        with self.assertRaises(ValueError): evaluate(g,s,e,a)
    def test_missing_anatomy(self):
        g,s,e,a=fixture(); self.assertIn('ANA-MISSING',codes(evaluate(g,s,e,[]),'UNVERIFIED'))
    def test_repeat(self): self.assertEqual(digest(evaluate(*fixture())),digest(evaluate(*fixture())))
    def test_no_mutation(self):
        data=fixture(); before=copy.deepcopy(data); evaluate(*data); self.assertEqual(data,before)


if __name__=='__main__': unittest.main()
