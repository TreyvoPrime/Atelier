"""Local native Forge assembly smoke test. Requires Blender and native materials."""
import unittest
import bpy
from forge.monumental_blender import build_ensemble

class Genesis4NativeTests(unittest.TestCase):
    def test_civic_ensemble(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene
        c=bpy.data.collections.new('Civic study'); scene.collection.children.link(c)
        lot={'id':'civic-study','width_m':32,'depth_m':18,'projection_m':3,
             'x':10,'y':20,'yaw_deg':30}
        r=build_ensemble(lot,c,quality='blockout')
        self.assertTrue(r['validation']['passed'])
        self.assertEqual(len(r['validation']['masses']),3)
        self.assertTrue(any(o.get('atelier_forge_role')=='landmark_component' for o in r['anchor'].children_recursive))
        self.assertAlmostEqual(r['anchor'].location.x,10)
