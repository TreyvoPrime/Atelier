"""Comprehensive unit and integration tests for Terrain Forge."""
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np
from PIL import Image, ImageDraw

from terrain import TerrainCoordinates, TerrainForge, TerrainHistory, TerrainSpec
from terrain.biomes import evaluate_biomes, paint_biome_brush
from terrain.erosion import ErosionCache
from terrain.geology import build_3d_cave_or_arch, build_3d_overhang
from terrain.hydrology import apply_hydrology
from terrain.inputs import propose_terrain_nl_edit, spec_from_landscape_reference
from terrain.inspector import verify_non_heightfield_mesh
from terrain.integration import grade_building_pads, propagate_terrain_update, query_ground
from terrain.landforms import (
    LANDFORM_TYPES,
    compose_landforms,
    compute_terrain_derivatives,
    load_heightmap,
    save_heightmap,
)
from terrain.library import TerrainLibrary, export_terrain
from terrain.roads import apply_roads
from terrain.sculpt import BRUSH_OPS, LayerStack, TerrainStamp, apply_sculpt_brush
from terrain.ui_panel import register as register_terrain_ui, unregister as unregister_terrain_ui


class TerrainForgeTests(unittest.TestCase):
    def test_coordinates_history_and_protected_regions(self):
        spec = TerrainSpec({
            "identity": {"id": "coord-test", "seed": 11},
            "geometry": {"width": 100.0, "length": 100.0, "resolution": 32, "origin_global": [500.0, -300.0]},
        })
        coords = spec.coordinates()
        gx, gy = coords.local_to_global(10.0, -5.0)
        self.assertEqual((gx, gy), (510.0, -305.0))
        self.assertEqual(coords.global_to_local(gx, gy), (10.0, -5.0))
        t_info = coords.tile_info(25.0, 25.0, (2, 2))
        self.assertEqual(t_info["tile"], (1, 1))

        with tempfile.TemporaryDirectory() as tmp:
            hist = TerrainHistory(Path(tmp) / "terrain.sqlite")
            r1 = hist.commit(spec, "base")
            s2 = spec.clone({"geometry": {"width": 200.0}})
            hist.commit(s2, "widened")
            self.assertEqual(len(hist.list_revisions("coord-test")), 2)
            rolled = hist.rollback("coord-test", r1)
            self.assertEqual(rolled.data["geometry"]["width"], 100.0)

    def test_all_17_landforms_and_heightmap_roundtrip(self):
        for lf_type in LANDFORM_TYPES:
            spec = TerrainSpec({
                "geometry": {"width": 80.0, "length": 80.0, "resolution": 24},
                "landforms": [{"id": lf_type, "type": lf_type, "enabled": True, "amplitude": 10.0}],
            })
            h = compose_landforms(spec)
            self.assertEqual(h.shape, (24, 24))
            self.assertFalse(np.isnan(h).any())

        with tempfile.TemporaryDirectory() as tmp:
            hm_path = Path(tmp) / "hm.png"
            sample = np.linspace(0.0, 25.0, 32 * 32).reshape(32, 32)
            save_heightmap(sample, hm_path)
            loaded = load_heightmap(hm_path, min_elev=0.0, max_elev=25.0, target_res=24)
            self.assertEqual(loaded.shape, (24, 24))
            self.assertAlmostEqual(float(loaded.max()), 25.0, delta=0.5)

    def test_sculpt_brushes_stamps_and_layer_dependencies(self):
        base = np.zeros((32, 32), dtype=np.float64)
        prot = [{"center_x": 20.0, "center_y": 20.0, "radius": 6.0}]
        for op in BRUSH_OPS:
            res = apply_sculpt_brush(base, 80.0, 80.0, op, center=(0.0, 0.0), radius=10.0, strength=1.5, symmetry="x", protected_regions=prot)
            self.assertEqual(res.shape, (32, 32))
            # Protected zone at (20, 20) stays unmodified
            self.assertAlmostEqual(float(res[24, 24]), 0.0, places=4)

        stamp = TerrainStamp.builtin("crater", size=24)
        stamped = stamp.apply(base, 80.0, 80.0, center=(0.0, 0.0), scale_xy=20.0, scale_z=5.0)
        self.assertLess(float(stamped[16, 16]), 0.0)

        spec = TerrainSpec()
        stack = LayerStack(spec.data["sculpt_layers"])
        with self.assertRaises(ValueError):
            stack.reorder("erosion", 0)  # Erosion cannot precede base_landform

    def test_erosion_cache_and_hydrology_uphill_validation(self):
        spec = TerrainSpec({
            "geometry": {"width": 60.0, "length": 60.0, "resolution": 24},
            "landforms": [{"id": "slope", "type": "cliff", "enabled": True, "amplitude": 12.0, "angle_deg": 0.0}],
            "hydrology": {
                "rivers": [{"id": "uphill_bad", "points": [[-20.0, 0.0], [20.0, 0.0]], "width": 3.0, "depth": 1.0}],
                "physical_flow_check": True,
            },
        })
        h = compose_landforms(spec)
        coords = spec.coordinates()
        hydro = apply_hydrology(h, spec, coords)
        self.assertFalse(hydro["flow_valid"])
        self.assertTrue(hydro["flow_issues"])

        # Same path with fantasy_override=True passes
        spec_fant = spec.clone({"hydrology": {"rivers": [{"id": "uphill_bad", "points": [[-20.0, 0.0], [20.0, 0.0]], "width": 3.0, "depth": 1.0, "fantasy_override": True}]}})
        self.assertTrue(apply_hydrology(h, spec_fant, coords)["flow_valid"])

        with tempfile.TemporaryDirectory() as tmp:
            cache = ErosionCache(tmp)
            r1 = cache.get_or_run(h, 60.0, 60.0, {"hydraulic_iterations": 100, "thermal_iterations": 4, "strength": 1.0}, seed=9)
            r2 = cache.get_or_run(h, 60.0, 60.0, {"hydraulic_iterations": 100, "thermal_iterations": 4, "strength": 1.0}, seed=9)
            self.assertFalse(r1["cache_hit"])
            self.assertTrue(r2["cache_hit"])

    def test_biomes_roads_pads_and_ground_queries(self):
        spec = TerrainSpec({
            "geometry": {"width": 80.0, "length": 80.0, "resolution": 32},
            "roads": [{"id": "r1", "type": "dirt_road", "width": 3.2, "points": [[-30, -30], [0, 0], [30, 30]]}],
        })
        h = compose_landforms(spec)
        coords = spec.coordinates()
        hydro = apply_hydrology(h, spec, coords)
        roads = apply_roads(hydro["heightfield"], hydro["water_mask"], spec, coords)
        self.assertEqual(len(roads["network"]["edges"]), 1)

        pads = grade_building_pads(roads["heightfield"], [{"id": "b1", "origin": (0.0, 0.0), "width": 8.0, "length": 6.0}], coords)
        self.assertEqual(len(pads["exclusion_zones"]), 1)

        derivs = compute_terrain_derivatives(pads["heightfield"], 80.0, 80.0)
        biomes = evaluate_biomes(pads["heightfield"], derivs["slope_deg"], hydro["water_mask"], hydro["shore_mask"], spec)
        self.assertIn("grassland", biomes["biome_ids"])
        painted = paint_biome_brush(np.zeros_like(h), 80.0, 80.0, center=(0, 0), radius=10.0)
        self.assertGreater(float(painted.max()), 0.5)

        q = query_ground(pads["heightfield"], hydro["water_mask"], derivs["slope_deg"], coords, 0.0, 0.0)
        self.assertIn("walkable", q)
        conflict = propagate_terrain_update(h, pads["heightfield"] + 2.0, coords, [{"id": "b1", "origin": (0.0, 0.0)}])
        self.assertTrue(conflict["has_conflicts"])

    def test_nl_edits_reference_library_export_ui_and_3d_caves(self):
        spec = TerrainSpec()
        for cmd in (
            "Make the mountains taller",
            "Create a wide valley through the middle",
            "Add a river flowing toward the coast",
            "Reduce the density of trees near the road",
            "Make the cliffs sharper",
            "Add more vegetation around the lake",
        ):
            prop = propose_terrain_nl_edit(spec, cmd)
            self.assertTrue(prop["understood"], f"NL edit failed: {cmd}")

        bpy.ops.wm.read_factory_settings(use_empty=True)
        forge = TerrainForge(bpy.context.scene)
        small = TerrainSpec({
            "geometry": {"width": 60.0, "length": 60.0, "resolution": 24, "tile_grid": [2, 2]},
            "geology": {"caves": [{"center_x": 0.0, "center_y": 0.0, "length": 12.0, "radius": 3.0}]},
            "vegetation": {"enabled": False},
        })
        res = forge.generate(small)
        self.assertTrue(res["inspection"]["passed"])
        self.assertTrue(verify_non_heightfield_mesh(bpy.data.objects["Cave3D_00"])["is_3d_non_heightfield"])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ref_png = tmp_path / "landscape.png"
            im = Image.new("RGB", (160, 100), (140, 190, 240))
            draw = ImageDraw.Draw(im)
            draw.polygon([(0, 80), (40, 45), (80, 20), (120, 50), (160, 75), (160, 100), (0, 100)], fill=(65, 115, 55))
            im.save(ref_png)
            ref_spec, ref_analysis = spec_from_landscape_reference(ref_png)
            self.assertIn("limitations", ref_analysis)
            self.assertGreater(len(ref_spec.data["landforms"]), 0)

            exp = export_terrain(forge.root_collection, forge.heightfield, forge.hydro_res, forge.roads_res, tmp_path / "exp", spec=small)
            self.assertIn("blend", exp)
            self.assertIn("heightmap", exp)
            self.assertTrue(exp["glb"]["warnings"])

            lib = TerrainLibrary(tmp_path / "lib")
            rec = lib.register(small, exp["blend"]["path"], heightmap_path=exp["heightmap"]["path"], tags=("test",))
            self.assertEqual(len(lib.search(tag="test")), 1)
            fork = lib.fork_variant(f"{rec['id']}@v1", "fork-t1", "other_prod")
            self.assertEqual(fork.data["identity"]["production"], "other_prod")

        register_terrain_ui()
        self.assertTrue(hasattr(bpy.types.Scene, "atelier_terrain"))
        unregister_terrain_ui()

    def test_protected_region_preserved_after_erosion_nl_edit(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        forge = TerrainForge(bpy.context.scene)
        spec = TerrainSpec({
            "identity": {"id": "prot-erosion", "seed": 42},
            "geometry": {"width": 100.0, "length": 100.0, "resolution": 32},
            "landforms": [{"id": "ridge", "type": "mountain_range", "enabled": True, "amplitude": 18.0}],
            "erosion": {"enabled": True, "hydraulic_iterations": 120, "thermal_iterations": 4},
            "vegetation": {"enabled": False},
            "production": {"protected_regions": [{"center_x": -20.0, "center_y": -20.0, "radius": 8.0}]},
        })
        forge.generate(spec)
        h_before = forge.query_ground(-20.0, -20.0)["position"][2]
        peak_before = float(forge.heightfield.max())

        forge.edit_nl("Make the mountains taller")
        h_after = forge.query_ground(-20.0, -20.0)["position"][2]
        peak_after = float(forge.heightfield.max())

        self.assertGreater(peak_after, peak_before)
        self.assertAlmostEqual(h_after, h_before, places=4)


if __name__ == "__main__":
    unittest.main()
