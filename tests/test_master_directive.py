"""Unit tests covering Milestones 1-7 of the Studio Master Development Directive."""
import tempfile
from pathlib import Path
import unittest

import bpy

from forge.modular import connect_modular_components, extract_architectural_components, validate_modular_assembly
from forge.settlement import build_settlement_on_terrain, plan_organic_settlement
from forge.styles import build_archetype_spec, list_archetypes, validate_grammar
from studio.acquisition import (
    AcquisitionEngine,
    CommunityManualQueueProvider,
    GenerationBudgetManager,
    calibrate_scorer_against_references,
    inspect_meshy_capabilities,
    score_asset_candidate,
)
from studio.harmonizer import harmonize_imported_asset, standardize_asset_geometry
from studio.inspection_chamber import AssetInspectionChamber, validate_and_repair_environment
from studio.material_studio import classify_material_region
from studio.pbr_library import get_permanent_pbr_material
from studio.pipeline_integration import (
    apply_director_visibility_priorities,
    apply_intensity_state,
    configure_post_passes,
    integrate_characters_environment,
    sync_environmental_effects,
)
from studio.vault import ProductionReferenceLibrary, StudioAssetVault, request_asset
from studio.visual_dna import build_visual_dna, resolve_visual_dna
from terrain.vegetation import build_procedural_groundcover, build_procedural_shrub, build_procedural_tree, extract_vegetation_parts


class MasterDirectiveTests(unittest.TestCase):
    def test_visual_dna_reference_library_and_vault_hierarchy(self):
        dna = build_visual_dna("prod_alpha", base_style="cinematic_anime")
        self.assertEqual(resolve_visual_dna(dna).digest, dna.digest)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            refs = ProductionReferenceLibrary(td_p / "refs.db")
            refs.add_reference("prod_alpha", "hero_01", "character", asset_path=td_p / "c.blend", approved=True, metadata={"saturation": 0.58})
            refs.add_reference("prod_alpha", "prop_02", "character", asset_path=td_p / "unapproved.blend", approved=False, metadata={"saturation": 0.95})
            self.assertEqual(len(refs.list_references("prod_alpha", approved_only=True)), 1)
            self.assertEqual(len(refs.list_references("prod_alpha", approved_only=False)), 2)

            vault = StudioAssetVault(td_p / "vault.db")
            req_proc = request_asset({"category": "modular_component", "query": "wall"}, vault=vault, visual_dna=dna)
            self.assertEqual(req_proc["resolution"], "procedural")
            req_paid = request_asset({"category": "hero_creature", "disable_procedural": True}, vault=vault, visual_dna=dna)
            self.assertEqual(req_paid["resolution"], "paid_generation_pending_auth")

    def test_permanent_pbr_materials_classification_and_harmonizer(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for fam in ("wood", "stone", "brick", "plaster", "soil", "mud", "sand", "gravel", "grass", "foliage", "bark", "metal", "fabric", "glass", "ceramic", "water", "snow_ice"):
            m = get_permanent_pbr_material(fam, variant="painterly_anime")
            self.assertEqual(m.get("atelier_material_family"), fam)

        uncertain_mat = bpy.data.materials.new("MiscShader_001")
        cls = classify_material_region(uncertain_mat)
        self.assertTrue(cls["uncertain"])

        dna = build_visual_dna("harm_unit", base_style="cinematic_anime")
        with tempfile.TemporaryDirectory() as td:
            obj_p = Path(td) / "crate.obj"
            bpy.ops.mesh.primitive_cube_add(size=100.0, location=(0, 0, 50.0))
            bpy.ops.wm.obj_export(filepath=str(obj_p))
            res = harmonize_imported_asset(obj_p, dna, expected_height_m=1.5, role="prop", quality="production")
            self.assertTrue(res["geometry"]["valid"])
            self.assertAlmostEqual(res["geometry"]["dimensions"][2], 1.5, delta=0.1)

    def test_acquisition_scoring_queue_and_credit_protection(self):
        dna = build_visual_dna("acq_unit", base_style="stylized_fantasy")
        caps = inspect_meshy_capabilities()
        self.assertFalse(caps["community_public_search_api_available"])

        good = score_asset_candidate(
            {"title": "Modular Timber Wall", "tags": ["medieval", "stylized", "modular", "wall"], "style": "stylized_fantasy", "license": {"spdx": "cc0", "authorized": True, "commercial_ok": True}, "is_modular": True, "poly_count": 3200},
            dna,
        )
        self.assertIn(good["classification"], ("Approved", "Minor harmonization required"))

        bad_lic = score_asset_candidate({"title": "Palace Gate", "license": {"spdx": "proprietary", "authorized": False, "commercial_ok": False}}, dna)
        self.assertEqual(bad_lic["classification"], "Rejected")
        bad_era = score_asset_candidate({"title": "Neon SciFi Laser Pistol", "tags": ["sci-fi", "laser"], "license": {"spdx": "cc0", "authorized": True, "commercial_ok": True}}, dna)
        self.assertEqual(bad_era["classification"], "Rejected")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            budget = GenerationBudgetManager(td_p / "budget.db")
            self.assertFalse(budget.authorize_paid_generation("b1", asset_category="wall", estimated_credits=20.0, approved_by_user=True)["allowed"])
            self.assertFalse(budget.authorize_paid_generation("b2", asset_category="hero_character", estimated_credits=20.0, approved_by_user=False)["allowed"])
            auth = budget.authorize_paid_generation("b3", asset_category="hero_character", estimated_credits=20.0, approved_by_user=True)
            self.assertTrue(auth["allowed"])
            # Duplicate request_id must fail idempotently without double charging
            dup = budget.authorize_paid_generation("b3", asset_category="hero_character", estimated_credits=20.0, approved_by_user=True)
            self.assertFalse(dup["allowed"])
            self.assertEqual(budget.summary()["actual_credits_spent"], 20.0)

            queue = CommunityManualQueueProvider(td_p / "queue.db")
            q_res = queue.enqueue_candidate(
                {"title": "Medieval Modular Gate", "tags": ["medieval", "modular"], "source_url": "https://www.meshy.ai/search/medieval%20assets?kind=model", "license": {"spdx": "cc0", "authorized": True, "commercial_ok": True}},
                visual_dna=dna,
            )
            self.assertEqual(q_res["status"], "queued_for_manual_download")

    def test_16_archetypes_modular_sockets_extraction_and_settlement(self):
        dna = build_visual_dna("arch_unit", base_style="cinematic_anime")
        archetypes = list_archetypes()
        self.assertGreaterEqual(len(archetypes), 16)
        for a in archetypes:
            spec = build_archetype_spec(a, visual_dna=dna, seed=5)
            self.assertTrue(validate_grammar(spec)["valid"], msg=f"Failed grammar for {a}")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.25))
            bpy.context.active_object.scale = (3.5, 3.5, 0.5)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 2.8))
            bpy.context.active_object.scale = (3.8, 3.8, 1.0)
            m_path = td_p / "split_building.obj"
            bpy.ops.wm.obj_export(filepath=str(m_path))
            ext = extract_architectural_components(m_path, output_dir=td_p / "ext")
            self.assertTrue(ext["extractable"])

            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.mesh.primitive_cube_add(size=4.0, location=(0, 0, 2.0))
            f_path = td_p / "fused_building.obj"
            bpy.ops.wm.obj_export(filepath=str(f_path))
            fused = extract_architectural_components(f_path, output_dir=td_p / "fused_ext")
            self.assertFalse(fused["extractable"])
            self.assertEqual(fused["status"], "fused_single_shell_retain_as_complete_asset")

    def test_vegetation_forge_inspection_chamber_and_integrations(self):
        dna = build_visual_dna("final_unit", base_style="cinematic_anime")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        t_sum = build_procedural_tree("deciduous", season="summer", visual_dna=dna)
        t_aut = build_procedural_tree("deciduous", season="autumn", visual_dna=dna)
        fern = build_procedural_shrub("fern", visual_dna=dna)
        grass = build_procedural_groundcover("grass", visual_dna=dna)
        self.assertTrue(t_sum["atelier_veg_harmonized"])
        self.assertGreater(len(t_sum.data.polygons), 100)
        self.assertGreater(len(fern.data.polygons), 3)
        self.assertGreater(len(grass.data.polygons), 3)
        self.assertNotEqual(tuple(t_sum.data.materials[1].diffuse_color[:3]), tuple(t_aut.data.materials[1].diffuse_color[:3]))

        scene = bpy.context.scene
        cam_data = bpy.data.cameras.new("C")
        cam = bpy.data.objects.new("C", cam_data)
        scene.collection.objects.link(cam)
        cam.location = (0, -8, 3)
        scene.camera = cam
        from studio.lighting_director import LightingDirector
        LightingDirector(scene).build_rig(mode="exterior_daylight", profile=dna.to_art_direction_profile(), camera=cam)

        scene.collection.objects.link(t_sum)
        t_sum.location = (0, 0, 4.0)
        t_sum["atelier_vegetation"] = "trees"
        rep = validate_and_repair_environment(scene, visual_dna=dna, terrain=lambda x, y: 0.0, max_retries=2)
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["status"], "repaired_and_approved")

        sync = sync_environmental_effects(scene, dna, weather="rain", wetness=0.6, wind_speed=1.1)
        inten = apply_intensity_state(scene, dna, {"atmosphere": 0.7, "lighting_contrast": 1.1})
        dirs = apply_director_visibility_priorities(scene, cam)
        post = configure_post_passes(scene, dna)
        self.assertEqual(sync["env_state"]["wetness"], 0.6)
        self.assertTrue(inten["dna_preserved"])
        self.assertTrue(dirs["applied"])
        self.assertTrue(post["post_ready"])


if __name__ == "__main__":
    unittest.main()
