"""Property-based, adversarial fault-injection, and regression tests for SIACE."""
from random import Random
import tempfile
from pathlib import Path
import unittest

import bpy

from forge.blueprint import (
    BlueprintValidationError,
    BuildingBlueprint,
    CATEGORY_STRUCTURAL_RULES,
    ai_intent_to_blueprint,
    validate_category_structure,
)
from forge.building_inspector import (
    classify_architectural_asset,
    inspect_building_siace,
    repair_building_siace,
    validate_roof_coverage,
)
from forge.engine import ArchitectureForge
from forge.interfaces import TerrainFixture
from forge.modular import STANDARD_SOCKET_SCHEMA
from forge.styles import apply_style_to_spec


class SiaceTests(unittest.TestCase):
    def test_150_randomized_blueprints_and_representative_3d_compiles(self):
        rng = Random(2026)
        footprints = ("rectangular", "square", "l_shaped", "u_shaped", "t_shaped", "courtyard", "circular", "polygonal", "asymmetrical")
        roof_types = ("gable", "hip", "mansard", "gambrel", "flat", "shed", "curved", "dome", "tower")
        styles = ("rural_timber", "urban_commercial", "civic_classical", "industrial_mill")

        valid_blueprints = []
        for idx in range(150):
            fp = footprints[idx % len(footprints)]
            rt = roof_types[(idx * 3 + rng.randint(0, 4)) % len(roof_types)]
            if fp == "courtyard" and rt in ("dome", "tower", "curved"):
                rt = "hip"
            floors = rng.randint(1, 3)
            fh = round(rng.uniform(2.5, 3.6), 2)
            w_val = round(rng.uniform(8.8, 14.0), 2) if fp == "circular" else round(rng.uniform(5.6, 14.0), 2)
            l_val = round(rng.uniform(8.8, 14.0), 2) if fp == "circular" else round(rng.uniform(5.6, 14.0), 2)
            door_w = 0.72 if fp in ("circular", "polygonal") else 1.15
            spec = apply_style_to_spec({}, styles[idx % len(styles)]).clone({
                "identity": {"id": f"rand-{idx:03d}", "name": f"Rand_{fp}_{rt}"},
                "dimensions": {
                    "width": w_val,
                    "length": l_val,
                    "floor_count": floors,
                    "floor_heights": [fh] * floors,
                    "roof_pitch_deg": round(rng.uniform(18.0, 52.0), 1),
                    "wall_thickness": round(rng.uniform(0.22, 0.48), 2),
                },
                "architecture": {
                    "footprint": fp,
                    "roof_type": rt,
                    "roof_overhang": round(rng.uniform(0.25, 0.65), 2),
                    "windows": {"height": round(min(1.3, fh - 0.8), 2), "width": 0.95},
                    "doors": [{"wall": 0, "offset": 0.0, "width": door_w, "height": round(min(2.15, fh - 0.35), 2), "style": "timber", "steps": True, "porch": False}],
                    "balconies": [{"floor": 1, "wall": 0, "width": 2.4, "depth": 1.1}] if floors >= 2 and idx % 4 == 0 else [],
                },
                "metadata": {"seed": 1000 + idx},
            })
            bp = BuildingBlueprint(spec)
            self.assertTrue(bp.validate())
            valid_blueprints.append(bp)

        # Full 3D deterministic Blender compilation across diverse footprints, roof types & sloped terrain
        samples_to_compile = [
            ("rectangular", "gable", 0.0),
            ("l_shaped", "hip", 0.12),
            ("t_shaped", "gable", 0.0),
            ("u_shaped", "mansard", 0.0),
            ("courtyard", "hip", 0.0),
            ("circular", "dome", 0.0),
            ("polygonal", "hip", 0.05),
            ("asymmetrical", "flat", 0.0),
            ("square", "shed", -0.10),
        ]
        for idx, (fp, rt, slope_x) in enumerate(samples_to_compile):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            dw = 0.72 if fp in ("circular", "polygonal") else 1.15
            spec = apply_style_to_spec({}, "rural_timber").clone({
                "identity": {"id": f"comp-{idx}", "name": f"Comp_{fp}_{rt}"},
                "dimensions": {"width": 9.5, "length": 7.8, "floor_count": 2, "floor_heights": [2.9, 2.7]},
                "architecture": {
                    "footprint": fp,
                    "roof_type": rt,
                    "stairs": {"enabled": True, "exterior": False},
                    "doors": [{"wall": 0, "offset": 0.0, "width": dw, "height": 2.15, "style": "timber", "steps": True, "porch": False}],
                },
            })
            terrain = TerrainFixture("slope", base_z=-1.2 if slope_x < 0 else 0.5, slope_x=slope_x, slope_y=0.04)
            res = ArchitectureForge().generate(spec, terrain=terrain, quality="preview")
            val = res["validation"]
            self.assertTrue(val["passed"], msg=f"SIACE compile failed for ({fp}, {rt}): {val['siace']['blocking_defects']}")
            self.assertGreaterEqual(val["siace"]["roof_coverage"]["coverage_pct"], 98.5)
            self.assertEqual(val["siace"]["roof_coverage"]["courtyard_occluded_samples"], 0)

    def test_blueprint_rejects_ai_raw_coords_and_malformed_inputs(self):
        with self.assertRaises(BlueprintValidationError):
            ai_intent_to_blueprint({"archetype": "house", "raw_vertex_coords": [[0, 0, 0]]})
        with self.assertRaises(BlueprintValidationError):
            ai_intent_to_blueprint({"archetype": "house", "roof_pitch_deg": 120.0})
        with self.assertRaises(BlueprintValidationError):
            ai_intent_to_blueprint({"archetype": "house", "roof_type": "nonexistent_roof"})

    def test_adversarial_malformed_structures_detected_and_repaired(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        forge = ArchitectureForge()
        res = forge.compile_blueprint({"archetype": "house", "roof_type": "gable", "floor_count": 2}, quality="production")
        bp = res["blueprint"]
        dep = res["dependency_graph"]
        root = bpy.data.collections[res["collection"]]

        # 1. Inject duplicate primary roof -> must be caught, then repaired!
        dup_roof = [o for o in root.all_objects if o.get("atelier_forge_role") == "roof"][0].copy()
        dup_roof.data = dup_roof.data.copy()
        dup_roof.location.z += 0.35
        dup_roof["atelier_roof_role"] = "primary"
        root.objects.link(dup_roof)
        bad_dup = inspect_building_siace(bp, root, dependency_graph=dep)
        self.assertFalse(bad_dup["passed"])
        self.assertIn("duplicate_primary_roofs", [d["check"] for d in bad_dup["blocking_defects"]])

        rep_dup = repair_building_siace(bp, root, forge.materials, dependency_graph=dep, max_retries=2)
        self.assertTrue(rep_dup["repaired"], msg=rep_dup)

        # 2. Inject floating chimney/detail 3m above roof -> must be detected!
        bpy.ops.mesh.primitive_cube_add(size=0.6, location=(0.0, 0.0, 12.0))
        ghost = bpy.context.active_object
        ghost.name = "FloatingChimney"
        ghost["atelier_forge_role"] = "details"
        ghost.data.materials.append(forge.materials["foundation"])
        root.objects.link(ghost)
        dep.register(ghost.name, "details", supporting_ids=["roof"])
        bad_float = inspect_building_siace(bp, root, dependency_graph=dep)
        self.assertFalse(bad_float["passed"])
        self.assertIn("floating_component", [d["check"] for d in bad_float["blocking_defects"]])

        rep_float = repair_building_siace(bp, root, forge.materials, dependency_graph=dep, max_retries=2)
        self.assertTrue(rep_float["repaired"], msg=rep_float)

        # 3. Shrink roof to 50% width -> mathematical coverage must reject!
        roof_obj = [o for o in root.all_objects if o.get("atelier_forge_role") == "roof"][0]
        roof_obj.scale = (0.4, 1.0, 1.0)
        bpy.context.view_layer.update()
        bad_cov = validate_roof_coverage([roof_obj], bp, bp.data["upper_wall_top_z"])
        self.assertFalse(bad_cov["passed"])
        self.assertLess(bad_cov["coverage_pct"], 60.0)

    def test_asset_classification_sockets_and_category_constraints(self):
        self.assertGreaterEqual(len(STANDARD_SOCKET_SCHEMA), 12)
        with tempfile.TemporaryDirectory() as td:
            lantern_p = Path(td) / "ornate_lantern_prop.obj"
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.4, location=(0, 0, 0.4))
            obj = bpy.context.active_object
            obj.data.materials.append(bpy.data.materials.new("Brass"))
            bpy.ops.wm.obj_export(filepath=str(lantern_p))
            cls = classify_architectural_asset(lantern_p)
            self.assertEqual(cls["classification"], "Approved decorative component")

            bad_cube = Path(td) / "bare_cube.obj"
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 0.25))
            bpy.ops.wm.obj_export(filepath=str(bad_cube))
            self.assertEqual(classify_architectural_asset(bad_cube)["classification"], "Rejected asset")

        for cat, spec in CATEGORY_STRUCTURAL_RULES.items():
            valid_parts = [{"id": f"p_{i}", "role": r, "min_z": 0.0, "max_z": 1.0} for i, r in enumerate(spec["required_parts"])]
            self.assertTrue(validate_category_structure(cat, valid_parts)["valid"], msg=cat)
            bad_parts = [{"id": f"p_{i}", "role": r, "min_z": 2.5, "max_z": 3.5} for i, r in enumerate(spec["required_parts"])]
            self.assertFalse(validate_category_structure(cat, bad_parts)["valid"], msg=f"Float undetected in {cat}")


if __name__ == "__main__":
    unittest.main()
