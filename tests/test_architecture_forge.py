"""Comprehensive unit and integration tests for Architecture Forge."""
import tempfile
import unittest
from pathlib import Path

import bpy
from PIL import Image, ImageDraw

from forge import ArchitectureForge, BuildingSpec, DependencyGraph, ForgeHistory
from forge.components import build_roof
from forge.footprints import FOOTPRINT_TYPES, check_footprint_plausibility, generate_footprint
from forge.inputs import (
    analyze_architectural_reference,
    create_from_floor_plan,
    create_from_template,
    propose_nl_edit,
    spec_from_reference,
)
from forge.interfaces import (
    TerrainFixture,
    diff_interior_impact,
    evaluate_terrain_contract,
)
from forge.library import ArchitectureLibrary, export_building, reuse_building_in_scene
from forge.modular import inspect_modular_asset
from forge.styles import (
    ARCH_STYLE_PROFILES,
    apply_style_to_spec,
    generate_family_variants,
    validate_grammar,
)
from forge.ui_panel import register as register_ui, unregister as unregister_ui
from forge.validator import auto_repair, validate_building
from studio.rose_assets import resolve_asset_root


class ArchitectureForgeTests(unittest.TestCase):
    def test_spec_locks_dependency_graph_and_rollback(self):
        s1 = create_from_template("rural_timber", name="TestHouse", building_id="house-1")
        s1.lock("footprint", "walls")
        s_mat = s1.clone({"visual": {"materials": {"roof": {"color": [0.2, 0.3, 0.4, 1.0]}}}})
        self.assertEqual(DependencyGraph.affected_components(s1, s_mat), ["materials"])
        s1.check_locks_against(s_mat)

        s_bad = s1.clone({"dimensions": {"floor_count": 3}})
        with self.assertRaises(ValueError):
            s1.check_locks_against(s_bad)

        with tempfile.TemporaryDirectory() as tmp:
            hist = ForgeHistory(Path(tmp) / "history.sqlite")
            r1 = hist.commit(s1, "initial")
            s2 = s1.clone({"architecture": {"roof_type": "hip"}})
            r2 = hist.commit(s2, "hip_roof")
            self.assertEqual(len(hist.list_revisions("house-1")), 2)
            rolled = hist.rollback("house-1", r1)
            self.assertEqual(rolled.data["architecture"]["roof_type"], s1.data["architecture"]["roof_type"])
            self.assertEqual(r2, 2)

    def test_all_10_footprints_and_plausibility_check(self):
        for fp_type in FOOTPRINT_TYPES:
            overrides = {"architecture": {"footprint": fp_type}}
            if fp_type == "custom_polygon":
                overrides["architecture"]["custom_polygon"] = [[-4, -3], [4, -3], [4, 2], [0, 4], [-4, 2]]
            spec = create_from_template("rural_timber", overrides=overrides)
            fp = generate_footprint(spec)
            self.assertTrue(fp["plausibility"]["plausible"], f"Footprint {fp_type} failed plausibility")

        bowtie = [(0, 0), (4, 4), (4, 0), (0, 4)]
        bad = check_footprint_plausibility(bowtie)
        self.assertFalse(bad["plausible"])
        self.assertTrue(any("Self-intersecting" in msg for msg in bad["issues"]))

    def test_styles_mixing_grammar_and_families(self):
        for style_id in ARCH_STYLE_PROFILES:
            spec = apply_style_to_spec({}, style_id)
            gram = validate_grammar(spec)
            self.assertTrue(gram["valid"], f"Style {style_id} grammar failed: {gram}")

        mixed = apply_style_to_spec({}, "rural_timber", mix_materials_from="scifi_structural")
        self.assertEqual(mixed.data["identity"]["style_profile"], "rural_timber+scifi_structural")
        self.assertEqual(mixed.data["visual"]["materials"]["wall"]["class"], "metal")

        family = generate_family_variants(create_from_template("urban_commercial"), count=3, seed=77)
        self.assertEqual(len(family), 3)
        self.assertEqual(len({v.digest() for v in family}), 3)

    def test_all_10_roof_types_generate_clean_geometry(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        spec = create_from_template("rural_timber")
        fp = generate_footprint(spec)
        mat = bpy.data.materials.new("TestMat")
        mats = {"roof": mat, "trim": mat, "wall": mat, "foundation": mat, "accent": mat}
        roof_types = ("gable", "hip", "gambrel", "mansard", "flat", "shed", "curved", "dome", "tower", "multi_section")
        for rtype in roof_types:
            col = bpy.data.collections.new(f"Roof_{rtype}")
            scene.collection.children.link(col)
            r_spec = spec.clone({"architecture": {"roof_type": rtype, "footprint": "l_shaped" if rtype == "multi_section" else "rectangular"}})
            r_fp = generate_footprint(r_spec)
            objs, _ = build_roof(r_spec, r_fp, mats, col, top_z=5.0, quality="production")
            self.assertTrue(objs and len(objs[0].data.polygons) >= 4, f"Roof {rtype} produced no faces")

    def test_forge_selective_regeneration_protection_and_repair(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        spec = create_from_template("rural_timber", name="SelectiveTest", building_id="sel-01")
        forge = ArchitectureForge(scene)
        res = forge.generate(spec, quality="production")
        self.assertTrue(res["validation"]["passed"])

        # Protect a wall manually and update roof -> wall object must survive untouched
        wall = next(o for o in scene.objects if o.get("atelier_forge_role") == "wall")
        wall["atelier_protected"] = True
        wall_ptr_name = wall.name
        roof_update = forge.update(spec.clone({"architecture": {"roof_type": "mansard"}}))
        self.assertIn("Walls", roof_update["preserved_collections"])
        self.assertIsNotNone(bpy.data.objects.get(wall_ptr_name))

        # Test auto_repair on inverted scale
        wall.scale.x = -1.0
        rep_res = auto_repair(forge.root_collection, terrain_contract=forge.terrain_contract)
        self.assertGreater(rep_res["repaired_count"], 0)
        self.assertGreater(wall.scale.x, 0.0)

    def test_terrain_interior_contracts_and_nl_edits(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        terrain = TerrainFixture("slope_test", base_z=0.0, slope_x=0.18, slope_y=0.06)
        spec = create_from_floor_plan([[-4, -3], [4, -3], [4, 3], [-4, 3]], floor_heights=(3.0, 2.8))
        tc = evaluate_terrain_contract(terrain, generate_footprint(spec))
        self.assertEqual(tc["recommended_foundation"], "pillar_supported")

        forge = ArchitectureForge(scene)
        gen = forge.generate(spec, terrain=terrain)
        self.assertTrue(gen["validation"]["passed"])
        old_int = gen["interior_contract"]

        for cmd in (
            "Make the roof steeper",
            "Replace the wooden walls with stone",
            "Make the windows taller",
            "Add decorative support beams",
            "Increase the building width without changing the main entrance",
            "Add another floor",
        ):
            res = forge.edit_nl(cmd)
            self.assertTrue(res["nl_proposal"]["understood"])
        impact = diff_interior_impact(old_int, forge.interior_contract)
        self.assertTrue(impact["has_conflicts"])

    def test_reference_analysis_library_export_and_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref_img = tmp_path / "ref_cottage.png"
            im = Image.new("RGB", (240, 300), (240, 240, 240))
            draw = ImageDraw.Draw(im)
            draw.polygon([(120, 40), (40, 120), (40, 270), (200, 270), (200, 120)], fill=(175, 145, 110))
            draw.polygon([(120, 40), (35, 120), (205, 120)], fill=(125, 58, 42))
            im.save(ref_img)

            analysis = analyze_architectural_reference(ref_img)
            self.assertIn("observed", analysis)
            self.assertIn("limitations", analysis)
            spec, _ = spec_from_reference(ref_img)
            self.assertGreaterEqual(spec.data["dimensions"]["floor_count"], 1)

            bpy.ops.wm.read_factory_settings(use_empty=True)
            forge = ArchitectureForge(bpy.context.scene)
            forge.generate(spec, quality="preview")
            blend_path = tmp_path / "master.blend"
            exp_blend = export_building(forge.root_collection, blend_path, fmt="blend", spec=spec)
            exp_glb = export_building(forge.root_collection, tmp_path / "out.glb", fmt="glb", spec=spec)
            self.assertGreater(exp_blend["bytes"], 1000)
            self.assertTrue(exp_glb["warnings"])

            lib = ArchitectureLibrary(tmp_path / "lib")
            rec = lib.register(spec, blend_path, approval_status="approved", tags=("cottage",))
            self.assertEqual(len(lib.search(category="residential")), 1)
            fork = lib.fork_variant(f"{rec['id']}@v1", "fork-01", "other_production")
            self.assertEqual(fork.data["identity"]["production"], "other_production")

            bpy.ops.wm.read_factory_settings(use_empty=True)
            reused = reuse_building_in_scene(blend_path, location=(5.0, 0.0, 0.0))
            self.assertTrue(reused["collections"])

        # UI panel registration smoke test
        register_ui()
        self.assertTrue(hasattr(bpy.types.Scene, "atelier_forge"))
        unregister_ui()

    def test_modular_asset_inspection_if_present(self):
        try:
            root = resolve_asset_root()
        except ValueError:
            self.skipTest("EVEN_ROSES_ASSETS directory not present")
        sample = root / "Medieval Village MegaKit[Standard]/Medieval Village MegaKit[Standard]/FBX/Wall_Plaster_Window_Wide_Round.fbx"
        if not sample.is_file():
            self.skipTest("Sample Quaternius FBX not present")
        meta = inspect_modular_asset(sample)
        self.assertEqual(meta["role"], "window")
        self.assertGreater(meta["dimensions"][0], 0.5)
        self.assertIn("base_center", meta["snap_points"])


if __name__ == "__main__":
    unittest.main()
