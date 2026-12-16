import unittest,tempfile
from pathlib import Path
from atelier_wires.core import Box,audit,segment_box,digest
from atelier_wires.world import geowire,growthwire,ecowire,adjacent,worldmesh
from atelier_wires.anatomy import anatomywire,anatomymesh
from atelier_wires.__main__ import build

class TestWires(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=geowire(); cls.s=growthwire(cls.g); cls.e=ecowire(cls.g,cls.s)
    def test_repeat(self): self.assertEqual(digest(self.g),digest(geowire()))
    def test_seed_changes(self): self.assertNotEqual(digest(self.g),digest(geowire(43)))
    def test_flow(self):
        cells={tuple(c['cell']):c for c in self.g['cells']}
        for c in cells.values():
            if c['receiver'] is not None:
                q=cells[tuple(c['receiver'])]; self.assertLess(q['z'],c['z']); self.assertGreaterEqual(q['flow'],c['flow']+1)
        self.assertEqual(sum(c['flow'] for c in cells.values() if c['receiver'] is None),len(cells))
    def test_growth_connected(self):
        seen={tuple(self.s['center'])}
        for r in self.s['roads']:
            self.assertIn(tuple(r['from']),seen); self.assertNotIn(tuple(r['to']),seen); seen.add(tuple(r['to']))
        self.assertEqual(len(seen),38)
    def test_growth_viable(self):
        cells={tuple(c['cell']):c for c in self.g['cells']}
        for l in self.s['lots']:
            c=cells[tuple(l['cell'])]; self.assertFalse(c['water']); self.assertLessEqual(c['slope'],.34)
    def test_plants(self):
        n=self.g['n']; lots={tuple(l['cell']) for l in self.s['lots']}; plants={tuple(p['cell']) for p in self.e['plants']}; cells={tuple(c['cell']):c for c in self.g['cells']}
        self.assertTrue(plants)
        for p in plants:
            self.assertFalse(cells[p]['water']); self.assertNotIn(p,lots); self.assertFalse(set(adjacent(*p,n))&(lots|plants))
    def test_stale_dependency(self):
        with self.assertRaises(ValueError): ecowire(geowire(43),self.s)
    def test_aabb_fault(self):
        a=Box('a',(0,0,0),(2,2,2)); b=Box('b',(1,1,1),(3,3,3)); self.assertEqual(audit([a,b])['status'],'blocked')
    def test_swept_fault(self):
        a=Box('a',(0,0,0),(1,1,1)); self.assertTrue(segment_box((-5,.5,.5),(5,.5,.5),a)); self.assertFalse(segment_box((-5,3,.5),(5,3,.5),a)); self.assertTrue(segment_box((-5,1.2,.5),(5,1.2,.5),a,(.3,.3,.3)))
        self.assertEqual(audit([a],[{'id':'p','points':[(-5,.5,.5),(5,.5,.5)],'half_extents':(0,0,0)}])['status'],'blocked')
    def test_duplicate(self):
        a=Box('a',(0,0,0),(1,1,1))
        with self.assertRaises(ValueError): audit([a,a])
    def test_skeletons(self):
        for f in ('humanoid','quadruped','bird'):
            a=anatomywire(f); m=anatomymesh(a); self.assertEqual(len(m.edges),len(m.vertices)-1); self.assertTrue(all(j['length']>0 for j in a['joints'] if j['parent']))
    def test_worldmesh(self):
        m=worldmesh(self.g,self.s,self.e); self.assertTrue(all(0<=i<len(m.vertices) for e in m.edges for i in e)); self.assertIn('\nl ',m.obj())
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'output'; a=build(p); self.assertEqual(a['status'],'review_only'); self.assertEqual(a['proxy_audit'],'proxy_clear'); self.assertTrue((p/'world-wire.obj').exists())
            with self.assertRaises(FileExistsError): build(p)
