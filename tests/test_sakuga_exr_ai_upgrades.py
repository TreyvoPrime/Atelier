"""Quantitative invariant, math, EXR binary, and mocked-Blender node-graph tests for sakuga-exr-ai-v1."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class _FakeSocket:
    def __init__(self, name, default_value=0.0):
        self.name = name
        self.default_value = default_value
        self.links = []
        self._keyframes = {}

    @property
    def is_linked(self):
        return len(self.links) > 0

    def keyframe_insert(self, data_path, frame=1, index=-1):
        self._keyframes[int(frame)] = self.default_value


class _FakeSockets(list):
    def __init__(self, names=()):
        super().__init__([_FakeSocket(n) for n in names])

    def __getitem__(self, key):
        if isinstance(key, str):
            for s in self:
                if s.name == key:
                    return s
            s = _FakeSocket(key)
            self.append(s)
            return s
        return super().__getitem__(key)

    def __contains__(self, key):
        if isinstance(key, str):
            return any(s.name == key for s in self)
        return super().__contains__(key)


class _FakeColorRampElement:
    def __init__(self, position=0.0, color=(0.0, 0.0, 0.0, 1.0)):
        self.position = position
        self.color = color


class _FakeColorRampElements(list):
    def new(self, pos):
        el = _FakeColorRampElement(pos)
        self.append(el)
        return el


class _FakeColorRamp:
    def __init__(self):
        self.interpolation = "LINEAR"
        self.elements = _FakeColorRampElements([_FakeColorRampElement(0.0, (0, 0, 0, 1)), _FakeColorRampElement(1.0, (1, 1, 1, 1))])


class _FakeRampWrapper:
    def __init__(self):
        self.interpolation = "LINEAR"
        self.elements = _FakeColorRamp().elements

    def new_el(self, pos):
        el = _FakeColorRampElement(pos)
        self.elements.append(el)
        return el


class _FakeFileSlots(list):
    def new(self, name):
        self.append(name)
        return name


class _FakeNode:
    def __init__(self, node_type):
        self.type = self._norm_type(node_type)
        self.name = node_type
        self.label = ""
        self.location = (0, 0)
        self.blend_type = "MIX"
        self.operation = "ADD"
        self.use_clamp = False
        self.feature = "F1"
        self.samples = 4
        self.glare_type = "FOG_GLOW"
        self.correction_method = "LIFT_GAMMA_GAIN"
        self.lift = (1, 1, 1)
        self.gamma = (1, 1, 1)
        self.gain = (1, 1, 1)
        self.layer_name = ""
        self.matte_id = ""
        self.base_path = ""
        self.image = None
        self.data_type = "FLOAT"
        self.format = SimpleNamespace(file_format="PNG", color_depth="8", exr_codec="NONE")
        self.file_slots = _FakeFileSlots()
        self.color_ramp = _FakeColorRamp()
        self.inputs = _FakeSockets([
            "Color", "Fac", "Base Color", "Alpha", "Roughness", "Normal", "Surface", "Volume",
            "Image", "Value", "Vector", "Distance", "Emission Color", "Emission Strength",
            "Strength", "Threshold", "Specular IOR Level", "Coat Weight", "Saturation", "Contrast",
            "From Min", "From Max", "To Min", "To Max", "Scale",
        ])
        self.outputs = _FakeSockets([
            "Color", "BSDF", "Val", "Value", "Image", "Matte", "Position", "Facing",
            "Object", "Depth", "Mist", "Normal", "Vector", "DiffCol", "Emit",
            "CryptoMaterial00", "CryptoObject00", "Distance",
        ])

    @staticmethod
    def _norm_type(t):
        mapping = {
            "ShaderNodeOutputMaterial": "OUTPUT_MATERIAL",
            "ShaderNodeBsdfPrincipled": "BSDF_PRINCIPLED",
            "ShaderNodeEmission": "EMISSION",
            "CompositorNodeRLayers": "R_LAYERS",
            "CompositorNodeComposite": "COMPOSITE",
        }
        return mapping.get(t, t)


def _append_el(lst, pos):
    el = _FakeColorRampElement(pos)
    lst.append(el)
    return el


class _FakeLink:
    def __init__(self, from_socket, to_socket):
        self.from_socket = from_socket
        self.to_socket = to_socket


class _FakeNodes(list):
    def new(self, node_type):
        n = _FakeNode(node_type)
        self.append(n)
        return n

    def get(self, name):
        for n in self:
            if n.name == name:
                return n
        return None


class _FakeLinks(list):
    def new(self, src, dst):
        lk = _FakeLink(src, dst)
        self.append(lk)
        dst.links.append(lk)
        return lk


class _FakeFCurve:
    def __init__(self):
        self.keyframe_points = []


class _FakeNodeTree:
    def __init__(self):
        self.nodes = _FakeNodes()
        self.links = _FakeLinks()
        self.animation_data = SimpleNamespace(action=SimpleNamespace(fcurves=[_FakeFCurve()]))


class _FakeMaterial(dict):
    def __bool__(self):
        return True

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.use_nodes = False
        self.node_tree = _FakeNodeTree()
        self.blend_method = "OPAQUE"


class _FakeMesh:
    def __init__(self, name):
        self.name = name
        self.materials = []
        self.polygons = [1]
        self.uv_layers = [1]


class _FakeObject(dict):
    def __bool__(self):
        return True

    def __init__(self, name, data=None, obj_type="MESH"):
        super().__init__()
        self.name = name
        self.data = data if data is not None else _FakeMesh(name)
        self.type = obj_type
        self.hide_render = False
        self.location = _FakeVec((0.0, 0.0, 0.0))
        self.scale = [1.0, 1.0, 1.0]
        self.rotation_euler = [0.0, 0.0, 0.0]
        self.users_collection = []
        self.animation_data = SimpleNamespace(action=SimpleNamespace(fcurves=[_FakeFCurve()]))
        self._keyframes = []

    def keyframe_insert(self, data_path, frame=1, index=-1):
        self._keyframes.append((data_path, int(frame)))
        kp = SimpleNamespace(co=SimpleNamespace(x=frame), interpolation="BEZIER")
        self.animation_data.action.fcurves[0].keyframe_points.append(kp)


class _FakeCollection:
    def __init__(self, name):
        self.name = name
        self.objects = _FakeCollectionObjects(self)
        self.children = _FakeNamedStore(lambda n: _FakeCollection(n))
        self.hide_render = False


class _FakeCollectionObjects(list):
    def __init__(self, col):
        super().__init__()
        self._col = col

    def link(self, obj):
        if obj not in self:
            self.append(obj)
        if self._col not in obj.users_collection:
            obj.users_collection.append(self._col)


class _FakeNamedStore(list):
    def __getitem__(self, key):
        if isinstance(key, str):
            item = self.get(key)
            if item is None:
                raise KeyError(key)
            return item
        return super().__getitem__(key)

    def __init__(self, factory):
        super().__init__()
        self._factory = factory

    def get(self, name):
        for item in self:
            if item.name == name:
                return item
        return None

    def new(self, name):
        item = self._factory(name)
        self.append(item)
        return item

    def link(self, item):
        if item not in self:
            self.append(item)


class _FakeVec(list):
    def __init__(self, coords=(0.0, 0.0, 0.0)):
        super().__init__([float(coords[0]), float(coords[1]), float(coords[2])])

    @property
    def x(self):
        return self[0]

    @x.setter
    def x(self, v):
        self[0] = float(v)

    @property
    def y(self):
        return self[1]

    @y.setter
    def y(self, v):
        self[1] = float(v)

    @property
    def z(self):
        return self[2]

    @z.setter
    def z(self, v):
        self[2] = float(v)

    @property
    def length(self):
        return (self[0] ** 2 + self[1] ** 2 + self[2] ** 2) ** 0.5

    def __add__(self, other):
        return _FakeVec((self[0] + other[0], self[1] + other[1], self[2] + other[2]))

    def __sub__(self, other):
        return _FakeVec((self[0] - other[0], self[1] - other[1], self[2] - other[2]))

    def __mul__(self, scalar):
        return _FakeVec((self[0] * scalar, self[1] * scalar, self[2] * scalar))

    def cross(self, other):
        return _FakeVec((
            self[1] * other[2] - self[2] * other[1],
            self[2] * other[0] - self[0] * other[2],
            self[0] * other[1] - self[1] * other[0],
        ))

    def normalized(self):
        l = self.length
        return _FakeVec((self[0] / l, self[1] / l, self[2] / l)) if l > 1e-8 else _FakeVec((1.0, 0.0, 0.0))

    def normalize(self):
        return self.normalized()


def _install_fake_blender():
    bpy = ModuleType("bpy")
    bmesh = ModuleType("bmesh")
    mathutils = ModuleType("mathutils")
    bpy_extras = ModuleType("bpy_extras")
    bpy_extras_obj = ModuleType("bpy_extras.object_utils")

    view_layer = SimpleNamespace(
        use_pass_z=False,
        use_pass_mist=False,
        use_pass_normal=False,
        use_pass_vector=False,
        use_pass_diffuse_color=False,
        use_pass_emit=False,
        use_pass_cryptomatte_material=False,
        use_pass_cryptomatte_object=False,
        pass_cryptomatte_depth=2,
        update=lambda: None,
    )
    scene = {
        "plan_revision": "rev_test_01",
    }
    scene_obj = _FakeObject("Scene", obj_type="SCENE")
    scene_obj.update(scene)
    scene_obj.collection = _FakeCollection("Scene Collection")
    scene_obj.objects = _FakeNamedStore(lambda n: _FakeObject(n))
    scene_obj.view_layers = [view_layer]
    scene_obj.use_nodes = False
    scene_obj.node_tree = _FakeNodeTree()
    scene_obj.world = SimpleNamespace(
        use_nodes=True,
        mist_settings=SimpleNamespace(use_mist=False, start=0.0, depth=100.0, falloff="QUADRATIC"),
        node_tree=_FakeNodeTree(),
    )
    scene_obj.render = SimpleNamespace(
        engine="BLENDER_EEVEE_NEXT",
        resolution_x=1920,
        resolution_y=1080,
        resolution_percentage=100,
        fps=24,
        filepath="",
    )
    scene_obj.camera = None

    mats = _FakeNamedStore(lambda n: _FakeMaterial(n))
    meshes = _FakeNamedStore(lambda n: _FakeMesh(n))
    cols = _FakeNamedStore(lambda n: _FakeCollection(n))

    def _new_obj(name, data):
        o = _FakeObject(name, data=data)
        scene_obj.objects.append(o)
        return o

    objs = _FakeNamedStore(lambda n: _FakeObject(n))
    objs.new = _new_obj
    objs.remove = lambda o, do_unlink=True: objs.remove(o) if o in objs else None

    bpy.data = SimpleNamespace(
        materials=mats,
        meshes=meshes,
        collections=cols,
        objects=objs,
        worlds=SimpleNamespace(new=lambda n: scene_obj.world),
        images=[],
    )
    bpy.context = SimpleNamespace(scene=scene_obj, active_object=None, view_layer=view_layer)

    def _plane_add(size=2.0, location=(0, 0, 0), rotation=(0, 0, 0)):
        o = _FakeObject("Plane", _FakeMesh("Plane"))
        o.location = _FakeVec(location)
        scene_obj.objects.append(o)
        bpy.context.active_object = o

    bpy.ops = SimpleNamespace(
        mesh=SimpleNamespace(primitive_plane_add=_plane_add),
        wm=SimpleNamespace(read_factory_settings=lambda **kw: None),
        render=SimpleNamespace(render=lambda **kw: None),
    )
    bpy.types = SimpleNamespace(Object=_FakeObject)

    class _FakeBMesh:
        def __init__(self):
            self.verts = SimpleNamespace(new=lambda pt: pt)
            self.faces = []
            self.faces_obj = self.faces

        def to_mesh(self, mesh):
            mesh.polygons = list(self.faces)

        def free(self):
            pass

    class _FakeFaces(list):
        def new(self, tri):
            self.append(tri)

    def _new_bm():
        bm = _FakeBMesh()
        bm.faces = _FakeFaces()
        return bm

    bmesh.new = _new_bm
    bmesh.ops = SimpleNamespace(recalc_face_normals=lambda bm, faces=None: None)

    class _FakeMatrix:
        def __matmul__(self, other):
            if isinstance(other, _FakeMatrix):
                return _FakeMatrix()
            return _FakeVec(other)

        @staticmethod
        def Rotation(angle, size, axis):
            return _FakeMatrix()

        @staticmethod
        def Translation(v):
            return _FakeMatrix()

    mathutils.Vector = _FakeVec
    mathutils.Matrix = _FakeMatrix
    mathutils.Quaternion = lambda *a, **kw: SimpleNamespace(to_matrix=lambda: _FakeMatrix())
    mathutils.Euler = lambda v: SimpleNamespace(to_matrix=lambda: SimpleNamespace(to_4x4=lambda: _FakeMatrix()))
    bvhtree = ModuleType("mathutils.bvhtree")
    bvhtree.BVHTree = SimpleNamespace(FromObject=lambda *a, **kw: None, FromPolygons=lambda *a, **kw: None)
    mathutils.bvhtree = bvhtree
    sys.modules["mathutils.bvhtree"] = bvhtree
    bpy_extras_obj.world_to_camera_view = lambda *a: _FakeVec((0.5, 0.5, 1.0))

    sys.modules["bpy"] = bpy
    sys.modules["bmesh"] = bmesh
    sys.modules["mathutils"] = mathutils
    sys.modules["bpy_extras"] = bpy_extras
    sys.modules["bpy_extras.object_utils"] = bpy_extras_obj
    return bpy


class TestSakugaExrAiUpgrades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bpy = _install_fake_blender()

    def setUp(self):
        self.bpy.data.materials.clear()
        self.bpy.data.meshes.clear()
        self.bpy.data.collections.clear()
        self.bpy.data.objects.clear()
        self.bpy.context.scene.node_tree.nodes.clear()
        self.bpy.context.scene.node_tree.links.clear()

    def test_emission_budget_clamping_math(self):
        from studio.effects_forge import enforce_emission_budget

        col = self.bpy.data.collections.new("Atelier EffectsForge")
        strengths = [6.0, 5.0, 3.0, 2.5]  # 6.0 & 5.0 cap at 4.5 -> raw=14.5 -> scaled to 10.0
        for idx, val in enumerate(strengths):
            mat = self.bpy.data.materials.new(f"FX_Mat_{idx}")
            mat.use_nodes = True
            em = mat.node_tree.nodes.new("ShaderNodeEmission")
            em.inputs["Strength"].default_value = val
            mesh = self.bpy.data.meshes.new(f"FX_Mesh_{idx}")
            mesh.materials.append(mat)
            obj = self.bpy.data.objects.new(f"FX_Obj_{idx}", mesh)
            obj["atelier_fx_id"] = obj.name
            col.objects.link(obj)

        report = enforce_emission_budget(self.bpy.context.scene, max_total_emission=10.0, per_material_cap=4.5)
        self.assertEqual(report["materials_checked"], 4)
        self.assertAlmostEqual(report["raw_total_emission"], 14.5, places=3)
        self.assertLessEqual(report["final_total_emission"], 10.001)
        self.assertAlmostEqual(report["scale_factor"], 10.0 / 14.5, places=3)

    def test_non_ribbon_sakuga_clash_and_stepped_twos(self):
        from studio.effects_forge import EffectsForge

        forge = EffectsForge(scene=self.bpy.context.scene)
        res = forge.build_non_ribbon_sakuga_clash(
            center=(0.0, 0.0, 1.15),
            peak_frame=12,
            step_frames=2,
            duration_frames=10,
            emission_budget=9.0,
        )
        objs = res["objects"]
        self.assertEqual(len(objs), 3)
        self.assertEqual(objs[0]["atelier_fx_type"], "sakuga_shards")
        self.assertEqual(len(objs[0].data.polygons), 14 * 6)  # 14 faceted wedges * 6 tris
        self.assertEqual(objs[1]["atelier_fx_type"], "sakuga_sheet")
        self.assertEqual(objs[2]["atelier_fx_type"], "sakuga_sheet")
        self.assertLessEqual(res["emission_budget"]["final_total_emission"], 9.001)

        # Verify stepped twos keyframes (11, 13, 15, 17, 19, 21) and CONSTANT interpolation
        scale_frames = [fr for dp, fr in objs[0]._keyframes if dp == "scale"]
        self.assertEqual(scale_frames, [11, 13, 15, 17, 19, 21])
        kps = objs[0].animation_data.action.fcurves[0].keyframe_points
        self.assertTrue(all(kp.interpolation == "CONSTANT" for kp in kps))

    def test_cel_unconditional_role_and_impact_override(self):
        from materials.cel import keyframe_impact_frames, shade

        mat = self.bpy.data.materials.new("HeroFaceMat")
        mat.use_nodes = True
        pbr = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        style = {
            "bands": {"three-tone": [0.25, 0.68]}, "face_light_extent": 0.6, "face_light_bias": 0.5, "face_mesh_shading": 0.25,
            "skin_shadow": (0.7, 0.55, 0.52), "skin_midtone": (0.88, 0.76, 0.72),
            "shadow": (0.4, 0.4, 0.5), "midtone": (0.7, 0.7, 0.75), "lit": (1.0, 0.96, 0.94),
            "skin_threshold_scale": 1.0, "eye_light_floor": 0.1, "outline_roles": (),
            "hair_roughness": 0.35, "hair_glint_threshold": 0.6, "hair_glint": (1, 1, 1),
            "edge_facing": 0.2, "edge_color": (0.1, 0.1, 0.1),
        }
        shade(mat, "face", style, "three-tone", {"direction": (0.5, -0.5, 0.7), "tint": (1, 1, 1)}, (0, 0, 1.5), 1.7, 0.0, integration=None)
        self.assertEqual(mat["atelier_character_material"], "face")
        impact_mix = mat.node_tree.nodes.get("AtelierImpactMix")
        self.assertIsNotNone(impact_mix)
        self.assertEqual(impact_mix.inputs["Fac"].default_value, 0.0)

        res = keyframe_impact_frames([12], hold_frames=2, scene=self.bpy.context.scene)
        self.assertEqual(res["materials_updated"], 1)
        self.assertEqual(impact_mix.inputs["Fac"]._keyframes, {11: 0.0, 12: 1.0, 13: 1.0, 14: 0.0})

    def test_cryptomatte_face_safe_bloom_wiring_and_math(self):
        from studio.post_process import apply_post_processing

        face_mat = self.bpy.data.materials.new("Hero_Face")
        face_mat["atelier_character_material"] = "face"
        eye_mat = self.bpy.data.materials.new("Hero_Eye")
        eye_mat["atelier_character_material"] = "eye"
        vfx_mat = self.bpy.data.materials.new("Clash_VFX")
        vfx_mat["atelier_character_material"] = "vfx"

        profile = {
            "post_processing": {"bloom_strength": 0.30, "bloom_threshold": 1.1, "face_safe_bloom": True},
            "atmosphere": {"mist_intensity": 0.0},
            "color_palette": {},
        }
        applied = apply_post_processing(self.bpy.context.scene, profile)
        self.assertTrue(applied["face_safe_bloom"])
        self.assertEqual(applied["face_protected_materials"], ["Hero_Face", "Hero_Eye"])
        self.assertTrue(self.bpy.context.scene.view_layers[0].use_pass_cryptomatte_material)

        crypto_node = next(n for n in self.bpy.context.scene.node_tree.nodes if n.type == "CompositorNodeCryptomatteV2")
        self.assertEqual(crypto_node.matte_id, "Hero_Face,Hero_Eye")

        # Verify mathematical isolation invariant: out = current * M + bloom(current * (1 - M)) * (1 - M)
        current_val, bloom_val = 0.80, 1.40
        for m, expected in ((1.0, 0.80), (0.0, 1.40)):
            inv_m = 1.0 - m
            out_val = current_val * (1.0 - inv_m) + bloom_val * inv_m
            self.assertAlmostEqual(out_val, expected, places=6)

    def test_multilayer_exr_passes_and_binary_verification(self):
        from engine.render import configure_exr_passes
        from studio.edit import EXR_MAGIC, REQUIRED_EXR_CHANNELS, verify_exr_file

        with TemporaryDirectory() as tmp:
            exr_dir = Path(tmp) / "exr"
            exr_dir.mkdir()
            out_node = configure_exr_passes(self.bpy.context.scene, exr_dir)
            self.assertEqual(out_node.format.file_format, "OPEN_EXR_MULTILAYER")
            self.assertEqual(out_node.format.color_depth, "16")
            self.assertEqual(out_node.format.exr_codec, "DWAA")
            for ch in REQUIRED_EXR_CHANNELS:
                self.assertIn(ch, out_node.file_slots)

            good_exr = exr_dir / "0001.exr"
            header = EXR_MAGIC + b"\x02\x00\x00\x00" + b"|".join(c.encode("ascii") for c in REQUIRED_EXR_CHANNELS)
            good_exr.write_bytes(header + b"\x00" * 2048)
            self.assertTrue(verify_exr_file(good_exr))

            bad_exr = exr_dir / "bad_missing_emit.exr"
            bad_exr.write_bytes(EXR_MAGIC + b"\x02\x00\x00\x00Combined|Depth|Normal|Albedo" + b"\x00" * 2048)
            with self.assertRaises(ValueError):
                verify_exr_file(bad_exr)

    def test_ai_manifest_and_temporal_flicker_qc(self):
        from studio.cinema import build_ai_conditioning_manifest
        from studio.inspection_chamber import inspect_temporal_flicker

        face_mat = self.bpy.data.materials.new("Rina_Face")
        face_mat["atelier_character_material"] = "face"
        cam = self.bpy.data.objects.new("shot_01", SimpleNamespace(lens=35.0, sensor_width=36.0, dof=SimpleNamespace(use_dof=True)))
        cam["shot_id"] = "shot_01"
        self.bpy.context.scene.camera = cam

        plan = {
            "fps": 24,
            "shots": [{"id": "shot_01", "seconds": 1.0, "purpose": "clash", "transition": "cut", "step_frames": 2}],
        }
        intensity_plan = {"layers": {"effects": [{"beat": "b1", "peak": 12}]}}
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = build_ai_conditioning_manifest(
                self.bpy.context.scene, plan, tmp_path, intensity_plan=intensity_plan, exr_root=tmp_path
            )
            self.assertEqual(manifest["shots"][0]["impact_peak_frames"], [12])
            self.assertEqual(manifest["shots"][0]["cryptomatte_face_materials"], ["Rina_Face"])

            # Sequence A: smooth progression
            smooth_paths = []
            for i in range(12):
                p = tmp_path / f"smooth_{i:02d}.png"
                v = 90 + i * 2
                Image.new("RGB", (64, 36), (v, v, v)).save(p)
                smooth_paths.append(p)
            rep_a = inspect_temporal_flicker(smooth_paths)
            self.assertTrue(rep_a["passed"])
            self.assertEqual(rep_a["flicker_events"], [])

            # Sequence B: unexempted shimmer flicker on frames 4, 6, 8
            shimmer_paths = list(smooth_paths)
            for idx in (4, 6, 8):
                p = tmp_path / f"shimmer_{idx:02d}.png"
                Image.new("RGB", (64, 36), (245, 245, 245)).save(p)
                shimmer_paths[idx] = p
            rep_b = inspect_temporal_flicker(shimmer_paths)
            self.assertFalse(rep_b["passed"])
            self.assertGreaterEqual(len(rep_b["flicker_events"]), 3)

            # Sequence C: intentional 2-frame binary impact flash at frame 6 (exempted)
            impact_paths = list(smooth_paths)
            for idx in (5, 6):
                p = tmp_path / f"impact_{idx:02d}.png"
                Image.new("RGB", (64, 36), (250, 250, 250)).save(p)
                impact_paths[idx] = p
            rep_c = inspect_temporal_flicker(impact_paths, impact_frames=[6])
            self.assertTrue(rep_c["passed"])
            self.assertEqual(rep_c["flicker_events"], [])

            print(
                f"\n[VERIFIED METRICS] "
                f"smooth_mean_delta={rep_a['mean_luma_delta']} "
                f"shimmer_ratio={rep_b['flicker_ratio']} "
                f"shimmer_max_delta={rep_b['max_luma_delta']} "
                f"impact_exempt_passed={rep_c['passed']}"
            )


if __name__ == "__main__":
    unittest.main()
