import unittest
from forge.environment_v4 import fields_at,coverage,allocate_detail

CAM={'position':[0,-20,4],'target':[0,0,4],'resolution':[1920,1080],'lens_mm':35}
LOT={'x':0,'y':0,'z':0,'width_m':5,'depth_m':6,'floor_heights':[3,3],'roof_height_m':2,'projection_m':1}

class CityV4Tests(unittest.TestCase):
    def test_fields(self):
        c=[{'center':[0,0],'radius':20,'values':{'prestige':1,'density':.2}}]
        self.assertGreater(fields_at((0,0),c)['prestige'],fields_at((10,0),c)['prestige'])
        self.assertEqual(fields_at((20,0),c)['density'],1.)
        self.assertLess(fields_at((0,0),c)['density'],1.)
    def test_projection(self):
        self.assertGreater(coverage(LOT,CAM),coverage(dict(LOT,y=200),CAM))
        self.assertEqual(coverage(dict(LOT,y=-100),CAM),0.)
        self.assertEqual(coverage(dict(LOT,x=200),CAM),0.)
    def test_sequence_stable(self):
        far=dict(CAM,position=[0,-200,4]); a=allocate_detail(LOT,[far,CAM])
        self.assertEqual(a['quality'],allocate_detail(LOT,[CAM,far])['quality'])
        self.assertEqual(a['max_pixels'],round(coverage(LOT,CAM),2))
    def test_bad_camera(self):
        with self.assertRaises(ValueError): coverage(LOT,dict(CAM,target=CAM['position']))
