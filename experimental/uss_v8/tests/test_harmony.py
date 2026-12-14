import tempfile,unittest
from pathlib import Path
from uss.demo_v4 import demo,STYLE
from uss.harmony import Surface,set_style,scope,intersects,register_harmony
from uss.core import Ledger,Bus
class Harmony(unittest.TestCase):
    def test_correction(self):
        with tempfile.TemporaryDirectory() as d:
            r=demo(Path(d)/'demo');self.assertEqual(r['result']['status'],'review_compatible');self.assertEqual(r['metrics']['plants_before_invalid'],2);self.assertEqual(r['metrics']['plants_after_unresolved'],0);self.assertEqual(r['metrics']['changed_plants'],2);f=r['result']['foundations'][0];self.assertLess(f['after_error_m'],f['before_error_m']);self.assertFalse(r['production_approved'])
    def test_locked(self):
        with tempfile.TemporaryDirectory() as d:
            r=demo(Path(d)/'demo',True);self.assertEqual(r['result']['status'],'unresolved');self.assertEqual(r['metrics']['changed_plants'],0)
    def test_scope_and_restart(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'l';l=Ledger(p);set_style(l,'roses','scene',0,STYLE);other={**STYLE,'name':'reserve'};set_style(l,'reserve','scene',0,other);l.db.close();l=Ledger(p);self.assertEqual(l.context(scope('roses','scene'))[1]['style'],STYLE);self.assertEqual(l.context(scope('reserve','scene'))[1]['style'],other)
            with self.assertRaises(PermissionError):set_style(l,'roses','scene',1,other,'generator')
            with self.assertRaises(ValueError):set_style(l,'roses','scene',0,other)
            l.db.close()
    def test_invalid_palette(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(Path(d)/'l');
            with self.assertRaises(ValueError):set_style(l,'p','s',0,{**STYLE,'palette':['green']})
            l.db.close()
    def test_terrain_and_outside(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'demo';demo(root);s=Surface(root/'Terrasona'/'terrain.ply');self.assertAlmostEqual(s.sample([3.2,4.1])['height_m'],.379,places=5);self.assertFalse(s.sample([-1,4])['supported'])
    def test_cross_scope_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'demo';r=demo(root);l=Ledger(root/'demo.sqlite');b=Bus(l);register_harmony(b)
            with self.assertRaises(ValueError):b.request('USS','v4.terrain.sample',{'terrain':r['result']['assets']['terrain'],'points':[[1,1]]},'reserve','courtyard')
            l.db.close()
    def test_exclusions(self):
        self.assertTrue(intersects([1.2,1],[0,0,1,2],.3));self.assertFalse(intersects([1.5,1],[0,0,1,2],.3))
