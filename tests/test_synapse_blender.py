"""Local Blender geometry smoke test, no private assets or renderer dependency."""
import unittest
import bpy
from mathutils import Vector
from production.synapse_perception import inspect_scene


class SynapseBlenderTests(unittest.TestCase):
    def test_projection(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene; scene.frame_start=1; scene.frame_end=2
        bpy.ops.mesh.primitive_cube_add(size=1); cube=bpy.context.object; cube.name='Subject'
        bpy.ops.object.camera_add(location=(0,-5,0)); camera=bpy.context.object
        camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler(); scene.camera=camera
        row=inspect_scene(scene,{'actor':{'object':'Subject','asset_revision':'fixture'}},1)
        self.assertEqual(row['frame'],1)
        self.assertEqual(row['entities']['actor']['bounds_corners_in_frame'],8)
        self.assertEqual(row['entities']['actor']['world_bounds'],[[-.5,.5],[-.5,.5],[-.5,.5]])
