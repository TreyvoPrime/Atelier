import tempfile
import unittest
from pathlib import Path

import bpy

from engine.spec import asset_record
from geometry.importers import load_objects
from geometry.character import import_character
from production.assets import prepare


class Imports(unittest.TestCase):
    def test_indexed_character(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        record = asset_record("hair-study")
        height, _, _, roles = import_character(prepare(record), record)
        self.assertTrue(1 < height < 2)
        self.assertTrue({"skin", "eye", "hair", "cloth"}.issubset(roles.values()))

    def test_transport_formats(self):
        # A triangle is a transport fixture only.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            mesh = bpy.data.meshes.new("sample")
            mesh.from_pydata([(0,0,0),(1,0,0),(0,0,1)], [], [(0,1,2)])
            bpy.context.collection.objects.link(bpy.data.objects.new("fixture", mesh))
            bpy.ops.wm.save_as_mainfile(filepath=str(root / "fixture.blend"))
            bpy.ops.wm.obj_export(filepath=str(root / "fixture.obj"))
            bpy.ops.export_scene.fbx(filepath=str(root / "fixture.fbx"))
            for fmt, ext in [("GLB","glb"), ("GLTF_SEPARATE","gltf")]:
                bpy.ops.export_scene.gltf(filepath=str(root / ("fixture."+ext)), export_format=fmt)
            for ext in ("blend","obj","fbx","glb","gltf"):
                with self.subTest(ext=ext):
                    bpy.ops.wm.read_factory_settings(use_empty=True)
                    objects = load_objects(root / ("fixture."+ext))
                    self.assertTrue(any(obj.type == "MESH" and len(obj.data.polygons) == 1 for obj in objects))
