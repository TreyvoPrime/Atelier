"""Verification tests for Wave 2 Blender (bpy) adapters using a deterministic mock bpy/bmesh/mathutils harness."""
import math
import sys
import types
import unittest
import numpy as np


def _install_mock_blender():
    """Install lightweight pure-Python mocks for bpy, bmesh, and mathutils in sys.modules."""

    class MockVector:
        def __init__(self, coords=(0.0, 0.0, 0.0)):
            self._v = np.array([float(coords[0]), float(coords[1]), float(coords[2])], dtype=np.float64)

        @property
        def x(self):
            return float(self._v[0])

        @x.setter
        def x(self, val):
            self._v[0] = float(val)

        @property
        def y(self):
            return float(self._v[1])

        @y.setter
        def y(self, val):
            self._v[1] = float(val)

        @property
        def z(self):
            return float(self._v[2])

        @z.setter
        def z(self, val):
            self._v[2] = float(val)

        @property
        def length(self):
            return float(np.linalg.norm(self._v))

        def normalized(self):
            n = self.length
            return MockVector(self._v / n if n > 1e-8 else (0.0, 0.0, 1.0))

        def cross(self, other):
            return MockVector(np.cross(self._v, other._v))

        def copy(self):
            return MockVector(self._v)

        def to_track_quat(self, track, up):
            return MockQuaternion((1.0, 0.0, 0.0, 0.0))

        def __add__(self, other):
            return MockVector(self._v + other._v)

        def __sub__(self, other):
            return MockVector(self._v - other._v)

        def __mul__(self, s):
            return MockVector(self._v * float(s))

        def __rmul__(self, s):
            return MockVector(self._v * float(s))

        def __iter__(self):
            return iter((float(self._v[0]), float(self._v[1]), float(self._v[2])))

    class MockEuler:
        def __init__(self, vals=(0.0, 0.0, 0.0)):
            self.x, self.y, self.z = float(vals[0]), float(vals[1]), float(vals[2])

        def rotate_axis(self, axis, angle_rad):
            if axis == "Z":
                self.z += float(angle_rad)
            elif axis == "X":
                self.x += float(angle_rad)
            elif axis == "Y":
                self.y += float(angle_rad)

        def make_compatible(self, other):
            pass

        def copy(self):
            return MockEuler((self.x, self.y, self.z))

    class MockQuaternion:
        def __init__(self, axis_or_wxyz=(1.0, 0.0, 0.0, 0.0), angle=None):
            if angle is not None:
                ax = np.asarray(list(axis_or_wxyz), dtype=np.float64)
                n = np.linalg.norm(ax)
                ax = ax / n if n > 1e-8 else np.array([0.0, 0.0, 1.0])
                half = float(angle) * 0.5
                s = math.sin(half)
                self.w, self.x, self.y, self.z = math.cos(half), float(ax[0] * s), float(ax[1] * s), float(ax[2] * s)
            else:
                vals = list(axis_or_wxyz)
                self.w, self.x, self.y, self.z = float(vals[0]), float(vals[1]), float(vals[2]), float(vals[3])

        def to_euler(self):
            return MockEuler((self.x, self.y, self.z))

        def copy(self):
            return MockQuaternion((self.w, self.x, self.y, self.z))

        def __matmul__(self, other):
            w1, x1, y1, z1 = self.w, self.x, self.y, self.z
            w2, x2, y2, z2 = other.w, other.x, other.y, other.z
            return MockQuaternion((
                w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
                w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            ))

    class MockKeyframePoint:
        def __init__(self, frame, value):
            self.frame = frame
            self.value = value
            self.interpolation = "BEZIER"

    class MockFCurve:
        def __init__(self, data_path):
            self.data_path = data_path
            self.keyframe_points = []

    class MockAction:
        def __init__(self):
            self.fcurves = []

        def ensure_fcurve(self, data_path):
            for f in self.fcurves:
                if f.data_path == data_path:
                    return f
            fc = MockFCurve(data_path)
            self.fcurves.append(fc)
            return fc

    class MockAnimData:
        def __init__(self):
            self.action = MockAction()

    class MockAnimatable:
        def __init__(self):
            self.animation_data = MockAnimData()
            self._keyframes = {}

        def keyframe_insert(self, prop, frame=1):
            val = getattr(self, prop)
            if hasattr(val, "copy"):
                val = val.copy()
            elif isinstance(val, tuple):
                val = tuple(val)
            self._keyframes.setdefault(prop, {})[int(frame)] = val
            fc = self.animation_data.action.ensure_fcurve(prop)
            fc.keyframe_points.append(MockKeyframePoint(int(frame), val))

    class MockBone(MockAnimatable):
        def __init__(self, name, rig):
            super().__init__()
            self.name = name
            self._rig = rig
            self.rotation_mode = "QUATERNION"
            self.rotation_quaternion = MockQuaternion((1.0, 0.0, 0.0, 0.0))

        def keyframe_insert(self, prop, frame=1):
            val = getattr(self, prop).copy()
            self._keyframes.setdefault(prop, {})[int(frame)] = val
            fc = self._rig.animation_data.action.ensure_fcurve(f'pose.bones["{self.name}"].{prop}')
            fc.keyframe_points.append(MockKeyframePoint(int(frame), val))

    class MockDOF(MockAnimatable):
        def __init__(self):
            super().__init__()
            self.use_dof = False
            self.aperture_fstop = 5.6
            self.focus_distance = 5.0

    class MockCameraData(MockAnimatable):
        def __init__(self, name):
            super().__init__()
            self.name = name
            self.type = "PERSP"
            self.lens = 50.0
            self.sensor_width = 36.0
            self.clip_start = 0.1
            self.clip_end = 1000.0
            self.shift_x = 0.0
            self.shift_y = 0.0
            self.ortho_scale = 6.0
            self.show_composition_thirds = False
            self.show_safe_areas = False
            self.dof = MockDOF()

    class MockVertex:
        def __init__(self, co):
            self.co = MockVector(co)

    class MockMesh:
        def __init__(self, name):
            self.name = name
            self.vertices = []
            self.faces = []
            self.materials = []

        def update(self):
            pass

    class MockObject(MockAnimatable):
        def __init__(self, name, data=None):
            super().__init__()
            self.name = name
            self.data = data
            self.type = "CAMERA" if isinstance(data, MockCameraData) else ("MESH" if isinstance(data, MockMesh) else "ARMATURE")
            self.location = MockVector((0.0, 0.0, 0.0))
            self.rotation_euler = MockEuler()
            self.scale = (1.0, 1.0, 1.0)
            self._props = {}
            self.visible_shadow = True
            self.visible_diffuse = True
            self.visible_glossy = True
            self.visible_transmission = True
            self.pose = types.SimpleNamespace(bones={})

        def __setitem__(self, k, v):
            self._props[k] = v

        def __getitem__(self, k):
            return self._props[k]

        def get(self, k, default=None):
            return self._props.get(k, default)

    class MockCollection:
        def __init__(self, name="Collection"):
            self.name = name
            self.objects = types.SimpleNamespace(link=lambda obj: self._objs.append(obj))
            self._objs = []
            self.children = types.SimpleNamespace(link=lambda c: None)

    class MockMarker:
        def __init__(self, name, frame):
            self.name = name
            self.frame = frame
            self.camera = None

    class MockMarkers(list):
        def new(self, name, frame=1):
            m = MockMarker(name, frame)
            self.append(m)
            return m

    class MockScene:
        def __init__(self):
            self.collection = MockCollection()
            self.objects = []
            self.timeline_markers = MockMarkers()
            self.render = types.SimpleNamespace(fps=24, resolution_x=1080, resolution_y=1920, resolution_percentage=100)
            self.world = types.SimpleNamespace(mist_settings=types.SimpleNamespace(use_mist=False, start=0.0, depth=25.0, falloff="QUADRATIC"))
            self.frame_current = 1
            self.frame_end = 24
            self.camera = None
            self._props = {}

        def frame_set(self, f):
            self.frame_current = int(f)

        def ray_cast(self, deps, origin, direction, distance=1000.0):
            return (False, MockVector(), MockVector((0, 0, 1)), -1, None, None)

        def __setitem__(self, k, v):
            self._props[k] = v

        def __getitem__(self, k):
            return self._props[k]

        def get(self, k, default=None):
            return self._props.get(k, default)

    # Mock bmesh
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
            if layer not in self._layers:
                self._layers[layer] = MockUVData()
            return self._layers[layer]

    class MockBMFace:
        def __init__(self, verts):
            self.verts = verts
            self.smooth = True
            self.loops = [MockBMLoop() for _ in verts]

    class MockBMesh:
        def __init__(self):
            self._verts = []
            self.faces = []
            self.verts = types.SimpleNamespace(
                new=lambda co: (self._verts.append(MockBMVert(co)) or self._verts[-1]),
                ensure_lookup_table=lambda: None,
            )
            self.loops = types.SimpleNamespace(layers=types.SimpleNamespace(uv=types.SimpleNamespace(verify=lambda: "uv")))
            self.faces = _FaceList()

        def to_mesh(self, mesh):
            mesh.vertices = [MockVertex(v.co) for v in self._verts]
            mesh.faces = list(self.faces)

        def free(self):
            pass

    class _FaceList(list):
        def new(self, verts):
            f = MockBMFace(verts)
            self.append(f)
            return f

    # Populate bpy
    scene = MockScene()
    bpy_mod = types.ModuleType("bpy")
    bpy_mod.context = types.SimpleNamespace(scene=scene, evaluated_depsgraph_get=lambda: object(), view_layer=types.SimpleNamespace(update=lambda: None))
    bpy_mod.data = types.SimpleNamespace(
        cameras=types.SimpleNamespace(new=lambda name: MockCameraData(name)),
        meshes=types.SimpleNamespace(new=lambda name: MockMesh(name)),
        objects=types.SimpleNamespace(new=lambda name, data=None: MockObject(name, data)),
        materials=types.SimpleNamespace(new=lambda name: types.SimpleNamespace(name=name, use_nodes=False, node_tree=types.SimpleNamespace(nodes=types.SimpleNamespace(clear=lambda: None, new=lambda t: types.SimpleNamespace(location=(0,0), inputs={}, outputs={})), links=types.SimpleNamespace(new=lambda a,b: None)), surface_render_method="DITHERED", **{})),
        collections=types.SimpleNamespace(new=lambda name: MockCollection(name)),
    )

    bmesh_mod = types.ModuleType("bmesh")
    bmesh_mod.new = lambda: MockBMesh()
    bmesh_mod.ops = types.SimpleNamespace(recalc_face_normals=lambda bm, faces=None: None)

    mathutils_mod = types.ModuleType("mathutils")
    mathutils_mod.Vector = MockVector
    mathutils_mod.Euler = MockEuler
    mathutils_mod.Quaternion = MockQuaternion

    sys.modules["bpy"] = bpy_mod
    sys.modules["bmesh"] = bmesh_mod
    bpy_extras_mod = types.ModuleType("bpy_extras")
    bpy_extras_obj_mod = types.ModuleType("bpy_extras.object_utils")
    bpy_extras_obj_mod.world_to_camera_view = lambda scene, obj, coord: MockVector((0.5, 0.5, 1.0))
    bpy_extras_mod.object_utils = bpy_extras_obj_mod

    sys.modules["mathutils"] = mathutils_mod
    sys.modules["bpy_extras"] = bpy_extras_mod
    sys.modules["bpy_extras.object_utils"] = bpy_extras_obj_mod
    return bpy_mod, MockObject, MockBone, MockQuaternion


class Wave2BpyAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bpy, cls.MockObject, cls.MockBone, cls.MockQuaternion = _install_mock_blender()
        # Stub minimal dependencies for terrain.decals & studio.cinema if not unpacked
        for mod_name, attrs in [
            ("studio.art_direction", {"resolve_profile": lambda p: {}}),
            ("terrain.materials", {"load_image_cached": lambda p: None}),
            ("PIL.Image", {"fromarray": lambda *a, **k: types.SimpleNamespace(save=lambda *x, **y: None)}),
            ("PIL.ImageDraw", {"Draw": lambda *a, **k: types.SimpleNamespace()}),
            ("PIL", {}),
            ("engine", {}),
            ("engine.spec", {"ROOT": ".", "read": lambda p: {}, "asset_record": lambda n: {}}),
            ("engine.render", {"build": lambda *a, **k: None, "write_frame": lambda *a, **k: None}),
            ("studio.architecture", {"Kit": object, "linear": lambda c: (1.0, 1.0, 1.0)}),
            ("studio.direction", {"propose": lambda *a, **k: None, "validate": lambda *a, **k: None, "shot_camera": lambda *a, **k: {}, "shot_ranges": lambda *a, **k: []}),
            ("studio.world", {"fingerprint": lambda *a, **k: "", "layout": lambda *a, **k: None, "check_locks": lambda *a, **k: None, "sample_references": lambda *a, **k: []}),
            ("production.assets", {"prepare": lambda *a, **k: None}),
        ]:
            if mod_name not in sys.modules:
                m = types.ModuleType(mod_name)
                for k, v in attrs.items():
                    setattr(m, k, v)
                sys.modules[mod_name] = m
        if "PIL" in sys.modules:
            sys.modules["PIL"].Image = sys.modules.get("PIL.Image")
            sys.modules["PIL"].ImageDraw = sys.modules.get("PIL.ImageDraw")

    def test_terrain_battle_bpy_mesh_crater_and_fog(self):
        from terrain.anime_battle import AnimeBattleTerrainSpec, AnimeDepthFogProfile
        from terrain.anime_battle_bpy import (
            apply_crater_and_decals_bpy,
            apply_depth_fog_to_scene_bpy,
            build_anime_battle_mesh_bpy,
        )

        scene = self.bpy.context.scene
        spec = AnimeBattleTerrainSpec(width=60.0, length=60.0, grid_x=21, grid_y=21, arena_radius=12.0, seed=3)
        built = build_anime_battle_mesh_bpy(scene, spec, name="BattleArena", step=1)
        obj = built["object"]
        self.assertTrue(obj["atelier_anime_battle_terrain"])
        self.assertEqual(built["poly_count"], 2 * 20 * 20)
        # Every face must be flat-faceted (smooth=False) for cel shading
        self.assertTrue(all(not f.smooth for f in obj.data.faces))

        center_idx = 10 * 21 + 10
        z_before = obj.data.vertices[center_idx].co.z

        # Patch generate_decal_textures/build_decal_material cleanly if PIL/nodes mocked
        import terrain.decals as decals_mod
        decals_mod.build_decal_material = lambda dtype, profile="cinematic_anime": types.SimpleNamespace(name=f"Mat_{dtype}")

        crater_res = apply_crater_and_decals_bpy(
            built["heightfield"],
            spec.width,
            spec.length,
            (0.0, 0.0),
            radius=5.0,
            depth=1.4,
            scene=scene,
            terrain_obj=obj,
        )
        z_after = obj.data.vertices[center_idx].co.z
        self.assertLess(z_after, z_before - 1.0)
        self.assertEqual(len(crater_res["decals"]), 3)

        fog = apply_depth_fog_to_scene_bpy(scene, camera_eye=(0.0, -10.0, 2.0), profile=AnimeDepthFogProfile())
        self.assertTrue(scene.world.mist_settings.use_mist)
        self.assertIn("atelier_wave2_depth_fog", scene._props)
        self.assertTrue(fog["atmosphere_recipe"]["layered_fog"])

    def test_action_cinema_bpy_rig_and_safe_zone(self):
        from director.core import EmotionalBeat, ProductionDirectionProfile
        from studio.action_cinema_bpy import apply_action_camera_rig_bpy

        stage = self.bpy.context.scene
        prof = ProductionDirectionProfile.from_preset("erd", "action_short")
        beat = EmotionalBeat("b_clash", "blade_clash_climax", 1.0, start_emotion="tense", end_emotion="furious", camera_emphasis="climax")

        shot = {
            "id": "shot-w2-01",
            "seconds": 0.5,
            "lens": 35.0,
            "movement": "crash_zoom",
            "zoom_multiplier": 2.2,
            "eye": [0.0, -1.4, 1.4],
            "aim": [0.0, 0.0, 1.4],
        }
        pts = {"head": (0.0, 0.0, 1.72), "sword_tip": (1.0, 0.0, 1.4)}
        res = apply_action_camera_rig_bpy(stage, shot, offset=1, fps=24, beat=beat, profile=prof, safe_zone_points=pts)
        cam_obj = res["camera"]
        self.assertTrue(cam_obj["wave2_action_camera"])
        self.assertGreater(len(res["safe_adjustments"]), 0)
        # Crash zoom must increase focal length over the shot
        lens_keys = cam_obj.data._keyframes["lens"]
        self.assertGreater(lens_keys[max(lens_keys)], lens_keys[min(lens_keys)])
        # Dutch tilt on EmotionalBeat peak must produce non-zero Z roll
        rot_keys = cam_obj._keyframes["rotation_euler"]
        self.assertNotAlmostEqual(rot_keys[min(rot_keys)].z, 0.0, places=3)

    def test_combat_motion_bpy_stepped_hitstop_and_smear(self):
        from animation.combat_motion import CombatTimingSpec
        from animation.combat_motion_bpy import (
            apply_hitstop_plateau_bpy,
            apply_smear_vectors_bpy,
            apply_stepped_combat_curve_bpy,
        )

        scene = self.bpy.context.scene
        rig = self.MockObject("KordianRig")
        rig.pose.bones["upper_arm.R"] = self.MockBone("upper_arm.R", rig)

        spec = CombatTimingSpec(hitstop_jitter=0.0)
        stepped = apply_stepped_combat_curve_bpy(
            scene,
            rig,
            "upper_arm.R",
            (1.0, 0.0, 0.0),
            90.0,
            start_frame=1,
            end_frame=12,
            spec=spec,
            step_mode="twos",
        )
        self.assertEqual(stepped["frames"], 12)
        self.assertGreater(stepped["constant_keyframes"], 0)
        # Verify CONSTANT interpolation was set on F-curve keyframes
        fcu = rig.animation_data.action.fcurves[0]
        self.assertTrue(all(kp.interpolation == "CONSTANT" for kp in fcu.keyframe_points))

        # Hitstop plateau locks exact quaternion across 4 frames
        hitstop = apply_hitstop_plateau_bpy(scene, rig, ["upper_arm.R"], start_frame=13, hold_frames=4)
        self.assertEqual(hitstop["hold_frames"], 4)
        q_keys = rig.pose.bones["upper_arm.R"]._keyframes["rotation_quaternion"]
        self.assertAlmostEqual(q_keys[13].w, q_keys[16].w, places=6)

        # Smear vectors preserve volume: sx * sy * sz == 1.0
        sword = self.MockObject("SwordMesh")
        t = np.linspace(0.0, 1.0, 7)
        positions = np.stack([t * 3.5, np.zeros_like(t), np.ones_like(t) * 1.3], axis=-1)
        smears = apply_smear_vectors_bpy(sword, positions, dt=1.0 / 24.0, camera_eye=(0.0, -5.0, 1.3), camera_aim=(1.75, 0.0, 1.3))
        self.assertGreater(len(sword["wave2_smear_frames"]), 0)
        for frame, sc in sword._keyframes["scale"].items():
            vol = sc[0] * sc[1] * sc[2]
            self.assertAlmostEqual(vol, 1.0, places=2)


    def test_existing_module_hooks_integration(self):
        from director.core import ProductionDirectionProfile
        from studio.cinema import camera_for
        from terrain.decals import place_crater_decals
        from production.performance import apply_combat_performance_pass
        import terrain.decals as decals_mod

        decals_mod.build_decal_material = lambda dtype, profile="cinematic_anime": types.SimpleNamespace(name=f"Mat_{dtype}")

        stage = self.bpy.context.scene
        prof = ProductionDirectionProfile.from_preset("erd", "action_short")
        whip_shot = {
            "id": "shot-hook-01",
            "seconds": 0.4,
            "lens": 42.0,
            "movement": "whip_pan",
            "eye": [0.0, -3.5, 1.5],
            "aim": [0.0, 0.0, 1.5],
            "aim_end": [2.5, 0.0, 1.5],
            "profile": prof,
        }
        frame_count = camera_for(stage, whip_shot, offset=1, fps=24)
        self.assertEqual(frame_count, round(0.4 * 24))
        cam_obj = next(o for o in stage.collection._objs if o.name == "shot-hook-01")
        self.assertTrue(cam_obj["wave2_action_camera"])
        self.assertGreater(cam_obj["wave2_motion_blur_hint"], 0.0)

        from terrain.anime_battle import apply_impact_crater
        hf = np.zeros((11, 11), dtype=float)
        crater = apply_impact_crater(hf, 40.0, 40.0, (0.0, 0.0), radius=4.0, depth=1.0)
        placed = place_crater_decals(crater, scene=stage)
        self.assertEqual(len(placed), 3)

        applied_calls = []
        mock_perf = types.SimpleNamespace(apply=lambda channels: applied_calls.append(channels))
        perf_res = apply_combat_performance_pass(
            stage,
            mock_perf,
            {"sword_swing": 1.0},
            start_frame=1,
            num_frames=12,
            step_mode="twos",
        )
        self.assertEqual(len(applied_calls), 12)
        self.assertIn("stepped_curve", perf_res)

if __name__ == "__main__":
    unittest.main()
