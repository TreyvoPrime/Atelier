"""Local-only Blender smoke tests using synthetic geometry, not production assets."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import bpy
from studio.ascension_blender import review_cameras, qualify_character, bake_petal


class AscensionBlenderTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=120
        scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=4
        scene.render.resolution_x=320;scene.render.resolution_y=180
        bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,.85))
        obj=bpy.context.object;obj.name='ReviewSubject';obj.scale=(.4,.4,1.7)
        bpy.ops.object.light_add(type='AREA',location=(0,-2,3))
        light=bpy.context.object;light.data.energy=300
        from mathutils import Vector
        light.rotation_euler=(Vector((0,0,.85))-light.location).to_track_quat('-Z','Y').to_euler()
        bpy.context.view_layer.update()
    def test_camera_stills(self):
        def check(out):
            r=review_cameras(bpy.context.scene,['ReviewSubject'],[],out,frame=1,count=2,width=320)
            self.assertEqual(r['rendered'],2)
            self.assertTrue((Path(out)/'ascension-camera-01.png').is_file())
        path=os.environ.get('ATELIER_ASCENSION_CAMERA_REVIEW')
        if path:check(path)
        else:
            with TemporaryDirectory() as d:check(Path(d)/'camera')
    def test_petal(self):
        obj=bpy.context.scene.objects['ReviewSubject']
        self.assertEqual(bake_petal(obj,(0,0,1),0,(.02,0),48,24),48)
        bpy.context.scene.frame_set(48)
        self.assertAlmostEqual(obj.location.z,0,places=5)
    def test_unskinned_rig_blocked(self):
        bpy.ops.object.armature_add()
        report=qualify_character(bpy.context.object,{'L':{'end':'missing'},'R':{'end':'missing'}})
        self.assertFalse(report['gait_adapter_ready'])
        self.assertEqual(set(report['missing_limb_chains']),{'L','R'})
