import json
import unittest
from pathlib import Path
from forge.environment_v3 import city_plan, inspect_city, resolve_profile, detail_tier

def fixture():
    return json.loads((Path(__file__).resolve().parents[1]/'benchmarks/environment-v3.json').read_text())

class EnvironmentTests(unittest.TestCase):
    def test_inheritance(self):
        p=resolve_profile([{'id':'parent','allowed_roofs':['gable','hip']},{'id':'child','allowed_roofs':['hip']}])
        self.assertEqual(p['allowed_roofs'],['hip'])
        with self.assertRaises(ValueError):
            resolve_profile([{'id':'parent','allowed_roofs':['gable']},{'id':'child','allowed_roofs':['hip']}])
    def test_city(self):
        spec=fixture()
        p=city_plan(spec)
        self.assertEqual(p,city_plan(spec))
        self.assertGreater(p['building_count'],0)
        self.assertTrue(inspect_city(p)['passed'])
    def test_disconnected(self):
        s=fixture(); s['nodes']['isolated']=[90,90]
        with self.assertRaises(ValueError): city_plan(s)
    def test_detail(self):
        b={'x':0,'y':0}
        self.assertEqual(detail_tier(b,[(0,0)]),'cinematic')
        self.assertEqual(detail_tier(b,[(100,0)]),'blockout')
    def test_terrain(self):
        self.assertEqual(city_plan(fixture(),height=lambda x,y:100*x)['building_count'],0)
