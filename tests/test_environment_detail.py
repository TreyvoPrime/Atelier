import unittest
from forge.environment_detail import masonry,weather_palette
class DetailTests(unittest.TestCase):
    def test_opening_clearance(self):
        blocks=masonry(6,0,3,[{'u0':2,'u1':3,'z0':0,'z1':2}])
        self.assertTrue(blocks)
        for a,b,c,d in blocks:
            self.assertTrue(b<=2 or a>=3 or d<=0 or c>=2)
            self.assertGreater(b,a); self.assertGreater(d,c)
    def test_budget(self):
        with self.assertRaises(ValueError): masonry(100,0,30,[],budget=10)
    def test_weather(self):
        c=[.7,.6,.5,1]
        self.assertGreater(weather_palette(c,age='ancient')['wear'],weather_palette(c,age='new')['wear'])
        self.assertEqual(weather_palette(c),weather_palette(c))
