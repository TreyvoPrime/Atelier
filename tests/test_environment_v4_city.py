import json
import unittest
from pathlib import Path
from forge.environment_v3 import city_plan,inspect_city
from forge.environment_v4 import city_v4
from forge.urban_grammar import envelope,rect,overlaps


def fixture():
    return json.loads((Path(__file__).resolve().parents[1]/'benchmarks/environment-v4.json').read_text())


class FullCityTests(unittest.TestCase):
    def test_integrated_city(self):
        s=fixture(); p=city_v4(s)
        self.assertEqual(p,city_v4(s)); self.assertTrue(inspect_city(p)['passed'])
        self.assertGreaterEqual(p['building_count'],40)
        self.assertEqual(p['building_count'],sum(p['detail_counts'].values()))
        self.assertEqual(len(p['landmarks'][0]['composition']['masses']),3)
        public=[rect(z['center'],0,z['width'],z['depth']) for z in p['plazas']]
        for ward in p['wards']:
            for lot in ward['buildings']:
                self.assertFalse(any(overlaps(envelope(lot,ward['gap_m']),q) for q in public))
                self.assertEqual(lot['surface_memory']['world_revision'],p['world_revision'])
    def test_revision_scope(self):
        s=fixture(); before=city_v4(s); s['climate']['maintenance']=.95; after=city_v4(s)
        def geometry(p):
            return [(l['id'],l['x'],l['y'],l['width_m'],l['depth_m'],l['roof_type']) for w in p['wards'] for l in w['buildings']]
        self.assertEqual(geometry(before),geometry(after)); self.assertNotEqual(before['revision'],after['revision'])
    def test_protected_road(self):
        s=fixture(); s['plazas'][0]['center']=[0,40]
        with self.assertRaises(ValueError): city_v4(s)
    def test_planning_budget(self):
        s=fixture(); s['city']['nodes']['b']=[0,10000]
        with self.assertRaises(ValueError): city_v4(s)
    def test_v3_baseline(self):
        p=city_plan(fixture()['city'])
        self.assertGreater(p['building_count'],40); self.assertTrue(inspect_city(p)['passed'])
