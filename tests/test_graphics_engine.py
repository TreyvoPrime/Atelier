"""Unit tests for the Universal Cinematic Lighting & Graphics Engine."""
import tempfile
import unittest
from pathlib import Path

import bpy
from PIL import Image

from studio.art_direction import (
    BUILTIN_PRESETS,
    list_profiles,
    profile_digest,
    resolve_profile,
    save_profile,
)
from studio.graphics_engine import (
    compute_render_cache_key,
    configure_render_engine,
    detect_graphics_capabilities,
    resolve_quality_settings,
)
from studio.inspector import inspect_stage
from studio.lighting_director import LIGHTING_MODES, LightingDirector, analyze_scene_subjects
from studio.material_studio import (
    MATERIAL_CLASSES,
    apply_material_profile,
    create_material,
)
from studio.post_process import apply_post_processing


class UniversalGraphicsEngineTests(unittest.TestCase):
    def test_art_direction_presets_and_isolation(self):
        names = list_profiles()
        for preset in BUILTIN_PRESETS:
            self.assertIn(preset, names)
        p1 = resolve_profile("cinematic_anime")
        p2 = resolve_profile("realistic_pbr")
        self.assertNotEqual(profile_digest(p1), profile_digest(p2))
        self.assertEqual(p1["environment_shading"]["model"], "cel")
        self.assertEqual(p2["environment_shading"]["model"], "pbr")

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "custom.json"
            custom = resolve_profile({"extends": "dramatic_noir", "id": "custom_test", "name": "Custom Test"})
            save_profile(custom, target)
            loaded = resolve_profile(target)
            self.assertEqual(loaded["id"], "custom_test")
            self.assertEqual(loaded["rendering_style"], "dramatic_noir")

        with self.assertRaises(ValueError):
            resolve_profile({"rendering_style": "invalid_style"})

    def test_hardware_capabilities_and_quality_tiers(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        caps = detect_graphics_capabilities(include_system_probe=False)
        self.assertIn("BLENDER_EEVEE_NEXT", caps["engines"])
        self.assertIn("CYCLES", caps["engines"])
        self.assertFalse(caps["features"]["light_linking_eevee"])
        self.assertTrue(caps["features"]["light_linking_cycles"])

        custom_q = resolve_quality_settings("custom", {"size": (800, 450), "eevee_samples": 16})
        self.assertEqual(custom_q["size"], (800, 450))
        self.assertEqual(custom_q["eevee_samples"], 16)

        scene = bpy.context.scene
        p = resolve_profile("cinematic_anime")
        cfg = configure_render_engine(scene, p, tier="preview", capabilities=caps)
        self.assertEqual(cfg["engine"], "BLENDER_EEVEE_NEXT")
        self.assertEqual(scene.render.resolution_x, 640)
        key1 = compute_render_cache_key(scene, p, "preview", None)
        key2 = compute_render_cache_key(scene, resolve_profile("dramatic_noir"), "preview", None)
        self.assertNotEqual(key1, key2)

    def test_all_12_material_classes_and_profile_switching(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        anime_p = resolve_profile("cinematic_anime")
        pbr_p = resolve_profile("realistic_pbr")
        toon_p = resolve_profile("illustrative_toon")

        mats = []
        for idx, mat_class in enumerate(MATERIAL_CLASSES):
            m = create_material(f"Test_{mat_class}", mat_class=mat_class, base_color=(0.4 + 0.03 * idx, 0.3, 0.25, 1.0), profile=anime_p)
            mats.append((mat_class, m))
            self.assertTrue(m.get("atelier_stylized"))
            self.assertEqual(m.get("atelier_material_class"), mat_class)

        # Switch all materials non-destructively to realistic_pbr and then toon_graphic
        for mat_class, m in mats:
            apply_material_profile(m, profile=pbr_p, mat_class=mat_class)
            if mat_class != "emissive":
                self.assertEqual(m.get("atelier_shading_model"), "pbr")
                self.assertTrue(any(n.type == "BSDF_PRINCIPLED" for n in m.node_tree.nodes))
            apply_material_profile(m, profile=toon_p, mat_class=mat_class)
            if mat_class != "emissive":
                self.assertEqual(m.get("atelier_shading_model"), "toon_graphic")
                self.assertTrue(any(n.type == "SHADERTORGB" for n in m.node_tree.nodes))

    def test_lighting_director_non_humanoid_and_light_linking(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        profile = resolve_profile("scifi_modern")
        configure_render_engine(scene, profile, tier="preview")

        mesh = bpy.data.meshes.new("VehicleBody")
        mesh.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        mat = create_material("AlloyMetal", "metal", (0.5, 0.55, 0.65, 1.0), profile)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new("HoverCraft", mesh)
        obj["atelier_subject"] = True
        obj["atelier_subject_kind"] = "non_humanoid_vehicle"
        scene.collection.objects.link(obj)

        p_mesh = bpy.data.meshes.new("ThrusterGlow")
        p_mesh.from_pydata([(0, 0, 0), (0.2, 0, 0), (0, 0.2, 0)], [], [(0, 1, 2)])
        p_mat = create_material("CoreGlow", "emissive", (0.2, 0.8, 1.0, 1.0), profile)
        p_mesh.materials.append(p_mat)
        p_obj = bpy.data.objects.new("ThrusterCore", p_mesh)
        p_obj["atelier_practical"] = True
        scene.collection.objects.link(p_obj)

        analysis = analyze_scene_subjects(scene)
        self.assertEqual(analysis["primary_subject"]["kind"], "non_humanoid_vehicle")
        self.assertFalse(analysis["recommendations"]["needs_face_catchlight"])
        self.assertTrue(analysis["recommendations"]["needs_specular_accent"])
        self.assertTrue(analysis["recommendations"]["has_practicals"])

        director = LightingDirector(scene)
        for mode in LIGHTING_MODES:
            rig = director.build_rig("TestRig", mode=mode, profile=profile)
            self.assertGreaterEqual(len(rig["lights"]), 4)

        col = bpy.data.collections.new("HeroOnly")
        scene.collection.children.link(col)
        key_obj = next(o for o in scene.objects if o.type == "LIGHT" and o.name.endswith("_Key"))
        link_status = director.set_light_linking(key_obj, receiver_collection=col)
        self.assertTrue(link_status["applied"])
        self.assertFalse(link_status["engine_evaluates"])

        # Inspector should report the EEVEE light-linking compatibility warning honestly
        report = inspect_stage(scene, quality="preview", profile=profile)
        warn_checks = {w["check"] for w in report["warnings"]}
        self.assertIn("light_linking_engine_mismatch", warn_checks)

    def test_post_process_and_inspector_checks(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        profile = resolve_profile("dramatic_noir")
        configure_render_engine(scene, profile, tier="preview")
        apply_post_processing(scene, profile)
        self.assertTrue(scene.use_nodes)
        node_types = {n.type for n in scene.node_tree.nodes}
        self.assertIn("COLORBALANCE", node_types)
        self.assertIn("GLARE", node_types)

        # Broken shader detection
        broken = bpy.data.materials.new("BrokenMat")
        broken.use_nodes = True
        broken.node_tree.nodes.clear()
        mesh = bpy.data.meshes.new("BrokenMesh")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        mesh.materials.append(broken)
        obj = bpy.data.objects.new("BrokenObj", mesh)
        scene.collection.objects.link(obj)

        with tempfile.TemporaryDirectory() as tmp:
            dark_png = Path(tmp) / "dark.png"
            Image.new("RGB", (32, 32), (3, 3, 3)).save(dark_png)
            rep = inspect_stage(scene, [dark_png], quality="cinematic", profile=profile)
            checks = {d["check"] for d in rep["blocking_defects"]}
            warn_checks = {w["check"] for w in rep["warnings"]}
            self.assertIn("broken_shaders", checks)
            self.assertIn("underexposure", warn_checks)


if __name__ == "__main__":
    unittest.main()
