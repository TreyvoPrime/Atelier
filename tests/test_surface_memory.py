import unittest
from forge.surface_memory import surface_fields


def fixture(**kw):
    return dict(surface_id='hall/wall-0',world_revision='world',material_revision='stone-r1',
                substrate='limestone',width=6,height=3,age=.8,rain=.8,maintenance=.2,
                openings=[[2,3,1,2]],**kw)


class SurfaceTests(unittest.TestCase):
    def test_repeatability_and_bounds(self):
        s=fixture(); a=surface_fields(s); self.assertEqual(a,surface_fields(s))
        self.assertEqual(len(a['masks']),1024)
        self.assertTrue(all(0<=v<=1 for row in a['masks'] for v in row))
    def test_shelter_and_direction(self):
        a=surface_fields(fixture()); b=surface_fields(fixture(shelter=.9))
        self.assertLess(b['mean_moisture'],a['mean_moisture'])
        self.assertLess(surface_fields(fixture(yaw=180))['mean_moisture'],a['mean_moisture'])
    def test_material_and_repair(self):
        s=fixture(); a=surface_fields(s); s['substrate']='copper'
        b=surface_fields(s); self.assertNotEqual(a['masks'],b['masks'])
        s['repair']=1.; c=surface_fields(s)
        self.assertLess(sum(v[2] for v in c['masks']),sum(v[2] for v in b['masks']))
    def test_opening(self):
        a=surface_fields(fixture(),resolution=12)
        self.assertEqual(a['masks'][6*12+4],[0.,0.,0.])
    def test_budget(self):
        with self.assertRaises(ValueError): surface_fields(fixture(),resolution=1024)
