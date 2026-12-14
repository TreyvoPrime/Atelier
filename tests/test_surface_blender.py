"""Native shader graph smoke test, no external materials."""
import unittest
import bpy
from forge.spec import BuildingSpec
from forge.surface_blender import facade_material

class BlenderSurfaceTests(unittest.TestCase):
    def test_material_copy(self):
        base=bpy.data.materials.new('Surface test'); base.use_nodes=True
        prior=len(base.node_tree.nodes)
        s=BuildingSpec({'visual':{'surface_memory':{'world_revision':'fixture','substrate':'limestone','rain':.8}}})
        mat=facade_material(base,s,f_idx=0,w_idx=0,yaw=0,length=6,z=0,height=3,base_z=0,openings=[],quality='preview')
        self.assertNotEqual(base,mat); self.assertEqual(prior,len(base.node_tree.nodes))
        self.assertTrue(mat.get('atelier_surface_revision'))
        self.assertTrue(any(n.bl_idname=='ShaderNodeTexImage' and n.image.packed_file for n in mat.node_tree.nodes))
