"""Actual native Blender integration gate. No private assets."""
import unittest
import bpy
from forge.urban_grammar import plan_ward
from forge.urban_builder import instantiate_ward,LocalTerrain


class UrbanBlenderTests(unittest.TestCase):
    def test_native_building(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene
        col=bpy.data.collections.new('Ward test'); scene.collection.children.link(col)
        plan=plan_ward([(0,0),(0,28)],seed=42)
        built=instantiate_ward(col,plan,quality='blockout',max_buildings=1)
        self.assertEqual(len(built),1)
        row=built[0]; lot=plan['buildings'][0]
        self.assertTrue(row['validation']['passed'])
        self.assertAlmostEqual(row['anchor'].location.x,lot['x'],places=4)
        self.assertTrue(any(o.type=='MESH' for o in row['anchor'].children_recursive))
