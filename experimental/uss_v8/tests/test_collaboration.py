import tempfile,unittest
from pathlib import Path
from uss.collaboration import geometry,check,clearances,register_collaboration
from uss.demo_v2 import demo
from uss.core import Ledger,Bus

class Collaboration(unittest.TestCase):
    def test_real_geometry_route(self):
        with tempfile.TemporaryDirectory() as d:
            r=demo(Path(d)/'demo');self.assertEqual(r['route']['status'],'corrected_static_route');self.assertLess(r['route']['before']['width_slack_m'],0);self.assertGreater(r['route']['after']['width_slack_m'],0);self.assertFalse(r['production_approved']);self.assertTrue(r['wardrobe']['same_recipe']);self.assertGreaterEqual(sum(e['kind']=='ASSISTANCE_REQUEST' for e in r['trace']),2)
    def test_locked_route(self):
        with tempfile.TemporaryDirectory() as d:
            r=demo(Path(d)/'demo',locked=True);self.assertEqual(r['route']['status'],'unresolved');self.assertFalse(any(e['kind']=='REPAIR_VALIDATED' for e in r['trace']))
    def test_bad_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.glb';p.write_bytes(b'fixture');
            with self.assertRaises(Exception):geometry(p,'Y-up GLB')
    def test_axes(self):
        import trimesh
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.glb';trimesh.creation.box(extents=[1,2,3]).export(p);self.assertEqual(geometry(p,'Y-up GLB')['size_m'],[1,3,2])
    def test_invalid_dimensions(self):
        with self.assertRaises(ValueError):check([1,2,float('nan')],{'id':'x','clear_frame_width':1,'clear_frame_height':2},.1)
    def test_duplicate_door(self):
        x={'id':'a','clear_frame_width':1,'clear_frame_height':2}
        with self.assertRaises(ValueError):clearances([x,x])
    def test_invalid_payload(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(Path(d)/'l');b=Bus(l);register_collaboration(b)
            with self.assertRaises(ValueError):b.request('USS','v2.route.negotiate',{'unknown':1},'p','s')
            l.db.close()
