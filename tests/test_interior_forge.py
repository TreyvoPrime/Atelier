"""Comprehensive unit and integration tests for Interior Forge."""
import json
import tempfile
import unittest
from pathlib import Path

import bpy
from PIL import Image, ImageDraw

from forge.engine import ArchitectureForge
from forge.inputs import create_from_template
from interior import (
    InteriorForge,
    InteriorHistory,
    InteriorSpec,
    RoomConnectivityGraph,
    SpatialGraph,
)
from interior.floorplan import ManualFloorPlanEditor, build_floor_plans
from interior.inputs import analyze_interior_reference, apply_nl_edit, propose_nl_edit, spec_from_interior_reference
from interior.inspector import inspect_interior, repair_interior
from interior.library import InteriorLibrary, export_interior, reuse_interior_in_scene
from interior.optimization import set_selective_room_visibility
from interior.protocols import (
    export_acoustic_contract,
    export_camera_staging_metadata,
    export_navigation_contract,
    set_cutaway_mode,
)
from interior.styles import NARRATIVE_CONTEXTS, generate_room_family, mix_interior_styles
from interior.ui_panel import register as register_interior_ui, render_floorplan_2d, unregister as unregister_interior_ui


class InteriorForgeTests(unittest.TestCase):
    def test_spec_locks_history_connectivity_and_room_families(self):
        spec = InteriorSpec({
            "identity": {"id": "lock-test", "name": "Lock House"},
            "generation": {"locks": ["materials", "layout"]},
        })
        with self.assertRaises(ValueError):
            spec.check_locks_against(spec.clone({"appearance": {"material_overrides": {"floor": {"class": "stone", "color": [0.5, 0.5, 0.5, 1.0]}}}}))

        mixed = mix_interior_styles("historic_palace", "modern_contemporary", ceiling_from="base", materials_from="secondary")
        self.assertIn("_x_", mixed["id"])
        self.assertEqual(mixed["ceiling_type"], "vaulted")

        fam = generate_room_family("bedroom", 4, style_profile="residential_rustic", seed=200)
        self.assertEqual(len(fam), 4)
        self.assertEqual(len({f["seed"] for f in fam}), 4)

        with tempfile.TemporaryDirectory() as tmp:
            hist = InteriorHistory(Path(tmp) / "int.sqlite")
            r1 = hist.commit(spec, "initial")
            hist.commit(spec.clone({"identity": {"narrative_context": "luxurious"}}), "lux")
            self.assertEqual(len(hist.list_revisions("lock-test")), 2)
            rolled = hist.rollback("lock-test", r1)
            self.assertEqual(rolled.data["identity"]["narrative_context"], "neutral")

    def test_floorplan_editor_dual_materials_and_connectivity(self):
        spec = InteriorSpec({
            "identity": {"id": "fp-test", "category": "hospital", "style_profile": "institutional_civic"},
            "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 3.2, "footprint": [[-6.0, -5.0], [6.0, -5.0], [6.0, 5.0], [-6.0, 5.0]]}]},
        })
        plans, conn = build_floor_plans(spec)
        self.assertEqual(len(plans[0]["rooms"]), 4)
        self.assertEqual(conn.unreachable_rooms(), [])

        editor = ManualFloorPlanEditor(spec)
        spec2 = editor.add_room("storage", "Annex", 6.0, -5.0, 9.5, -1.0)
        spec3 = editor.add_opening("door", (6.0, -3.0, 0.0), normal=(1.0, 0.0, 0.0))
        plans2, conn2 = build_floor_plans(spec3)
        self.assertEqual(len(plans2[0]["rooms"]), 5)
        self.assertEqual(conn2.unreachable_rooms(), [])
        spec_undone = editor.undo()
        self.assertLess(len(spec_undone.data["layout"]["manual_openings"]), len(spec3.data["layout"]["manual_openings"]))

    def test_architecture_sync_selective_edits_protocols_and_repair(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        b_spec = create_from_template(
            "residential",
            name="SyncedVilla",
            building_id="villa-int",
            overrides={"dimensions": {"width": 9.0, "length": 7.0, "floor_count": 2, "floor_heights": [3.0, 2.8]}},
        )
        arch = ArchitectureForge(bpy.context.scene)
        arch.generate(b_spec)

        forge = InteriorForge(bpy.context.scene)
        res = forge.generate_from_building(arch, style_profile="residential_rustic")
        self.assertTrue(res["inspection"]["passed"])
        self.assertEqual(len(res["floor_plans"]), 2)
        self.assertTrue(any(op["exterior_synced"] for fp in res["floor_plans"] for op in fp["openings"]))

        # Selective material update preserves furniture position & entity ID
        it0 = res["furnishings"]["placements"][0]
        obj0 = forge.furnishings["objects"][it0["id"]]
        eid0 = obj0["atelier_entity_id"]
        pos0 = tuple(obj0.location)
        upd = forge.edit_nl("Replace the flooring with stone")
        self.assertFalse(upd["geometry_rebuilt"])
        self.assertEqual(obj0["atelier_entity_id"], eid0)
        self.assertEqual(tuple(obj0.location), pos0)

        # Acoustic, navigation, cutaway & selective visibility
        ac = forge.acoustic_contract
        self.assertEqual(ac["schema_version"], 1)
        self.assertGreater(len(ac["acoustic_zones"]), 0)
        nav = forge.nav_contract
        self.assertTrue(nav["scale_valid"])

        cut = forge.set_cutaway(True)
        self.assertTrue(cut["cutaway_enabled"])
        forge.set_cutaway(False)
        vis = set_selective_room_visibility(forge.root_collection, active_floors={0})
        self.assertGreater(vis["culled_count"], 0)
        set_selective_room_visibility(forge.root_collection)

        # Float a piece intentionally -> repair snaps it cleanly back
        floor_item = next(it for it in res["furnishings"]["placements"] if it["support"] == "floor")
        bpy.data.objects[f"Furn_{floor_item['id']}"].location.z += 0.45
        rep = forge.repair()
        self.assertGreater(rep["repair_count"], 0)

    def test_nl_edits_reference_library_2d_floorplan_and_ui(self):
        spec = InteriorSpec()
        for cmd in (
            "Make this room larger",
            "Add a dining table near the window",
            "Replace the flooring with stone",
            "Move the bookshelf to the opposite wall",
            "Add another room connected to the hallway",
            "Make the interior feel more luxurious",
        ):
            prop = propose_nl_edit(spec, cmd)
            self.assertTrue(prop["understood"], f"Failed NL edit: {cmd}")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref_png = tmp_path / "room_ref.png"
            im = Image.new("RGB", (200, 140), (225, 220, 210))
            draw = ImageDraw.Draw(im)
            draw.rectangle([20, 95, 180, 140], fill=(120, 82, 52))
            im.save(ref_png)
            ref_spec, ref_info = spec_from_interior_reference(ref_png)
            self.assertIn("limitations", ref_info)
            self.assertGreater(len(ref_spec.data["geometry"]["floors"]), 0)

            bpy.ops.wm.read_factory_settings(use_empty=True)
            forge = InteriorForge(bpy.context.scene)
            res = forge.generate(ref_spec)
            self.assertTrue(res["inspection"]["passed"])

            fp_img = forge.render_floorplan(tmp_path / "floorplan.png")
            self.assertTrue(fp_img.is_file())

            exp = export_interior(
                forge.root_collection,
                tmp_path / "export",
                ref_spec,
                spatial_contract=res["spatial_contract"],
                acoustic_contract=res["acoustic_contract"],
                nav_contract=res["navigation_contract"],
                formats=("blend", "glb", "fbx"),
            )
            self.assertTrue(exp["glb"]["warnings"])
            self.assertIn("acoustic_contract", exp)

            lib = InteriorLibrary(tmp_path / "lib")
            rec = lib.register(ref_spec, exp["blend"]["path"], tags=("modern",))
            self.assertEqual(len(lib.search(tag="modern")), 1)
            fork = lib.fork_variant(rec["key"], "fork-01", "custom_prod")
            self.assertEqual(fork.data["identity"]["production"], "custom_prod")

            bpy.ops.wm.read_factory_settings(use_empty=True)
            reused = reuse_interior_in_scene(rec["blend"], location=(5.0, 0.0, 0.0))
            self.assertGreater(reused["imported_objects"], 0)

        register_interior_ui()
        self.assertTrue(hasattr(bpy.types.Scene, "atelier_interior"))
        unregister_interior_ui()


if __name__ == "__main__":
    unittest.main()
