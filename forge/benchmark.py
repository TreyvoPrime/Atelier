"""Part XX Required Demonstrations for Architecture Forge."""
import json
from math import radians
from pathlib import Path
import time

import bpy
import bmesh
from PIL import Image, ImageDraw

from forge.engine import ArchitectureForge
from forge.inputs import create_from_template
from forge.interfaces import (
    TerrainFixture,
    diff_interior_impact,
    save_contract,
)
from forge.library import (
    ArchitectureLibrary,
    export_building,
    reuse_building_in_scene,
)
from forge.modular import snap_modular_piece
from forge.validator import validate_building
from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.material_studio import create_material
from studio.post_process import apply_post_processing
from studio.rose_assets import resolve_asset_root


def _reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def _add_ground_plane(scene, size=40.0, art_profile="stylized_fantasy", color=(0.24, 0.34, 0.18, 1.0)):
    profile = resolve_profile(art_profile)
    mat = create_material("ForgeGroundPlane", "vegetation", color, profile)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=12, y_segments=12, size=size * 0.5)
    mesh = bpy.data.meshes.new("GroundMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("GroundPlane", mesh)
    scene.collection.objects.link(obj)
    return obj


def _add_terrain_mesh(scene, fixture, size=24.0):
    profile = resolve_profile("stylized_fantasy")
    mat = create_material("SlopedTerrainMat", "stone", (0.30, 0.36, 0.22, 1.0), profile)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=24, y_segments=24, size=size * 0.5)
    for v in bm.verts:
        v.co.z = fixture.sample(v.co.x, v.co.y)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SlopedTerrainMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("SlopedTerrain", mesh)
    scene.collection.objects.link(obj)
    return obj


def demo_59_workflow(out_dir):
    """Section 59: Full 18-step building creation, editing, lock check, export, and cross-scene reuse."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()
    _add_ground_plane(scene)

    # 1-5: Select category/style, configure footprint & dimensions, generate building
    spec = create_from_template(
        "residential",
        name="Lakstin Weaver House",
        building_id="weaver-house-59",
        overrides={
            "dimensions": {"width": 8.4, "length": 6.4, "floor_count": 2, "floor_heights": [3.0, 2.7]},
            "architecture": {"footprint": "l_shaped"},
        },
    )
    forge = ArchitectureForge(scene, history_db=out / "history.sqlite")
    gen = forge.generate(spec, quality="production")

    # 6: Inspect walls & roof
    wall_objs = [o for o in scene.objects if o.get("atelier_forge_role") == "wall"]
    roof_objs = [o for o in scene.objects if o.get("atelier_forge_role") == "roof"]
    assert wall_objs and roof_objs

    # 7-8: Add extra door, modify roof to hip with steeper pitch
    spec_v2 = spec.clone({
        "architecture": {
            "roof_type": "hip",
            "doors": spec.data["architecture"]["doors"] + [
                {"wall": 2, "offset": 0.0, "width": 1.05, "height": 2.1, "style": "side", "steps": True, "porch": False}
            ],
        },
        "dimensions": {"roof_pitch_deg": 40.0},
    })
    forge.update(spec_v2, note="added_side_door_and_hip_roof")

    # 9-11: Apply stylized materials & render preview
    preview_png = forge.setup_preview_studio(output_image=out / "demo59-preview.png", tier="preview", camera_pos=(12.0, -13.0, 6.5))

    # 12-13: Lock geometry/walls/footprint, change roof material, verify geometry unaffected
    forge.spec.lock("footprint", "walls", "openings", "dimensions")
    wall_count_before = len([o for o in scene.objects if o.get("atelier_forge_role") == "wall"])
    spec_v3 = forge.spec.clone({
        "visual": {
            "materials": {
                "roof": {"class": "stone", "color": [0.22, 0.28, 0.38, 1.0], "name": "SlateBlueRoof"}
            }
        }
    })
    update_res = forge.update(spec_v3, note="roof_material_only")
    assert update_res["geometry_rebuilt"] is False
    assert len([o for o in scene.objects if o.get("atelier_forge_role") == "wall"]) == wall_count_before

    # 14-16: Validate, save editable .blend, re-open in Blender
    val = validate_building(forge.spec, forge.root_collection, rendered_paths=[preview_png], quality="production")
    blend_path = out / "weaver_house_master.blend"
    export_building(forge.root_collection, blend_path, fmt="blend", spec=forge.spec)

    col_name = forge.root_collection.name
    bpy.ops.wm.open_mainfile(filepath=str(blend_path), use_scripts=False)
    reopened_col = bpy.data.collections.get(col_name)
    assert reopened_col is not None

    # 17: Export production-ready GLB and FBX + register in ArchitectureLibrary
    glb_res = export_building(reopened_col, out / "weaver_house.glb", fmt="glb", spec=forge.spec)
    fbx_res = export_building(reopened_col, out / "weaver_house.fbx", fmt="fbx", spec=forge.spec)
    lib = ArchitectureLibrary(out / "library")
    lib_rec = lib.register(forge.spec, blend_path, thumbnail_path=preview_png, approval_status="approved")

    # 18: Reuse building in a brand-new scene
    _reset()
    reuse_res = reuse_building_in_scene(blend_path, location=(4.0, 2.0, 0.0), rotation_deg=25.0)
    return {
        "preview": str(preview_png),
        "blend": str(blend_path),
        "glb": glb_res,
        "fbx": fbx_res,
        "library_record": lib_rec,
        "reused_in_fresh_scene": reuse_res,
        "selective_material_update": update_res["affected_components"],
        "validation_passed": val["passed"],
    }


def demo_60_multiple_styles(out_dir):
    """Section 60: 4 structurally distinct architectural styles rendered & validated."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    configs = [
        ("rural_residence", "rural_timber", "stylized_fantasy", "exterior_golden_hour", (11.5, -13.0, 5.6)),
        ("commercial_townhouse", "urban_commercial", "stylized_fantasy", "exterior_daylight", (12.5, -14.5, 6.8)),
        ("ornate_fantasy_hall", "ornate_fantasy", "cinematic_anime", "exterior_golden_hour", (15.5, -17.5, 8.2)),
        ("modern_glass_house", "modern_minimal", "realistic_pbr", "exterior_daylight", (13.5, -15.0, 6.2)),
    ]

    results = {}
    tiles = []
    for key, style_prof, art_dir, light_mode, cam_pos in configs:
        scene = _reset()
        _add_ground_plane(scene, art_profile=art_dir)
        spec = create_from_template(
            style_prof,
            name=f"Demo60_{key}",
            building_id=f"demo60-{key}",
            overrides={"identity": {"art_direction": art_dir}},
        )
        forge = ArchitectureForge(scene)
        gen = forge.generate(spec, quality="production")
        png = forge.setup_preview_studio(output_image=out / f"{key}.png", tier="preview", camera_pos=cam_pos, lighting_mode=light_mode)
        blend = out / f"{key}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
        val = validate_building(spec, forge.root_collection, rendered_paths=[png], quality="production")
        results[key] = {
            "style": style_prof,
            "art_direction": art_dir,
            "footprint": spec.data["architecture"]["footprint"],
            "roof_type": spec.data["architecture"]["roof_type"],
            "floors": spec.data["dimensions"]["floor_count"],
            "vertices": val["metrics"]["vertices"],
            "faces": val["metrics"]["faces"],
            "render": str(png),
            "blend": str(blend),
            "passed": val["passed"],
        }
        tiles.append((key, style_prof, png))

    with Image.open(tiles[0][2]) as sample:
        w, h = sample.size
    sheet = Image.new("RGB", (w * 2 + 12, (h + 36) * 2), "#18191e")
    draw = ImageDraw.Draw(sheet)
    for idx, (key, style_prof, png) in enumerate(tiles):
        x = (idx % 2) * (w + 12)
        y = (idx // 2) * (h + 36)
        with Image.open(png) as im:
            sheet.paste(im, (x, y))
        draw.text((x + 10, y + h + 8), f"{key} ({style_prof})", fill="#e6e6ee")
    showcase_path = out / "styles-showcase.png"
    sheet.save(showcase_path)
    results["showcase"] = str(showcase_path)
    return results


def demo_61_terrain_and_interior(out_dir):
    """Section 61: Uneven sloped terrain foundation adaptation & InteriorProtocol contract diff."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    terrain = TerrainFixture("hillside_slope", base_z=0.0, slope_x=0.16, slope_y=0.08, wave_amp=0.14)
    _add_terrain_mesh(scene, terrain)

    spec = create_from_template(
        "rural_timber",
        name="Hillside Manor",
        building_id="hillside-manor-61",
        overrides={
            "dimensions": {"width": 8.0, "length": 6.0, "floor_count": 2, "floor_heights": [2.9, 2.7]},
            "architecture": {"footprint": "rectangular", "foundation_type": "pillar_supported"},
        },
    )
    forge = ArchitectureForge(scene, history_db=out / "history.sqlite")
    gen = forge.generate(spec, terrain=terrain, quality="production")
    save_contract(gen["terrain_contract"], out / "terrain_contract.json")
    save_contract(gen["interior_contract"], out / "interior_protocol_v1.json")
    save_contract(gen["settlement_contract"], out / "settlement_contract.json")

    png = forge.setup_preview_studio(output_image=out / "hillside-manor.png", tier="preview", camera_pos=(11.5, -12.5, 6.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "hillside_manor.blend"), compress=True)

    # Apply exterior edit -> produce interior conflict report
    old_interior = gen["interior_contract"]
    edit_res = forge.edit_nl("Add another floor")
    save_contract(forge.interior_contract, out / "interior_protocol_v2.json")
    impact = diff_interior_impact(old_interior, forge.interior_contract)
    (out / "interior_impact_diff.json").write_text(json.dumps(impact, indent=2))

    return {
        "terrain_slope_deg": gen["terrain_contract"]["slope_deg"],
        "foundation_z": gen["validation"]["metrics"]["foundation_z"],
        "terrain_min_z": gen["terrain_contract"]["min_z"],
        "validation_passed": gen["validation"]["passed"],
        "openings_count": len(gen["interior_contract"]["openings"]),
        "interior_impact_after_floor_add": impact,
        "render": str(png),
    }


def demo_62_quality_comparison(out_dir):
    """Section 62: 5-stage visual progression from Blockout -> Modular -> Detailing -> Material -> Cinematic."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    stages = [
        ("1_blockout", "blockout", False, "exterior_overcast", False),
        ("2_modular", "preview", True, "exterior_daylight", False),
        ("3_detailing", "production", True, "exterior_daylight", False),
        ("4_materials", "production", True, "exterior_daylight", True),
        ("5_cinematic", "cinematic", True, "exterior_golden_hour", True),
    ]

    try:
        asset_root = resolve_asset_root()
        barrel_path = asset_root / "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel_Apples.fbx"
        tree_path = asset_root / "Stylized Nature MegaKit[Standard]/FBX/CommonTree_2.fbx"
        have_quaternius = barrel_path.is_file() and tree_path.is_file()
    except ValueError:
        have_quaternius = False

    rendered = []
    for label, q_tier, add_modular, light_mode, use_stylized_mats in stages:
        scene = _reset()
        art_prof = "cinematic_anime" if use_stylized_mats else "stylized_fantasy"
        _add_ground_plane(scene, art_profile=art_prof)
        spec = create_from_template(
            "rural_timber",
            name="Progression Cottage",
            building_id="progression-cottage",
            overrides={
                "identity": {"art_direction": art_prof},
                "dimensions": {"width": 8.0, "length": 6.2, "floor_count": 2},
                "architecture": {"footprint": "l_shaped", "roof_type": "gable"},
            },
        )
        forge = ArchitectureForge(scene)
        forge.generate(spec, quality=q_tier)
        if not use_stylized_mats:
            for mat in forge.materials.values():
                mat.use_nodes = False
        if add_modular and have_quaternius:
            mod_col = bpy.data.collections.new("ModularExtras")
            scene.collection.children.link(mod_col)
            snap_modular_piece(mod_col, barrel_path, "PorchBarrel", (2.2, -3.7, 0.0), rotation_deg=20, art_profile=art_prof if use_stylized_mats else None)
            snap_modular_piece(mod_col, tree_path, "YardOak", (-6.2, -2.5, 0.0), rotation_deg=35, art_profile=art_prof if use_stylized_mats else None)

        render_tier = "cinematic" if q_tier == "cinematic" else "preview"
        png = forge.setup_preview_studio(output_image=out / f"{label}.png", tier=render_tier, camera_pos=(11.5, -13.2, 5.2), lighting_mode=light_mode)
        rendered.append((label, png))

    # Stitch 5-panel horizontal strip at uniform thumbnail height
    tw, th = 384, 216
    strip = Image.new("RGB", (tw * len(rendered), th + 32), "#16171c")
    draw = ImageDraw.Draw(strip)
    for idx, (label, png) in enumerate(rendered):
        with Image.open(png) as im:
            strip.paste(im.resize((tw, th), Image.Resampling.BILINEAR), (idx * tw, 0))
        draw.text((idx * tw + 10, th + 8), label.replace("_", " ").upper(), fill="#f0f0f5")
    comp_path = out / "quality-progression.png"
    strip.save(comp_path)
    return {"stages": [str(p) for _, p in rendered], "comparison": str(comp_path)}


def run_all_benchmarks(output_root="build/forge-benchmarks"):
    t0 = time.perf_counter()
    out = Path(output_root).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "demo_59": demo_59_workflow(out / "demo_59"),
        "demo_60": demo_60_multiple_styles(out / "demo_60"),
        "demo_61": demo_61_terrain_and_interior(out / "demo_61"),
        "demo_62": demo_62_quality_comparison(out / "demo_62"),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }
    (out / "benchmark-report.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    res = run_all_benchmarks()
    print("Architecture Forge benchmarks complete in", res["elapsed_seconds"], "s")
