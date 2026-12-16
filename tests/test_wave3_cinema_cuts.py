"""Verification tests for Wave 3 Cinema & Editing Upgrades (AoT Reels Cuts, Hero Isolation,
Aerial Dive, Lateral Parallax Track, and Pure-Python/NumPy Tactical HUD) with PIL blocked
and a deterministic Blender (bpy) mock harness.
"""
import importlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest
import numpy as np


def _block_pil():
    """Block PIL/Pillow imports to enforce pure-Python/NumPy + Blender compatibility."""
    for mod_name in list(sys.modules):
        if mod_name == "PIL" or mod_name.startswith("PIL."):
            sys.modules.pop(mod_name, None)
    sys.modules["PIL"] = None
    sys.modules["PIL.Image"] = None
    sys.modules["PIL.ImageDraw"] = None


def _install_mock_blender():
    """Install lightweight pure-Python mocks for bpy, bmesh, mathutils, and bpy_extras."""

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
        def __init__(self, axis_or_wxyz=(1.0, 0.0, 0.0, 0.0)):
            vals = list(axis_or_wxyz)
            self.w, self.x, self.y, self.z = float(vals[0]), float(vals[1]), float(vals[2]), float(vals[3])

        def to_euler(self):
            return MockEuler((self.x, self.y, self.z))

        def copy(self):
            return MockQuaternion((self.w, self.x, self.y, self.z))

    class MockAnimatable:
        def __init__(self):
            self._keyframes = {}

        def keyframe_insert(self, prop, frame=1):
            val = getattr(self, prop, None)
            if hasattr(val, "copy"):
                val = val.copy()
            self._keyframes.setdefault(prop, {})[int(frame)] = val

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

    class MockObject(MockAnimatable):
        def __init__(self, name, data=None):
            super().__init__()
            self.name = name
            self.data = data
            self.type = "CAMERA" if isinstance(data, MockCameraData) else "MESH"
            self.location = MockVector((0.0, 0.0, 0.0))
            self.rotation_euler = MockEuler()
            self.pass_index = 0
            self._props = {}

        def __setitem__(self, k, v):
            self._props[k] = v

        def __getitem__(self, k):
            return self._props[k]

        def get(self, k, default=None):
            return self._props.get(k, default)

    class MockSocket:
        def __init__(self, name, default_value=0.0):
            self.name = name
            self.default_value = default_value

    class MockNode:
        def __init__(self, node_type):
            self.name = node_type
            self.type = "COMPOSITE" if node_type == "CompositorNodeComposite" else node_type
            self.location = (0, 0)
            self.blend_type = "MIX"
            self.correction_method = "LIFT_GAMMA_GAIN"
            self.operation = "ADD"
            self.use_clamp = False
            self.glare_type = "BLOOM"
            self.layer_name = ""
            self.matte_id = ""
            self.index = 0
            self.use_antialiasing = True
            self.image = None
            self.lift = (1.0, 1.0, 1.0)
            self.gamma = (1.0, 1.0, 1.0)
            self.gain = (1.0, 1.0, 1.0)
            self.inputs = {
                "Image": MockSocket("Image"),
                "Mist": MockSocket("Mist"),
                "Fac": MockSocket("Fac", 0.5),
                "Value": MockSocket("Value", 0.0),
                "ID value": MockSocket("ID value", 0.0),
                "Contrast": MockSocket("Contrast", 0.0),
                "Bright": MockSocket("Bright", 0.0),
                "Saturation": MockSocket("Saturation", 1.0),
                "From Min": MockSocket("From Min", 0.0),
                "From Max": MockSocket("From Max", 1.0),
                "To Min": MockSocket("To Min", 0.0),
                "To Max": MockSocket("To Max", 1.0),
                "Threshold": MockSocket("Threshold", 1.0),
                "Strength": MockSocket("Strength", 0.1),
                0: MockSocket(0, 0.0),
                1: MockSocket(1, (0.0, 0.0, 0.0, 1.0)),
                2: MockSocket(2, (1.0, 1.0, 1.0, 1.0)),
            }
            self.outputs = {
                "Image": MockSocket("Image"),
                "Mist": MockSocket("Mist"),
                "Value": MockSocket("Value"),
                "Matte": MockSocket("Matte"),
                "Alpha": MockSocket("Alpha"),
                "IndexOB": MockSocket("IndexOB"),
            }
            for s_name, s_obj in list(self.inputs.items()):
                s_obj.node = self
            for s_name, s_obj in list(self.outputs.items()):
                s_obj.node = self

    class MockLink:
        def __init__(self, from_socket, to_socket):
            self.from_socket = from_socket
            self.to_socket = to_socket
            self.from_node = getattr(from_socket, "node", None)
            self.to_node = getattr(to_socket, "node", None)

    class MockLinks(list):
        def new(self, from_socket, to_socket):
            lk = MockLink(from_socket, to_socket)
            self.append(lk)
            return lk

    class MockNodes(list):
        def new(self, node_type):
            n = MockNode(node_type)
            self.append(n)
            return n

    class MockNodeTree:
        def __init__(self):
            self.nodes = MockNodes()
            self.links = MockLinks()

    class MockStrip(MockAnimatable):
        def __init__(self, name, channel, frame_start, frame_duration, kind="MOVIE"):
            super().__init__()
            self.name = name
            self.channel = channel
            self.frame_start = frame_start
            self.frame_duration = frame_duration
            self.frame_final_end = frame_start + frame_duration
            self.kind = kind
            self.blend_type = "ALPHA_OVER"
            self.blend_alpha = 1.0
            self.size_x = 0.0
            self.size_y = 0.0
            self.color = (1.0, 1.0, 1.0)
            self.volume = 1.0
            self.pan = 0.0

    class MockStrips(list):
        def __init__(self, default_durations=None):
            super().__init__()
            self._durations = default_durations or {}

        def new_movie(self, name, filepath, channel=1, frame_start=1):
            dur = self._durations.get(name, 24)
            s = MockStrip(name, channel, frame_start, dur, kind="MOVIE")
            self.append(s)
            return s

        def new_effect(self, name, effect_type, channel=1, frame_start=1, frame_end=2, seq1=None):
            s = MockStrip(name, channel, frame_start, max(1, frame_end - frame_start), kind=effect_type)
            self.append(s)
            return s

        def new_sound(self, name, filepath, channel=1, frame_start=1):
            s = MockStrip(name, channel, frame_start, 24, kind="SOUND")
            self.append(s)
            return s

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

    class MockCollection:
        def __init__(self, name="Collection"):
            self.name = name
            self._objs = []
            self.objects = types.SimpleNamespace(link=lambda obj: self._objs.append(obj))

    class MockViewLayer:
        def __init__(self):
            self.use_pass_mist = False
            self.use_pass_object_index = False
            self.use_pass_cryptomatte_material = False
            self.use_pass_cryptomatte_object = False
            self.pass_cryptomatte_depth = 6

    class MockImage:
        def __init__(self, name, width, height):
            self.name = name
            self.size = (width, height)
            self.pixels = []

    class MockImages(dict):
        def new(self, name, width=64, height=64, alpha=True):
            im = MockImage(name, width, height)
            self[name] = im
            return im

    class MockScene:
        def __init__(self):
            self.collection = MockCollection()
            self.objects = []
            self.timeline_markers = MockMarkers()
            self.view_layers = [MockViewLayer()]
            self.use_nodes = False
            self.node_tree = MockNodeTree()
            self.render = types.SimpleNamespace(
                fps=24,
                resolution_x=1080,
                resolution_y=1920,
                resolution_percentage=100,
                filepath="",
                image_settings=types.SimpleNamespace(file_format="PNG"),
                ffmpeg=types.SimpleNamespace(format="MPEG4", codec="H264", audio_codec="NONE"),
            )
            self.view_settings = types.SimpleNamespace(view_transform="Standard")
            self.world = types.SimpleNamespace(mist_settings=types.SimpleNamespace(use_mist=False, start=0.0, depth=25.0, falloff="QUADRATIC"))
            self.frame_current = 1
            self.frame_end = 24
            self.camera = None
            self._props = {}
            self._seq_strips = MockStrips()

        def sequence_editor_create(self):
            return types.SimpleNamespace(strips=self._seq_strips)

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

    scene = MockScene()
    bpy_mod = types.ModuleType("bpy")
    bpy_mod.context = types.SimpleNamespace(
        scene=scene,
        evaluated_depsgraph_get=lambda: object(),
        view_layer=types.SimpleNamespace(update=lambda: None),
    )
    bpy_mod.data = types.SimpleNamespace(
        cameras=types.SimpleNamespace(new=lambda name: MockCameraData(name)),
        objects=types.SimpleNamespace(new=lambda name, data=None: MockObject(name, data)),
        materials=[],
        images=MockImages(),
        worlds=types.SimpleNamespace(new=lambda name: scene.world),
    )
    bpy_mod.ops = types.SimpleNamespace(
        wm=types.SimpleNamespace(
            read_factory_settings=lambda use_empty=True: None,
            save_as_mainfile=lambda **kw: None,
        )
    )

    class MockMatrix:
        @staticmethod
        def Identity(n=4):
            return MockMatrix()

    mathutils_mod = types.ModuleType("mathutils")
    mathutils_mod.Vector = MockVector
    mathutils_mod.Euler = MockEuler
    mathutils_mod.Quaternion = MockQuaternion
    mathutils_mod.Matrix = MockMatrix

    bpy_extras_mod = types.ModuleType("bpy_extras")
    bpy_extras_obj = types.ModuleType("bpy_extras.object_utils")
    bpy_extras_obj.world_to_camera_view = lambda sc, cam, pt: MockVector((0.5, 0.5, 5.0))

    bmesh_mod = types.ModuleType("bmesh")
    bmesh_mod.new = lambda: types.SimpleNamespace(free=lambda: None)
    bmesh_mod.ops = types.SimpleNamespace(recalc_face_normals=lambda bm, faces=None: None)
    sys.modules["bpy"] = bpy_mod
    sys.modules["bmesh"] = bmesh_mod
    sys.modules["mathutils"] = mathutils_mod
    sys.modules["bpy_extras"] = bpy_extras_mod
    sys.modules["bpy_extras.object_utils"] = bpy_extras_obj
    return scene, bpy_mod


_SAVED_PIL = {k: sys.modules.get(k) for k in ("PIL", "PIL.Image", "PIL.ImageDraw")}
_MOCK_SCENE, _MOCK_BPY = _install_mock_blender()

import studio.action_cinema as action_cinema
import studio.action_cinema_bpy as action_cinema_bpy
import studio.cinema as cinema
import studio.direction as direction
import studio.edit as edit
import studio.post_process as post_process
import studio.tactical_hud as tactical_hud

importlib.reload(action_cinema)
importlib.reload(action_cinema_bpy)
importlib.reload(cinema)
importlib.reload(direction)
importlib.reload(edit)
importlib.reload(post_process)
importlib.reload(tactical_hud)


class Wave3CinemaCutsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _block_pil()
        for mod in (action_cinema, action_cinema_bpy, cinema, direction, edit, post_process, tactical_hud):
            importlib.reload(mod)

    @classmethod
    def tearDownClass(cls):
        for k, v in _SAVED_PIL.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_pil_is_blocked(self):
        with self.assertRaises(ImportError):
            import PIL  # noqa: F401

    def test_beat_synced_rapid_cuts_transitions_and_loop_seam(self):
        raw_shots = [
            {"id": "shot-001", "eye": [0.0, -4.0, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 35, "seconds": 0.95, "movement": "aerial_dive", "transition": "cut"},
            {"id": "shot-002", "eye": [1.5, -3.5, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 50, "seconds": 0.45, "movement": "dutch_tilt", "transition": "whip_blur"},
            {"id": "shot-003", "eye": [-2.0, -3.5, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 35, "seconds": 1.35, "movement": "lateral_parallax_track", "transition": "cut"},
            {"id": "shot-004", "eye": [0.0, -3.8, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 50, "seconds": 0.50, "movement": "snap_orbit", "transition": "crimson_flash"},
        ]
        res = action_cinema.sequence_beat_cuts(raw_shots, bpm=128.0, min_sec=0.4, max_sec=1.5, fps=24, loop_match=True)
        self.assertEqual(len(res["shots"]), 4)
        for sh in res["shots"]:
            self.assertGreaterEqual(sh["seconds"], 0.4)
            self.assertLessEqual(sh["seconds"], 1.5)
        self.assertEqual(res["shots"][1]["visual_mode"], "cool_tactical_hud")
        self.assertEqual(res["shots"][2]["visual_mode"], "warm_lateral_track")
        self.assertEqual(res["shots"][1]["transition_descriptor"]["kind"], "whip_blur")
        self.assertIn(res["shots"][1]["transition_descriptor"]["duration_frames"], (1, 2))
        self.assertEqual(res["shots"][3]["transition_descriptor"]["kind"], "crimson_flash")
        self.assertIn(res["shots"][3]["transition_descriptor"]["duration_frames"], (1, 2))
        self.assertTrue(res["loop_seam"]["loop_aligned"])
        self.assertGreaterEqual(res["loop_seam"]["continuity_score"], 0.75)

    def test_edit_plan_beat_cuts_and_vse_timeline(self):
        plan = {
            "scene": "aot_formation",
            "location": "plains",
            "fps": 24,
            "audio": [],
            "shots": [
                {"id": "shot-001", "subject": None, "eye": [0.0, -4.0, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 35, "seconds": 0.94, "movement": "aerial_dive", "transition": "cut"},
                {"id": "shot-002", "subject": None, "eye": [1.0, -3.5, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 50, "seconds": 0.47, "movement": "dutch_tilt", "transition": "whip_blur"},
                {"id": "shot-003", "subject": None, "eye": [-1.5, -3.5, 1.5], "aim": [0.0, 0.0, 1.4], "lens": 35, "seconds": 0.94, "movement": "lateral_parallax_track", "transition": "crimson_flash"},
            ],
        }
        beat_plan = edit.plan_beat_cuts(plan, bpm=128.0)
        direction.validate(beat_plan)
        self.assertIn("beat_sync", beat_plan)

        active_scene = sys.modules["bpy"].context.scene
        active_scene._seq_strips._durations = {
            sh["id"]: round(sh["seconds"] * beat_plan["fps"])
            for sh in beat_plan["shots"]
        }
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            edit.timeline(out_dir, beat_plan, 1080, 1920)
        tx_log = json.loads(active_scene["wave3_transitions"])
        self.assertEqual(len(tx_log), 2)
        self.assertEqual(tx_log[0]["descriptor"]["kind"], "whip_blur")
        self.assertEqual(tx_log[1]["descriptor"]["kind"], "crimson_flash")
        effect_kinds = [s.kind for s in active_scene._seq_strips if s.kind in ("GAUSSIAN_BLUR", "COLOR")]
        self.assertEqual(effect_kinds, ["GAUSSIAN_BLUR", "COLOR"])

    def test_monochrome_hero_isolation_compositor(self):
        scene, _ = _install_mock_blender()
        meta_crypto = post_process.apply_hero_isolation_compositor(
            scene,
            hero_materials=["Hero_Scout_Cloak", "Hero_Horse"],
            env_mode="bw_high_contrast",
            use_cryptomatte=True,
        )
        self.assertEqual(meta_crypto["mask_mode"], "cryptomatte")
        self.assertTrue(scene.view_layers[0].use_pass_cryptomatte_material)
        node_names = [n.name for n in scene.node_tree.nodes]
        self.assertIn("CompositorNodeCryptomatteV2", node_names)
        self.assertIn("CompositorNodeBrightContrast", node_names)

        scene2, bpy2 = _install_mock_blender()
        hero_obj = bpy2.data.objects.new("Hero_Unit")
        scene2.objects.append(hero_obj)
        meta_idx = post_process.apply_hero_isolation_compositor(
            scene2,
            hero_objects=["Hero_Unit"],
            hero_pass_index=9,
            env_mode="cool_slate",
            use_cryptomatte=False,
        )
        self.assertEqual(meta_idx["mask_mode"], "pass_index")
        self.assertEqual(hero_obj.pass_index, 9)
        self.assertTrue(scene2.view_layers[0].use_pass_object_index)
        self.assertIn("CompositorNodeIDMask", [n.name for n in scene2.node_tree.nodes])

        scene3, _ = _install_mock_blender()
        applied = post_process.apply_post_processing(
            scene3,
            "cinematic_anime",
            overrides={"hero_isolation": {"hero_materials": ["Hero_Cloak"], "env_mode": "bw_high_contrast"}},
        )
        self.assertIsNotNone(applied["hero_isolation"])
        self.assertEqual(applied["hero_isolation"]["env_mode"], "bw_high_contrast")

    def test_aerial_dive_and_lateral_parallax_track_and_camera_for(self):
        self.assertIn("aerial_dive", action_cinema.ACTION_CAMERA_MOVES)
        self.assertIn("lateral_parallax_track", action_cinema.ACTION_CAMERA_MOVES)

        dive_start = action_cinema.evaluate_action_camera(
            {"eye": [0.0, -4.0, 1.8], "aim": [0.0, 0.0, 1.4], "lens": 28, "movement": "aerial_dive", "start_altitude_m": 30.0},
            0.0,
        )
        dive_end = action_cinema.evaluate_action_camera(
            {"eye": [0.0, -4.0, 1.8], "aim": [0.0, 0.0, 1.4], "lens": 28, "movement": "aerial_dive", "start_altitude_m": 30.0},
            1.0,
        )
        self.assertGreater(dive_start["eye"][2], dive_end["eye"][2] + 25.0)
        self.assertAlmostEqual(dive_end["eye"][2], 1.8, places=3)

        trk_0 = action_cinema.evaluate_action_camera(
            {"eye": [0.0, -4.0, 1.6], "aim": [0.0, 0.0, 1.4], "lens": 35, "movement": "lateral_parallax_track", "track_distance_m": 6.0, "direction": "right"},
            0.0,
        )
        trk_1 = action_cinema.evaluate_action_camera(
            {"eye": [0.0, -4.0, 1.6], "aim": [0.0, 0.0, 1.4], "lens": 35, "movement": "lateral_parallax_track", "track_distance_m": 6.0, "direction": "right"},
            1.0,
        )
        self.assertGreater(trk_1["eye"][0] - trk_0["eye"][0], 5.0)
        self.assertLess(trk_1["aim"][0] - trk_0["aim"][0], trk_1["eye"][0] - trk_0["eye"][0])

        scene, _ = _install_mock_blender()
        importlib.reload(cinema)
        f1 = cinema.camera_for(scene, {"id": "dive_cam", "eye": [0, -4, 1.8], "aim": [0, 0, 1.4], "lens": 28, "seconds": 0.75, "movement": "aerial_dive"}, 1, 24)
        f2 = cinema.camera_for(scene, {"id": "trk_cam", "eye": [0, -4, 1.6], "aim": [0, 0, 1.4], "lens": 35, "seconds": 0.75, "movement": "lateral_parallax_track"}, 20, 24)
        self.assertEqual(f1, 18)
        self.assertEqual(f2, 18)
        cam_names = [o.name for o in scene.collection._objs]
        self.assertIn("dive_cam", cam_names)
        self.assertIn("trk_cam", cam_names)

    def test_tactical_hud_off_face_9_16_and_16_9_and_compositor(self):
        hud_9_16 = tactical_hud.generate_tactical_hud_rgba(360, 640, face_uv=(0.35, 0.42), squad_count=12, hero_index=0)
        self.assertEqual(hud_9_16["rgba"].shape, (640, 360, 4))
        self.assertTrue(hud_9_16["anchor"]["face_clearance_ok"])
        self.assertEqual(hud_9_16["anchor"]["side"], "right")
        self.assertGreater(float(np.max(hud_9_16["rgba"][..., 3])), 0.5)
        red_dom = hud_9_16["rgba"][..., 0] - hud_9_16["rgba"][..., 2]
        self.assertGreater(float(np.max(red_dom)), 0.35)

        hud_16_9 = tactical_hud.generate_tactical_hud_rgba(640, 360, face_uv=(0.72, 0.40), squad_count=10, hero_index=2)
        self.assertEqual(hud_16_9["rgba"].shape, (360, 640, 4))
        self.assertTrue(hud_16_9["anchor"]["face_clearance_ok"])
        self.assertEqual(hud_16_9["anchor"]["side"], "left")

        scene, _ = _install_mock_blender()
        meta = tactical_hud.attach_tactical_hud_to_compositor(scene, hud_9_16["rgba"], blend_alpha=0.85)
        self.assertEqual(meta["width"], 360)
        self.assertEqual(meta["height"], 640)
        self.assertIn("CompositorNodeImage", [n.name for n in scene.node_tree.nodes])


if __name__ == "__main__":
    unittest.main()
