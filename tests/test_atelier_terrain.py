"""Unit & Integration Tests for Atelier Terrain Overhaul."""
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np

from audio.sfx_foley import SURFACE_FOLEY_PARAMS, synthesize_footstep_sequence
from terrain.assets import discover_terrain_assets, resolve_ground_texture_maps
from terrain.decals import DECAL_TYPES, place_ground_decals
from terrain.engine import TerrainForge
from terrain.inspector import inspect_ground_materials, inspect_terrain
from terrain.interaction import TerrainSurfaceResolver, animate_terrain_aware_walk
from terrain.materials import GROUND_MATERIAL_PROFILES, GROUND_SURFACE_TYPES, build_ground_material, resolve_surface_type
from terrain.presets import TERRAIN_PRESET_NAMES, get_terrain_preset_spec, list_terrain_presets
from terrain.roads import apply_roads, catmull_rom_resample, resolve_road_style
from terrain.scatter import SCATTER_PROFILES
from terrain.spec import TerrainSpec
from terrain.surfaces import compute_multilayer_terrain_masks
from terrain.tiling import resolve_terrain_quality
from terrain.weather import WEATHER_PRESETS, apply_weather_to_terrain_materials, resolve_weather_state


class AtelierTerrainTests(unittest.TestCase):
    def test_16_ground_surfaces_and_asset_resolution(self):
        self.assertEqual(len(GROUND_SURFACE_TYPES), 16)
        self.assertEqual(set(GROUND_SURFACE_TYPES), set(GROUND_MATERIAL_PROFILES.keys()))
        idx = discover_terrain_assets()
        self.assertIn("models", idx)
        with tempfile.TemporaryDirectory() as tmp:
            for s in ("cobblestone", "flagstone", "packed_dirt", "grass", "mud", "moss"):
                maps = resolve_ground_texture_maps(s, asset_index=idx, resolution=128, cache_dir=tmp)
                self.assertTrue(Path(maps["BaseColor"]).is_file(), f"Missing BaseColor for {s}")
                self.assertTrue(Path(maps["NormalGL"]).is_file(), f"Missing NormalGL for {s}")
        self.assertEqual(resolve_surface_type("cobble"), "cobblestone")
        self.assertEqual(resolve_surface_type("farmland"), "agricultural_field")

    def test_15_presets_and_4_quality_levels(self):
        self.assertEqual(len(TERRAIN_PRESET_NAMES), 15)
        self.assertEqual(len(list_terrain_presets()), 15)
        for p in TERRAIN_PRESET_NAMES:
            sp = TerrainSpec.from_preset(p)
            self.assertEqual(sp.data["identity"]["preset"], p)
        for q in ("draft", "preview", "production", "cinematic"):
            cfg = resolve_terrain_quality(q)
            self.assertEqual(cfg["name"], q)

    def test_weather_controls_and_materials(self):
        self.assertGreaterEqual(len(WEATHER_PRESETS), 8)
        st = resolve_weather_state({"preset": "rain", "wet": 0.9})
        self.assertAlmostEqual(st["wet"], 0.9)
        self.assertGreater(st["rain_ripples"], 0.5)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        mat = build_ground_material("cobblestone", profile="cinematic_anime", quality="draft")
        bpy.ops.mesh.primitive_plane_add(size=8)
        bpy.context.active_object.data.materials.append(mat)
        res = apply_weather_to_terrain_materials("rain", keyframe=24)
        self.assertGreaterEqual(res["materials_updated"], 1)
        self.assertIn("atelier_weather_rain_ripples", mat.node_tree.nodes)

    def test_roads_decals_scatter_interaction_and_inspector(self):
        self.assertEqual(len(DECAL_TYPES), 11)
        self.assertEqual(len(SCATTER_PROFILES), 13)
        self.assertIn("mud", SURFACE_FOLEY_PARAMS)
        self.assertIn("cobblestone", SURFACE_FOLEY_PARAMS)

        pts = catmull_rom_resample([(-20, 0), (0, 2), (20, 0)], samples_per_segment=6)
        self.assertGreater(len(pts), 12)
        key, _ = resolve_road_style("paved_road")
        self.assertEqual(key, "medieval_cobblestone")

        bpy.ops.wm.read_factory_settings(use_empty=True)
        forge = TerrainForge(bpy.context.scene)
        sp = get_terrain_preset_spec("weathered_lower_district", {
            "geometry": {"width": 60.0, "length": 60.0, "resolution": 32, "tile_grid": [2, 2]},
            "decals": [{"type": "cracks", "x": 0.0, "y": 0.0}, {"type": "moss", "x": 2.0, "y": 1.0}],
            "vegetation": {"enabled": False},
            "production": {"terrain_quality": "production"},
        })
        res = forge.generate(
            sp,
            building_placements=[{"id": "b1", "origin": (0.0, 9.0), "width": 6.0, "length": 5.0}],
            camera_pos=(0.0, -10.0, 4.0),
        )
        self.assertTrue(res["inspection"]["passed"])
        self.assertGreater(res["decals"]["placed"], 0)
        self.assertGreater(res["scatter"]["placed"], 0)

        audit = inspect_ground_materials(bpy.context.scene)
        self.assertEqual(audit["blocking_defects"], [])

        resolver = forge.surface_resolver()
        bpy.ops.mesh.primitive_cube_add(size=1.4)
        walker = bpy.context.active_object
        walk_res = animate_terrain_aware_walk(walker, [(-8.0, 0.0), (8.0, 0.0)], 1, 36, resolver)
        self.assertGreater(len(walk_res["footsteps"]), 4)
        pcm, sr = synthesize_footstep_sequence(walk_res["footsteps"], 2.0)
        self.assertEqual(sr, 48000)
        self.assertEqual(pcm.shape[1], 2)


if __name__ == "__main__":
    unittest.main()
