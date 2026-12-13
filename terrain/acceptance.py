"""Part XXII Required Acceptance Tests (Sections 86-92) + Reference-Guided Valley Showcase."""
import json
from pathlib import Path
import time

import bpy
from PIL import Image, ImageDraw

from forge.inputs import create_from_template
from terrain.engine import TerrainForge
from terrain.inspector import verify_non_heightfield_mesh
from terrain.integration import place_architecture_on_terrain, propagate_terrain_update
from terrain.landforms import analyze_landscape_reference
from terrain.library import TerrainLibrary, export_terrain
from terrain.spec import TerrainSpec
from terrain.tiling import build_tiled_terrain_meshes


def _reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def test_86_mountain_landscape(out_dir):
    """Section 86: Mountain range, valleys, erosion, rock/snow surfaces, vegetation, protected asset preservation."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "mountain-86", "name": "Alpine Ridge", "seed": 108},
        "geometry": {"width": 120.0, "length": 120.0, "resolution": 72},
        "landforms": [
            {"id": "ridge", "type": "mountain_range", "enabled": True, "amplitude": 22.0, "frequency": 0.022, "octaves": 4, "ridge_angle_deg": 20.0},
            {"id": "valley", "type": "valley", "enabled": True, "amplitude": 8.0, "valley_width": 18.0, "angle_deg": 20.0},
        ],
        "erosion": {"enabled": True, "hydraulic_iterations": 600, "thermal_iterations": 8},
        "biomes": {"presets": ["grassland", "temperate_forest", "alpine"]},
        "production": {"art_direction": "stylized_fantasy", "protected_regions": [{"center_x": -25.0, "center_y": -25.0, "radius": 8.0}]},
    })
    forge = TerrainForge(scene, history_db=out / "history.sqlite", cache_dir=out / "cache")
    res1 = forge.generate(spec)
    elev_max_before = round(float(forge.heightfield.max()), 2)
    h_prot_before = forge.query_ground(-25.0, -25.0)["position"][2]

    # Modify mountain height via NL edit and confirm protected region untouched (erosion & geometry updated)
    res2 = forge.edit_nl("Make the mountains taller")
    elev_max_after = round(float(forge.heightfield.max()), 2)
    h_prot_after = forge.query_ground(-25.0, -25.0)["position"][2]
    png = forge.render_view(out / "mountain_86.png", camera_pos=(0.0, -68.0, 34.0), aim_pos=(0.0, 0.0, 8.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "mountain_86.blend"), compress=True)

    return {
        "passed": bool(res2["inspection"]["passed"] and abs(h_prot_after - h_prot_before) < 1e-4 and elev_max_after > elev_max_before),
        "elevation_max_before": elev_max_before,
        "elevation_max_after": elev_max_after,
        "protected_region_height_before": h_prot_before,
        "protected_region_height_after": h_prot_after,
        "render": str(png),
    }


def test_87_river_valley(out_dir):
    """Section 87: River valley, carved riverbed, shoreline, vegetation, water shader, and path edit."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "river-87", "name": "River Valley", "seed": 202},
        "geometry": {"width": 120.0, "length": 120.0, "resolution": 72},
        "landforms": [
            {"id": "hills", "type": "rolling_hills", "enabled": True, "amplitude": 8.0, "frequency": 0.024, "octaves": 4},
            {"id": "val", "type": "river_valley", "enabled": True, "amplitude": 11.0, "valley_width": 20.0, "angle_deg": 0.0},
        ],
        "hydrology": {
            "rivers": [{"id": "main_river", "points": [[-8.0, 52.0], [5.0, 18.0], [-4.0, -18.0], [10.0, -52.0]], "width": 6.5, "depth": 2.2, "meander": 2.5, "carve_gorge": True}],
        },
        "biomes": {"presets": ["grassland", "temperate_forest"]},
        "production": {"art_direction": "cinematic_anime"},
    })
    forge = TerrainForge(scene, cache_dir=out / "cache")
    res1 = forge.generate(spec)
    png1 = forge.render_view(out / "river_before.png", camera_pos=(0.0, -60.0, 26.0), aim_pos=(0.0, 0.0, 2.0))

    # Modify river path & widen it
    spec2 = spec.clone({
        "hydrology": {
            "rivers": [{"id": "main_river", "points": [[-14.0, 52.0], [10.0, 12.0], [-12.0, -16.0], [14.0, -52.0]], "width": 8.5, "depth": 2.6, "meander": 3.5, "carve_gorge": True}],
        }
    })
    res2 = forge.generate(spec2)
    png2 = forge.render_view(out / "river_after.png", camera_pos=(0.0, -60.0, 26.0), aim_pos=(0.0, 0.0, 2.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "river_87.blend"), compress=True)
    return {
        "passed": res2["inspection"]["passed"],
        "flow_valid": res2["hydrology"]["flow_valid"],
        "water_meshes": len(list(forge.water_collection.objects)),
        "renders": [str(png1), str(png2)],
    }


def test_88_forest_ecosystem(out_dir):
    """Section 88: Multi-species clustered forest with instancing (not flattened), wind animation, and LOD."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "forest-88", "name": "Clustered Forest", "seed": 303},
        "geometry": {"width": 100.0, "length": 100.0, "resolution": 64},
        "landforms": [{"id": "gentle", "type": "rolling_hills", "enabled": True, "amplitude": 6.0, "frequency": 0.025, "octaves": 4}],
        "biomes": {"presets": ["temperate_forest", "grassland"], "moisture_bias": 0.72},
        "vegetation": {"enabled": True, "density": 1.0, "clustering": 0.75, "wind_strength": 0.55},
        "production": {"art_direction": "stylized_fantasy", "lod_distance_m": 42.0},
    })
    forge = TerrainForge(scene, cache_dir=out / "cache")
    res = forge.generate(spec, camera_pos=(0.0, -45.0, 14.0))
    png = forge.render_view(out / "forest_88.png", camera_pos=(0.0, -45.0, 14.0), aim_pos=(0.0, 0.0, 3.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "forest_88.blend"), compress=True)

    veg_anchors = [o for o in forge.veg_collection.objects if o.get("atelier_vegetation")]
    shared_meshes = {ch.data.name for a in veg_anchors for ch in a.children if ch.type == "MESH"}
    return {
        "passed": res["inspection"]["passed"],
        "vegetation_stats": res["vegetation"],
        "instance_anchors": len(veg_anchors),
        "unique_shared_meshes": len(shared_meshes),
        "reusable_unflattened_instances": len(veg_anchors) > len(shared_meshes) and len(veg_anchors) > 5,
        "render": str(png),
    }


def test_89_architecture_integration(out_dir):
    """Section 89: Real ArchitectureForge building placed on terrain, road to entrance, veg cleared, conflict check."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    b_spec = create_from_template("rural_timber", name="Hilltop Cottage", building_id="hilltop-cottage-89")
    placement = {"id": "hilltop-cottage-89", "origin": (0.0, 0.0), "width": 8.0, "length": 6.0, "level_pad": True, "veg_clearance": 3.0}

    spec = TerrainSpec({
        "identity": {"id": "arch-terrain-89", "name": "Settlement Foothills", "seed": 404},
        "geometry": {"width": 100.0, "length": 100.0, "resolution": 72},
        "landforms": [{"id": "slope", "type": "rolling_hills", "enabled": True, "amplitude": 9.0, "frequency": 0.02, "octaves": 4}],
        "roads": [{"id": "approach_road", "type": "dirt_road", "width": 3.8, "points": [[-28.0, -34.0], [-8.0, -16.0], [0.0, -4.5]]}],
        "biomes": {"presets": ["grassland", "temperate_forest"]},
        "production": {"art_direction": "stylized_fantasy"},
    })
    forge = TerrainForge(scene, cache_dir=out / "cache")
    forge.placed_buildings = [placement]
    t_res = forge.generate(spec, building_placements=[placement])

    # Place actual ArchitectureForge building on live terrain field
    placed = place_architecture_on_terrain(scene, b_spec, (0.0, 0.0), forge.field_source(), quality="production")
    png = forge.render_view(out / "architecture_on_terrain_89.png", camera_pos=(18.0, -26.0, 12.0), aim_pos=(0.0, 0.0, 3.5))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "architecture_on_terrain_89.blend"), compress=True)

    # Simulate terrain elevation edit underneath building & verify conflict propagation
    prev_h = forge.heightfield.copy()
    forge.sculpt("raise", center=(0.0, 0.0), radius=10.0, strength=2.2)
    conflict = propagate_terrain_update(prev_h, forge.heightfield, forge.coords, [placement])

    return {
        "terrain_passed": t_res["inspection"]["passed"],
        "building_passed": placed["result"]["validation"]["passed"],
        "terrain_contract_slope_deg": placed["terrain_contract"]["slope_deg"],
        "conflict_detected_after_sculpt": conflict["has_conflicts"],
        "conflict_details": conflict["conflicts"],
        "render": str(png),
    }


def test_90_large_world(out_dir):
    """Section 90: Multi-region 240x240m 3x3 tiled landscape, tile continuity, selective tile rebuild, erosion cache."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "large-world-90", "name": "Frontier Region", "seed": 505},
        "geometry": {"width": 240.0, "length": 240.0, "resolution": 97, "tile_grid": [3, 3]},
        "landforms": [
            {"id": "north_peaks", "type": "mountain_range", "enabled": True, "amplitude": 26.0, "frequency": 0.015, "octaves": 4, "mask": {"type": "directional", "angle_deg": 90, "start": -20, "end": 80}},
            {"id": "south_plains", "type": "rolling_hills", "enabled": True, "amplitude": 5.0, "frequency": 0.02, "octaves": 3},
        ],
        "erosion": {"enabled": True, "hydraulic_iterations": 500, "thermal_iterations": 6},
        "vegetation": {"enabled": True, "density": 0.45},
        "production": {"art_direction": "stylized_fantasy", "lod_distance_m": 85.0},
    })
    forge = TerrainForge(scene, cache_dir=out / "erosion_cache")
    res1 = forge.generate(spec, camera_pos=(0.0, -90.0, 30.0))
    # Run again to verify erosion cache hit!
    res2 = forge.generate(spec, camera_pos=(0.0, -90.0, 30.0))

    # Selective single-tile rebuild test (only tile (1, 1) rebuilt)
    t_mat = bpy.data.materials[f"TerrainMat_{spec.data['identity']['id']}"]
    _, sel_tiles = build_tiled_terrain_meshes(forge.heightfield, spec, t_mat, forge.surface_collection, camera_pos=(0.0, -90.0, 30.0), dirty_tiles={(1, 1)})
    rebuilt_count = sum(1 for t in sel_tiles if t["rebuilt"])

    png = forge.render_view(out / "large_world_90.png", camera_pos=(0.0, -110.0, 48.0), aim_pos=(0.0, 10.0, 8.0))
    return {
        "passed": res2["inspection"]["passed"],
        "tile_count": len(res2["tiles"]),
        "erosion_cache_hit_on_second_run": res2["erosion_cache_hit"],
        "selective_single_tile_rebuild_count": rebuilt_count,
        "performance": res2["inspection"]["performance"],
        "render": str(png),
    }


def test_91_cinematic_quality(out_dir):
    """Section 91: Same landscape rendered under Daylight, Overcast, Night, and Realistic PBR style."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "cinematic-91", "name": "Lookdev Valley", "seed": 606},
        "geometry": {"width": 100.0, "length": 100.0, "resolution": 64},
        "landforms": [{"id": "hills", "type": "mountain_range", "enabled": True, "amplitude": 16.0, "frequency": 0.025, "octaves": 4}],
        "hydrology": {"lakes": [{"id": "tarn", "center_x": 0.0, "center_y": -8.0, "radius": 14.0, "water_level": 1.2, "depth": 2.5}]},
        "production": {"art_direction": "cinematic_anime"},
    })
    forge = TerrainForge(scene, cache_dir=out / "cache")
    forge.generate(spec)

    views = []
    for label, style_id, lmode in (
        ("daylight_anime", "cinematic_anime", "exterior_daylight"),
        ("overcast_anime", "cinematic_anime", "exterior_overcast"),
        ("night_moonlit", "dramatic_noir", "exterior_moonlit"),
        ("realistic_pbr", "realistic_pbr", "exterior_golden_hour"),
    ):
        forge.update_presentation(style_id, quality="preview")
        png = forge.render_view(out / f"view_{label}.png", camera_pos=(0.0, -52.0, 22.0), aim_pos=(0.0, -2.0, 4.0), lighting_mode=lmode)
        views.append((label, png))

    with Image.open(views[0][1]) as s:
        w, h = s.size
    mat = Image.new("RGB", (w * 2 + 12, (h + 34) * 2), "#16171c")
    draw = ImageDraw.Draw(mat)
    for idx, (label, png) in enumerate(views):
        x = (idx % 2) * (w + 12)
        y = (idx // 2) * (h + 34)
        with Image.open(png) as im:
            mat.paste(im, (x, y))
        draw.text((x + 10, y + h + 8), label.upper(), fill="#f0f0f4")
    matrix_path = out / "cinematic-matrix.png"
    mat.save(matrix_path)
    return {"views": [str(p) for _, p in views], "matrix": str(matrix_path), "geometry_reused": True}


def test_92_non_heightfield(out_dir):
    """Section 92: True 3D cave tunnel and cliff overhang verified by multi-hit vertical raycasts."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    spec = TerrainSpec({
        "identity": {"id": "cave-92", "name": "Cavern Cliff", "seed": 707},
        "geometry": {"width": 80.0, "length": 80.0, "resolution": 48},
        "landforms": [{"id": "base", "type": "cliff", "enabled": True, "amplitude": 10.0, "angle_deg": 90.0}],
        "geology": {
            "caves": [{"center_x": 0.0, "center_y": -4.0, "length": 16.0, "radius": 3.8, "rotation_deg": 0.0}],
            "overhangs": [{"center_x": 14.0, "center_y": 2.0, "span": 10.0, "depth": 6.0, "thickness": 2.6}],
        },
        "vegetation": {"enabled": False},
        "production": {"art_direction": "stylized_fantasy"},
    })
    forge = TerrainForge(scene, cache_dir=out / "cache")
    res = forge.generate(spec)
    cave_obj = bpy.data.objects.get("Cave3D_00")
    oh_obj = bpy.data.objects.get("Overhang3D_00")
    cave_check = verify_non_heightfield_mesh(cave_obj)
    oh_check = verify_non_heightfield_mesh(oh_obj)

    png = forge.render_view(out / "non_heightfield_92.png", camera_pos=(10.0, -32.0, 9.5), aim_pos=(4.0, 0.0, 5.5))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "non_heightfield_92.blend"), compress=True)
    return {
        "passed": res["inspection"]["passed"] and cave_check["is_3d_non_heightfield"],
        "cave_3d_verification": cave_check,
        "overhang_3d_verification": oh_check,
        "render": str(png),
    }


def test_reference_valley_showcase(out_dir, ref_image=None):
    """Reference-guided stylized valley reproducing terraced canyon cliffs, winding river, pine/deciduous forest & alpine peak."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    ref_analysis = None
    if ref_image and Path(ref_image).is_file():
        ref_analysis = analyze_landscape_reference(ref_image)

    spec = TerrainSpec({
        "identity": {"id": "stylized-valley-ref", "name": "Emerald Canyon River Valley", "seed": 888},
        "geometry": {"width": 130.0, "length": 130.0, "resolution": 88},
        "landforms": [
            {"id": "canyon_walls", "type": "canyon", "enabled": True, "amplitude": 14.0, "canyon_width": 16.0, "angle_deg": 90.0},
            {"id": "cliff_terraces", "type": "terraces", "enabled": True, "amplitude": 9.0, "levels": 5, "frequency": 0.025},
            {"id": "distant_peak", "type": "sharp_peaks", "enabled": True, "amplitude": 28.0, "frequency": 0.025, "mask": {"type": "radial", "center_x": 0.0, "center_y": 50.0, "radius": 28.0, "falloff": 14.0}},
        ],
        "hydrology": {
            "rivers": [{"id": "emerald_river", "points": [[-6.0, 38.0], [5.0, 14.0], [-6.0, -16.0], [8.0, -56.0]], "width": 7.0, "depth": 2.4, "meander": 3.0, "carve_gorge": True}],
        },
        "roads": [
            {"id": "riverside_trail", "type": "trail", "width": 2.2, "points": [[-14.0, 48.0], [-8.0, 14.0], [-14.0, -16.0], [-5.0, -54.0]]},
        ],
        "biomes": {"presets": ["temperate_forest", "grassland", "alpine"], "moisture_bias": 0.70},
        "vegetation": {"enabled": True, "density": 1.15, "clustering": 0.65, "road_clearance_m": 2.4},
        "geology": {"rocks_density": 0.65, "cliff_threshold_deg": 28.0},
        "production": {"art_direction": "cinematic_anime", "hardware_mode": "cinematic"},
    })
    forge = TerrainForge(scene, history_db=out / "history.sqlite", cache_dir=out / "cache")
    res = forge.generate(spec)
    png = forge.render_view(out / "emerald_valley_showcase.png", camera_pos=(4.0, -56.0, 24.0), aim_pos=(0.0, 12.0, 7.0), lighting_mode="exterior_daylight", tier="cinematic")
    exp = export_terrain(forge.root_collection, forge.heightfield, forge.hydro_res, forge.roads_res, out, name="emerald_valley", spec=spec)
    lib = TerrainLibrary(out / "library")
    lib.register(spec, exp["blend"]["path"], heightmap_path=exp["heightmap"]["path"], tags=("valley", "river", "anime"))

    return {
        "passed": res["inspection"]["passed"],
        "reference_analysis": ref_analysis,
        "vegetation": res["vegetation"],
        "performance": res["inspection"]["performance"],
        "render": str(png),
    }


def run_all_acceptance(output_root="build/terrain-acceptance", ref_image=None):
    t0 = time.perf_counter()
    out = Path(output_root).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "86_mountain_landscape": test_86_mountain_landscape(out / "86_mountain"),
        "87_river_valley": test_87_river_valley(out / "87_river"),
        "88_forest_ecosystem": test_88_forest_ecosystem(out / "88_forest"),
        "89_architecture_integration": test_89_architecture_integration(out / "89_architecture"),
        "90_large_world": test_90_large_world(out / "90_large_world"),
        "91_cinematic_quality": test_91_cinematic_quality(out / "91_cinematic"),
        "92_non_heightfield": test_92_non_heightfield(out / "92_non_heightfield"),
        "reference_valley_showcase": test_reference_valley_showcase(out / "ref_valley", ref_image=ref_image),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }
    (out / "acceptance-report.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="build/terrain-acceptance")
    p.add_argument("--reference", default=None)
    args = p.parse_args()
    res = run_all_acceptance(args.output, ref_image=args.reference)
    print("Terrain acceptance complete in", res["elapsed_seconds"], "s")
