import unittest
from types import SimpleNamespace as NS
from director.actors_guilde_v3 import compile_motion
from director.actors_guilde_motion_blender import prepare, bake
from test_actors_guilde_v3 import scene

class WalkAdapterTests(unittest.TestCase):
    def setUp(self):
        self.plan=compile_motion(scene()); self.rig=NS(type='ARMATURE',matrix_world=NS(translation=[0,0,0]),parent=None,constraints=[],animation_data=None)
        self.objects={'rig':self.rig}; self.scene=NS(render=NS(fps=24,fps_base=1)); self.bindings={'Kordian':{'rig':'rig','expected_location':[0,0,0],'tolerance_m':.005}}
    def test_requires_explicit_partial_review(self): self.assertRaises(ValueError,prepare,self.plan,self.bindings,self.objects,self.scene)
    def test_routes_walk(self):
        calls=[]
        def fake(scene,rig,action): calls.append(action); return .001
        r=bake(self.plan,self.bindings,self.objects,self.scene,True,fake)
        self.assertEqual(calls[0]['travel'],[0.,1.2,0.]); self.assertEqual(r['walks'][0]['ankle_tracking_error_m'],.001); self.assertEqual(r['skipped'][0]['channel'],'hands'); self.assertFalse(r['expression_applied'])
    def test_reject_existing_animation(self):
        self.rig.animation_data=object(); self.assertRaises(ValueError,prepare,self.plan,self.bindings,self.objects,self.scene,True)
    def test_calibration_mismatch(self):
        self.rig.matrix_world.translation=[0,1,0]; self.assertRaises(ValueError,prepare,self.plan,self.bindings,self.objects,self.scene,True)
    def test_fps_mismatch(self):
        self.scene.render.fps=30; self.assertRaises(ValueError,prepare,self.plan,self.bindings,self.objects,self.scene,True)
    def test_native_failure_propagates(self):
        def fail(*args): raise RuntimeError('test baker failure')
        self.assertRaises(RuntimeError,bake,self.plan,self.bindings,self.objects,self.scene,True,fail)

if __name__=='__main__': unittest.main()
