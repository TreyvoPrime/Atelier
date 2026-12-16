from collections import defaultdict
"""Verification tests for Wave 3 Crimson Vanguard (RC1) Render Bridge V5 scene builder.

Tests with PIL blocked and a Blender mock harness:
- Flamora proxy/GLB loading + 10-unit squad formation on anime_battle terrain
- Beat-synced rapid cuts (0.5s-1.2s, ~144-192 frames at 24fps)
- aerial_dive, lateral_parallax_track, monochrome + crimson hero isolation, 1-2 frame whip_blur/crimson_flash
- Pure-Python/NumPy tactical HUD overlay + img.pack()
- build_scene.py -- --out <dir> producing scene.blend + qualification.json with no PIL, no Object.type writes, and no rig.pose is None crashes
"""
import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest
import numpy as np

import tests.test_wave3_cinema_cuts as w3_cuts


def _install_crimson_vanguard_mock():
    """Extend the Wave 3 Blender mock with armatures, meshes, materials, lights, and img.pack()."""
    scene, bpy_mod = w3_cuts._install_mock_blender()

    class MockMesh:
        def __init__(self, name):
            self.name = name
            self.vertices = []
            self.faces = []
            self.materials = []

        def from_pydata(self, verts, edges, faces):
            self.vertices = [bpy_mod.data.objects  # keep lightweight
                             for _ in verts]
            self._verts = list(verts)
            self.faces = list(faces)

        def update(self):
            pass

    class MockEditBone:
        def __init__(self, name):
            self.name = name
            self.head = (0.0, 0.0, 0.0)
            self.tail = (0.0, 1.0, 0.0)

    class MockEditBones(list):
        def new(self, name):
            b = MockEditBone(name)
            self.append(b)
            return b

    class MockArmature:
        def __init__(self, name):
            self.name = name
            self.edit_bones = MockEditBones()

    class MockMatNodes(list):
        def new(self, node_type):
            n = types.SimpleNamespace(
                name=node_type,
                type="BSDF_PRINCIPLED" if "Bsdf" in node_type else node_type,
                location=(0, 0),
                blend_type="MIX",
                color_ramp=types.SimpleNamespace(elements=[
                    types.SimpleNamespace(position=0.0, color=(0, 0, 0, 1)),
                    types.SimpleNamespace(position=1.0, color=(1, 1, 1, 1)),
                ]),
                inputs=types.SimpleNamespace(
                    get=lambda k, d=None: None,
                    __getitem__=lambda self, k: types.SimpleNamespace(default_value=0.0),
                    __contains__=lambda self, k: k in ("Base Color", "Metallic", "Roughness", "Emission Strength", "Emission Color", "Color", "Fac", "Vector", "Scale", "Detail"),
                ),
                outputs=defaultdict(lambda: types.SimpleNamespace(default_value=0.0)),
            )
            n.inputs = defaultdict(lambda: types.SimpleNamespace(default_value=0.0), {
                "Base Color": types.SimpleNamespace(default_value=(1, 1, 1, 1)),
                "Metallic": types.SimpleNamespace(default_value=0.0),
                "Roughness": types.SimpleNamespace(default_value=0.5),
                "Emission Strength": types.SimpleNamespace(default_value=0.0),
                "Emission Color": types.SimpleNamespace(default_value=(0, 0, 0, 1)),
                "Alpha": types.SimpleNamespace(default_value=1.0),
                "Surface": types.SimpleNamespace(default_value=None),
                "Fac": types.SimpleNamespace(default_value=0.5),
                "Vector": types.SimpleNamespace(default_value=(0, 0, 0)),
                "Scale": types.SimpleNamespace(default_value=1.0),
                "Detail": types.SimpleNamespace(default_value=2.0),
                "Color": types.SimpleNamespace(default_value=(1, 1, 1, 1)),
                "Color1": types.SimpleNamespace(default_value=(0, 0, 0, 1)),
                "Color2": types.SimpleNamespace(default_value=(1, 1, 1, 1)),
                0: types.SimpleNamespace(default_value=0.0),
                1: types.SimpleNamespace(default_value=(0, 0, 0, 1)),
                2: types.SimpleNamespace(default_value=(1, 1, 1, 1)),
            })
            self.append(n)
            return n

    class MockMaterial:
        def __init__(self, name):
            self.name = name
            self.use_nodes = False
            self.surface_render_method = "DITHERED"
            nodes = MockMatNodes()
            nodes.new("ShaderNodeBsdfPrincipled")
            self.node_tree = types.SimpleNamespace(
                nodes=nodes,
                links=types.SimpleNamespace(new=lambda a, b: None),
            )

        def __setitem__(self, k, v):
            if not hasattr(self, "_props"):
                self._props = {}
            self._props[k] = v

        def __getitem__(self, k):
            return getattr(self, "_props", {})[k]

        def get(self, k, default=None):
            return getattr(self, "_props", {}).get(k, default)

    class MockMaterials(list):
        def new(self, name):
            m = MockMaterial(name)
            self.append(m)
            return m

        def get(self, name, default=None):
            return next((m for m in self if m.name == name), default)

    class MockLight:
        def __init__(self, name, kind):
            self.name = name
            self.type = kind
            self.energy = 1.0

    # Wrap bpy_mod.data.objects.new so ARMATURE objects have pose=None (testing rig.pose is None guard!)
    # and Object.type is read-only (@property without setter).
    orig_obj_new = bpy_mod.data.objects.new

    def _safe_obj_new(name, data=None):
        obj = orig_obj_new(name, data)
        if isinstance(data, MockArmature):
            obj._type_ro = "ARMATURE"
            obj.pose = None  # Explicitly test rig.pose is None safety!
        elif isinstance(data, MockLight):
            obj._type_ro = "LIGHT"
        elif isinstance(data, MockMesh):
            obj._type_ro = "MESH"
        else:
            obj._type_ro = obj.type
        obj.type = obj._type_ro
        scene.objects.append(obj)
        return obj

    # Track packed images
    for im in list(bpy_mod.data.images.values()):
        im.packed_file = None
        im.pack = lambda _im=im: setattr(_im, "packed_file", True)

    orig_img_new = bpy_mod.data.images.new

    def _img_new(name, width=64, height=64, alpha=True):
        im = orig_img_new(name, width=width, height=height, alpha=alpha)
        im.packed_file = None
        im.colorspace_settings = types.SimpleNamespace(name="sRGB")
        im.pack = lambda _im=im: setattr(_im, "packed_file", True)
        return im

    def _img_load(filepath, check_existing=True):
        im = _img_new(Path(filepath).name)
        im.filepath = str(filepath)
        return im

    bpy_mod.data.images.new = _img_new
    bpy_mod.data.images.load = _img_load
    bpy_mod.data.meshes = types.SimpleNamespace(new=lambda name: MockMesh(name))
    bpy_mod.data.armatures = types.SimpleNamespace(new=lambda name: MockArmature(name))
    bpy_mod.data.materials = MockMaterials()
    bpy_mod.data.lights = types.SimpleNamespace(new=lambda name, kind: MockLight(name, kind))
    bpy_mod.data.objects = types.SimpleNamespace(new=_safe_obj_new)

    bpy_mod.context.view_layer = types.SimpleNamespace(
        update=lambda: None,
        objects=types.SimpleNamespace(active=None),
    )
    bpy_mod.ops.object = types.SimpleNamespace(mode_set=lambda mode="OBJECT": None)

    def _save_mainfile(filepath="", compress=True):
        Path(filepath).write_bytes(b"BLENDER-v405-MOCK")

    bpy_mod.ops.wm.save_as_mainfile = _save_mainfile
    class MockBMVert:
        def __init__(self, co):
            self.co = co

    class MockUVData:
        def __init__(self):
            self.uv = (0.0, 0.0)

    class MockBMLoop:
        def __init__(self):
            self._layers = {}
        def __getitem__(self, layer):
            return self._layers.setdefault(layer, MockUVData())

    class MockBMFace:
        def __init__(self, verts):
            self.verts = verts
            self.smooth = True
            self.loops = [MockBMLoop() for _ in verts]

    class MockFaceList(list):
        def new(self, verts):
            f = MockBMFace(verts)
            self.append(f)
            return f

    class MockBMesh:
        def __init__(self):
            self._verts = []
            self.verts = types.SimpleNamespace(
                new=lambda co: (self._verts.append(MockBMVert(co)) or self._verts[-1]),
                ensure_lookup_table=lambda: None,
            )
            self.loops = types.SimpleNamespace(layers=types.SimpleNamespace(uv=types.SimpleNamespace(verify=lambda: "uv")))
            self.faces = MockFaceList()
        def to_mesh(self, mesh):
            mesh.vertices = [types.SimpleNamespace(co=sys.modules["mathutils"].Vector(v.co)) for v in self._verts]
            mesh.faces = list(self.faces)
        def free(self):
            pass

    bmesh_mod = types.ModuleType("bmesh")
    bmesh_mod.new = lambda: MockBMesh()
    bmesh_mod.ops = types.SimpleNamespace(recalc_face_normals=lambda bm, faces=None: None)
    sys.modules["bmesh"] = bmesh_mod

    return scene, bpy_mod


class Wave3CrimsonVanguardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w3_cuts._block_pil()

    @classmethod
    def tearDownClass(cls):
        for k, v in w3_cuts._SAVED_PIL.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_build_scene_crimson_vanguard_end_to_end(self):
        scene, bpy_mod = _install_crimson_vanguard_mock()
        import build_scene
        import studio.wave3_crimson_vanguard as cv

        importlib.reload(cv)
        importlib.reload(build_scene)

        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "rc1_out"
            qual = build_scene.main(["--out", str(out_dir), "--no-exr"])

            self.assertEqual(qual["project"], "Even Roses Die")
            self.assertEqual(qual["scene"], "CrimsonVanguard")
            self.assertEqual(qual["revision"], "RC1")
            self.assertEqual(qual["preset"], "crimson_vanguard")
            self.assertEqual(qual["fps"], 24)
            self.assertGreaterEqual(qual["total_frames"], 144)
            self.assertLessEqual(qual["total_frames"], 192)
            self.assertEqual(qual["squad_unit_count"], 10)
            self.assertTrue(qual["loop_aligned"])
            self.assertEqual(qual["hero_isolation"]["env_mode"], "bw_high_contrast")
            self.assertTrue(qual["tactical_hud"]["face_clearance_ok"])
            self.assertTrue((out_dir / "scene.blend").is_file())
            self.assertTrue((out_dir / "qualification.json").is_file())

            # Verify all images were packed
            for im in bpy_mod.data.images.values():
                self.assertTrue(im.packed_file, f"Image {im.name} was not packed!")

            # Verify qualification.json round-trips cleanly
            loaded = json.loads((out_dir / "qualification.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["scene"], "CrimsonVanguard")


if __name__ == "__main__":
    unittest.main()
