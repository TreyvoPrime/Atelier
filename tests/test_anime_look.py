import unittest
from copy import deepcopy
from studio.anime_look import ROLES,ramp_stops,face_controls,validate_recipe

class AnimeLookTests(unittest.TestCase):
    def recipe(self):
        return {'version':'atelier.anime-look/1','stage_sha256':'a'*64,'bindings':[{'object':'Hero','slot':0,'material':'Face','role':'face'}]}
    def test_ramps(self):
        for role in ROLES:
            stops=ramp_stops(role); x=[p for p,c in stops]
            self.assertEqual(x,sorted(set(x))); self.assertEqual((x[0],x[-1]),(0,1)); self.assertTrue(all(0<=v<=1 for _,c in stops for v in c))
    def test_face_controls(self):
        self.assertEqual(face_controls(-90),(.5,0.)); self.assertEqual(face_controls(90),(.5,1.)); self.assertEqual(face_controls(0),(0.,1.))
        for value in (True,181,float('nan')):
            with self.assertRaises(ValueError): face_controls(value)
    def test_valid(self):
        r=self.recipe(); r['bindings'][0]['face']={'left':'L','right':'R','uv':'UVMap','yaw':-40}; r['outline']={'objects':['Hero'],'pixels':1.2}; self.assertEqual(validate_recipe(r),r)
    def test_bad_binding(self):
        for edit in ({'role':'unknown'},{'slot':True},{'face':{'yaw':0}}):
            r=self.recipe(); r['bindings'][0].update(edit)
            with self.assertRaises(ValueError): validate_recipe(r)
        r=self.recipe(); r['bindings'].append(deepcopy(r['bindings'][0]))
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_bad_pin_outline(self):
        r=self.recipe(); r['stage_sha256']='wrong'
        with self.assertRaises(ValueError): validate_recipe(r)
        r=self.recipe(); r['outline']={'objects':['Hero'],'pixels':4}
        with self.assertRaises(ValueError): validate_recipe(r)
