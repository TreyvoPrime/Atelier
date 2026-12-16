"""Mock-bpy verification tests for Wave 2 Render Bridge V5 integration."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

from tests.test_wave2_bpy_adapters import _install_mock_blender


class Wave2RenderBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bpy, cls.MockObject, cls.MockBone, cls.MockQuaternion = _install_mock_blender()
        scene = cls.bpy.context.scene

        # Extend mock bpy for Render Bridge V5 (build_scene.py + wave2_render_bridge.py)
        scene.render = types.SimpleNamespace(
            engine="BLENDER_EEVEE_NEXT",
            resolution_x=1920,
            resolution_y=1080,
            resolution_percentage=100,
            fps=24,
            fps_base=1.0,
            use_compositing=True,
        )
        scene.frame_start = 1
        scene.frame_end = 72
        scene.camera = None

        # Expose scene.objects as a list-like view over collection._objs
        class _SceneObjectsProxy:
            def __iter__(self):
                return iter(scene.collection._objs)

            def __len__(self):
                return len(scene.collection._objs)

            def __getitem__(self, key):
                for o in scene.collection._objs:
                    if o.name == key:
                        return o
                raise KeyError(key)

        scene.objects = _SceneObjectsProxy()

        def _save_as_mainfile(filepath="", compress=True):
            p = Path(filepath)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"BLENDER-v405-MOCK" + b"\x00" * 128)

        cls.bpy.ops = types.SimpleNamespace(
            wm=types.SimpleNamespace(
                read_factory_settings=lambda use_empty=True: None,
                save_as_mainfile=_save_as_mainfile,
            )
        )
        cls.bpy.data.armatures = types.SimpleNamespace(
            new=lambda name: types.SimpleNamespace(name=name, edit_bones=types.SimpleNamespace(new=lambda b: types.SimpleNamespace(head=(0, 0, 0), tail=(0, 1, 0))))
        )
        cls.bpy.data.lights = types.SimpleNamespace(
            new=lambda name, type="SUN": types.SimpleNamespace(name=name, type=type, energy=1.0)
        )
        cls.bpy.data.libraries = []
        cls.bpy.data.images = []
        class ReadOnlyTypeMockObject(cls.MockObject):
            def __init__(self, name, data=None):
                object.__setattr__(self, "_initializing_ro", True)
                super().__init__(name, data)
                object.__setattr__(self, "_initializing_ro", False)
                if data is not None and hasattr(data, "edit_bones"):
                    object.__setattr__(self, "_ro_type", "ARMATURE")
                elif data is not None and hasattr(data, "lens"):
                    object.__setattr__(self, "_ro_type", "CAMERA")
                elif data is not None and hasattr(data, "energy"):
                    object.__setattr__(self, "_ro_type", "LIGHT")
                else:
                    object.__setattr__(self, "_ro_type", "MESH")

            @property
            def type(self):
                return self._ro_type

            @type.setter
            def type(self, _value):
                if getattr(self, "_initializing_ro", False):
                    return
                raise AttributeError('bpy_struct: attribute "type" from "Object" is read-only')

        cls.MockObject = ReadOnlyTypeMockObject
        cls.bpy.data.objects.new = lambda name, data=None: ReadOnlyTypeMockObject(name, data)
        cls.bpy.data.objects.get = lambda name: next((o for o in scene.collection._objs if o.name == name), None)

        # Stub minimal dependencies if not unpacked in minimal test env
        for mod_name, attrs in [
            ("studio.art_direction", {"resolve_profile": lambda p: {}}),
            ("terrain.materials", {"load_image_cached": lambda p: None}),
            ("PIL.Image", {"fromarray": lambda *a, **k: types.SimpleNamespace(save=lambda *x, **y: None)}),
            ("PIL.ImageDraw", {"Draw": lambda *a, **k: types.SimpleNamespace()}),
            ("PIL", {}),
            ("engine", {}),
            ("engine.spec", {"ROOT": ".", "read": lambda p: {}, "asset_record": lambda n: {}}),
            ("studio.architecture", {"Kit": object, "linear": lambda c: (1.0, 1.0, 1.0)}),
            ("studio.direction", {"propose": lambda *a, **k: None, "validate": lambda *a, **k: None, "shot_camera": lambda *a, **k: {}, "shot_ranges": lambda *a, **k: []}),
            ("studio.world", {"fingerprint": lambda *a, **k: "", "layout": lambda *a, **k: None, "check_locks": lambda *a, **k: None, "sample_references": lambda *a, **k: []}),
        ]:
            if mod_name not in sys.modules:
                m = types.ModuleType(mod_name)
                for k, v in attrs.items():
                    setattr(m, k, v)
                sys.modules[mod_name] = m

        if "PIL" in sys.modules:
            sys.modules["PIL"].Image = sys.modules.get("PIL.Image")
            sys.modules["PIL"].ImageDraw = sys.modules.get("PIL.ImageDraw")

        import terrain.decals as decals_mod
        decals_mod.build_decal_material = lambda dtype, profile="cinematic_anime": types.SimpleNamespace(name=f"Mat_{dtype}")

        # Stub Wave 1 EffectsForge & MultiLayer EXR configurator to verify wiring
        cls.vfx_calls = []
        cls.exr_calls = []

        class MockEffectsForge:
            def __init__(self, scene=None, visual_dna=None, vault=None):
                self.scene = scene

            def build_non_ribbon_sakuga_clash(self, center=(0, 0, 1.15), **kwargs):
                cls.vfx_calls.append({"fn": "clash", "center": center, **kwargs})
                return {"objects": [cls.MockObject("SakugaClashFX")]}

            def build_ground_pound_sakuga_vfx(self, center=(0, 0, 0.0), **kwargs):
                cls.vfx_calls.append({"fn": "ground_pound", "center": center, **kwargs})
                return {"objects": [cls.MockObject("SakugaShockwaveRing"), cls.MockObject("SakugaEnergyBurst_0"), cls.MockObject("SakugaDebrisShard_0")]}

        def mock_configure_exr_passes(scn, exr_dir):
            cls.exr_calls.append(str(exr_dir))
            return types.SimpleNamespace(name="AtelierEXROutput")

        fx_mod = types.ModuleType("studio.effects_forge")
        fx_mod.EffectsForge = MockEffectsForge
        sys.modules["studio.effects_forge"] = fx_mod

        er_mod = types.ModuleType("engine.render")
        er_mod.configure_exr_passes = mock_configure_exr_passes
        sys.modules["engine.render"] = er_mod

    def setUp(self):
        scene = self.bpy.context.scene
        scene.collection._objs.clear()
        scene.timeline_markers.clear()
        scene.camera = None
        self.vfx_calls.clear()
        self.exr_calls.clear()

    def test_build_scene_entry_point_contract(self):
        import build_scene

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "rb_out"
            qual = build_scene.main(["--", "--out", str(out_dir)])

            blend_path = out_dir / "scene.blend"
            qual_path = out_dir / "qualification.json"
            self.assertTrue(blend_path.is_file())
            self.assertGreaterEqual(blend_path.stat().st_size, 100)
            self.assertTrue(qual_path.is_file())

            loaded = json.loads(qual_path.read_text(encoding="utf-8"))
            self.assertEqual(loaded["preset"], "wave2_action_showcase")
            self.assertEqual(qual["shot_count"], 3)
            self.assertTrue(loaded["exr_configured"])
            self.assertGreater(loaded["sakuga_vfx_count"], 0)
            self.assertEqual(loaded["sakuga_vfx_count"], 4)

            # Mirror Render Bridge V5 SceneSync.ps1 reopen validation check
            s = self.bpy.context.scene
            self.assertIsNotNone(s.camera)
            self.assertGreater(len(s.objects), 0)
            self.assertGreaterEqual(s.frame_end, s.frame_start)
            self.assertFalse(self.bpy.data.libraries)
            self.assertEqual(len(s.timeline_markers), 3)
            self.assertTrue(all(m.camera is not None for m in s.timeline_markers))

    def test_vertical_reel_preset_and_vfx_exr_hooks(self):
        from studio.wave2_render_bridge import build_wave2_showcase_scene

        with tempfile.TemporaryDirectory() as tmp:
            qual = build_wave2_showcase_scene(tmp, preset="wave2_vertical_reel", enable_exr=True)
            self.assertEqual(qual["resolution"], [1080, 1920])
            self.assertTrue(qual["depth_fog_enabled"])
            self.assertEqual(qual["crater_decal_count"], 3)
            self.assertGreater(qual["smear_frames"], 0)
            self.assertGreater(qual["sakuga_vfx_count"], 0)
            self.assertEqual(len(self.vfx_calls), 2)
            self.assertEqual(len(self.exr_calls), 1)
            self.assertTrue(self.exr_calls[0].endswith("exr"))

    def test_invalid_preset_raises_value_error(self):
        from studio.wave2_render_bridge import build_wave2_showcase_scene

        with self.assertRaises(ValueError):
            build_wave2_showcase_scene(None, preset="nonexistent_preset")


    def test_no_pil_in_blender_runtime(self):
        """Verify Render Bridge build & decal PNG generation work with PIL completely absent (Blender 4.5.17)."""
        saved_mods = {k: v for k, v in sys.modules.items() if k == "PIL" or k.startswith("PIL.")}
        for k in list(saved_mods):
            del sys.modules[k]
        sys.modules["PIL"] = None

        # Force fresh re-import of modules that previously had top-level PIL imports
        reload_targets = [
            k for k in list(sys.modules)
            if k in ("terrain.decals", "terrain.assets", "terrain.anime_battle_bpy", "studio.cinema", "studio.wave2_render_bridge")
        ]
        saved_reloads = {k: sys.modules.pop(k) for k in reload_targets}

        try:
            import terrain.decals as decals_mod
            decals_mod.build_decal_material = lambda dtype, profile="cinematic_anime": types.SimpleNamespace(name=f"Mat_{dtype}")

            with tempfile.TemporaryDirectory() as tmp:
                tex = decals_mod.generate_decal_textures("cracks", out_dir=tmp)
                col_bytes = Path(tex["BaseColor"]).read_bytes()
                rgh_bytes = Path(tex["Roughness"]).read_bytes()
                self.assertTrue(col_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertTrue(rgh_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

                from studio.wave2_render_bridge import build_wave2_showcase_scene
                qual = build_wave2_showcase_scene(tmp, preset="wave2_action_showcase", enable_exr=True)
                self.assertEqual(qual["crater_decal_count"], 3)
                self.assertTrue(qual["depth_fog_enabled"])
                self.assertTrue((Path(tmp) / "scene.blend").is_file())
        finally:
            sys.modules.pop("PIL", None)
            sys.modules.update(saved_mods)
            sys.modules.update(saved_reloads)

    def test_object_type_is_readonly_like_blender(self):
        """Regression test: _ensure_proxy_rig_and_sword must not assign read-only Object.type."""
        from studio.wave2_render_bridge import _ensure_proxy_rig_and_sword

        rig, sword = _ensure_proxy_rig_and_sword(self.bpy, self.bpy.context.scene)
        self.assertEqual(rig.type, "ARMATURE")
        self.assertEqual(sword.type, "MESH")
        with self.assertRaises(AttributeError):
            rig.type = "ARMATURE"

    def test_empty_armature_pose_none_handled_safely(self):
        """Regression test: Blender 4.5.17 armatures with rig.pose = None must not raise AttributeError."""
        from studio.wave2_render_bridge import build_wave2_showcase_scene
        from animation.combat_motion_bpy import apply_stepped_combat_curve_bpy

        orig_new = self.bpy.data.objects.new

        def new_with_none_pose(name, data=None):
            obj = orig_new(name, data)
            if obj.type == "ARMATURE":
                obj.pose = None
            return obj

        self.bpy.data.objects.new = new_with_none_pose
        try:
            with tempfile.TemporaryDirectory() as tmp:
                qual = build_wave2_showcase_scene(tmp, preset="wave2_action_showcase", enable_exr=True)
                self.assertEqual(qual["stepped_keyframes"], 0)
                self.assertEqual(qual["hitstop_hold_frames"], 0)
                self.assertTrue((Path(tmp) / "scene.blend").is_file())

            dummy_rig = types.SimpleNamespace(name="EmptyRig", pose=None)
            with self.assertRaises(ValueError):
                apply_stepped_combat_curve_bpy(
                    self.bpy.context.scene, dummy_rig, "upper_arm.R", (1, 0, 0), 45.0, 1, 6
                )
        finally:
            self.bpy.data.objects.new = orig_new

    def test_real_effects_forge_ground_pound_sakuga_vfx(self):
        """Verify real EffectsForge.build_ground_pound_sakuga_vfx builds shockwave, bursts & stepped debris."""
        saved_fx = sys.modules.pop("studio.effects_forge", None)
        saved_vdna = sys.modules.pop("studio.visual_dna", None)
        # Ensure mock bpy.data.materials.get and node_tree sockets support EffectsForge
        mats = {}
        orig_new_mat = self.bpy.data.materials.new

        class _MockMat:
            def __init__(self, name):
                self.name = name
                self.use_nodes = True
                self._props = {}
                self.node_tree = types.SimpleNamespace(
                    nodes=self._NodeList(),
                    links=types.SimpleNamespace(new=lambda a, b: None),
                )

            class _NodeList(list):
                def clear(self):
                    super().clear()

                def new(self, t):
                    nd = types.SimpleNamespace(
                        type="EMISSION" if "Emission" in t else ("BSDF_PRINCIPLED" if "Principled" in t else t),
                        location=(0, 0),
                        feature="",
                        color_ramp=types.SimpleNamespace(
                            interpolation="LINEAR",
                            elements=[types.SimpleNamespace(position=0.0, color=(0, 0, 0, 1)), types.SimpleNamespace(position=1.0, color=(1, 1, 1, 1))],
                        ),
                        inputs={"Color": types.SimpleNamespace(default_value=(1, 1, 1, 1), is_linked=False),
                                "Strength": types.SimpleNamespace(default_value=2.0, is_linked=False),
                                "Scale": types.SimpleNamespace(default_value=5.0, is_linked=False),
                                "Vector": types.SimpleNamespace(is_linked=False),
                                "Fac": types.SimpleNamespace(is_linked=False),
                                "Surface": types.SimpleNamespace(is_linked=False),
                                1: types.SimpleNamespace(is_linked=False),
                                2: types.SimpleNamespace(is_linked=False)},
                        outputs={"Color": object(), "Distance": object(), "Object": object(), 0: object()},
                    )
                    self.append(nd)
                    return nd

            def __setitem__(self, k, v):
                self._props[k] = v

            def __getitem__(self, k):
                return self._props[k]

        def _mat_new(name):
            m = _MockMat(name)
            mats[name] = m
            return m

        self.bpy.data.materials.new = _mat_new
        self.bpy.data.materials.get = lambda name: mats.get(name)
        self.bpy.data.collections.get = lambda name: None

        # Stub studio.visual_dna cleanly
        vdna_mod = types.ModuleType("studio.visual_dna")
        vdna_mod.resolve_visual_dna = lambda v: types.SimpleNamespace(style="cinematic_anime")
        sys.modules["studio.visual_dna"] = vdna_mod

        sys.modules["mathutils"].Matrix = object
        try:
            from studio.effects_forge import EffectsForge
            fx = EffectsForge(scene=self.bpy.context.scene)
            res = fx.build_ground_pound_sakuga_vfx(center=(0.0, 0.0, -1.1), crater_radius=4.0, peak_frame=36, step_frames=2, duration_frames=14)
            objs = res["objects"]
            self.assertEqual(len(objs), 11)  # 1 ring + 2 bursts + 8 debris shards
            self.assertTrue(all(o.pass_index == 4 for o in objs))
            for o in objs:
                for fc in o.animation_data.action.fcurves:
                    self.assertTrue(all(kp.interpolation == "CONSTANT" for kp in fc.keyframe_points))
        finally:
            self.bpy.data.materials.new = orig_new_mat
            if saved_fx is not None:
                sys.modules["studio.effects_forge"] = saved_fx
            if saved_vdna is not None:
                sys.modules["studio.visual_dna"] = saved_vdna
            else:
                sys.modules.pop("studio.visual_dna", None)

if __name__ == "__main__":
    unittest.main()
