"""Multi-production validation suite across 6 distinct Blender scenes and Art Direction Profiles."""
import argparse
import json
from math import radians
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw

from engine.spec import asset_record
from geometry.character import import_character
from geometry.importers import load_objects
from materials.cel import shade
from production.assets import prepare
from studio.art_direction import resolve_profile
from studio.graphics_engine import (
    cached_render,
    capture_resource_snapshot,
    configure_render_engine,
    detect_graphics_capabilities,
)
from studio.inspector import inspect_stage
from studio.lighting_director import LightingDirector
from studio.material_studio import (
    apply_profile_to_scene_materials,
    create_material,
)
from studio.post_process import apply_post_processing
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


def _reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def _add_camera(scene, name, location, aim, lens=40.0, fstop=5.6):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.dof.use_dof = True
    data.dof.aperture_fstop = fstop
    data.dof.focus_distance = (Vector(aim) - Vector(location)).length
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(aim) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    return obj


def _add_mesh_primitive(scene, name, kind, location, scale=(1, 1, 1), rotation=(0, 0, 0), material=None, subject_kind=None, practical=False):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if kind == "plane":
        bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1.0)
    elif kind == "cube":
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=2, affect="EDGES")
    elif kind == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=0.5)
    elif kind == "cylinder":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.5, radius2=0.5, depth=1.0)
    elif kind == "cone":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.55, radius2=0.1, depth=1.2)
    bm.to_mesh(mesh)
    bm.free()
    if kind in ("sphere", "cylinder"):
        for p in mesh.polygons:
            p.use_smooth = True
    if material is not None:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.scale = scale
    obj.rotation_euler = tuple(radians(a) for a in rotation)
    if subject_kind:
        obj["atelier_subject"] = True
        obj["atelier_subject_kind"] = subject_kind
    if practical:
        obj["atelier_practical"] = True
    return obj


def _import_quaternius(scene, root, rel_path, name, location, rotation_deg=0.0, scale=1.0, texture_index=None):
    path = (root / rel_path).resolve()
    if not path.is_file():
        raise ValueError(f"Missing Quaternius asset: {rel_path}")
    anchor = bpy.data.objects.new(name, None)
    scene.collection.objects.link(anchor)
    anchor.location = location
    anchor.rotation_euler.z = radians(rotation_deg)
    anchor.scale = (scale, scale, scale)
    anchor["atelier_asset"] = True
    for obj in load_objects(path):
        if obj.parent is None:
            obj.parent = anchor
        if obj.type == "MESH":
            for poly in obj.data.polygons:
                poly.use_smooth = True
    if texture_index:
        relink = relink_images(texture_index, extra_dirs=(path.parent, path.parent.parent / "Textures"))
        if relink["missing"]:
            raise ValueError(f"Unresolved textures in {rel_path}: {relink['missing']}")
    return anchor


def _save_and_render(scene, profile, tier, out_dir, name, cache_dir=None):
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    blend_path = out_dir / f"{name}.blend"
    png_path = out_dir / f"{name}.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    if cache_dir is not None:
        render_info = cached_render(scene, png_path, profile, tier=tier, cache_dir=cache_dir)
    else:
        scene.render.filepath = str(png_path)
        bpy.ops.render.render(write_still=True)
        render_info = {"cache_hit": False, "path": str(png_path)}
    report = inspect_stage(scene, [png_path], quality=tier, profile=profile)
    (out_dir / f"{name}-inspection.json").write_text(json.dumps(report, indent=2))
    return {"blend": str(blend_path), "render": str(png_path), "inspection": report, "render_info": render_info}


def scene_01_anime_environment(root, tex_idx, out_dir, tier="preview", cache_dir=None):
    """Scene 1: Detailed anime character integrated into a stylized Quaternius environment."""
    scene = _reset_scene()
    profile = resolve_profile("productions/roses/art_direction.json")
    configure_render_engine(scene, profile, tier=tier)

    ground_mat = create_material("VillageGround", "stone", (0.28, 0.36, 0.19, 1.0), profile)
    path_mat = create_material("CobblePath", "stone", (0.48, 0.38, 0.27, 1.0), profile)
    _add_mesh_primitive(scene, "MeadowGround", "plane", (0, 0, 0), scale=(30, 30, 1), material=ground_mat)
    _add_mesh_primitive(scene, "StonePath", "cube", (0, 0, 0.02), scale=(3.4, 16.0, 0.06), material=path_mat)

    _import_quaternius(scene, root, "Medieval Village MegaKit[Standard]/Medieval Village MegaKit[Standard]/FBX/Wall_Plaster_Window_Wide_Round.fbx", "CottageWall", (-3.8, 1.5, 0), 90, 1.0, tex_idx)
    _import_quaternius(scene, root, "Medieval Village MegaKit[Standard]/Medieval Village MegaKit[Standard]/FBX/Wall_Plaster_Door_RoundInset.fbx", "CottageDoor", (-3.8, -1.5, 0), 90, 1.0, tex_idx)
    _import_quaternius(scene, root, "Stylized Nature MegaKit[Standard]/FBX/CommonTree_2.fbx", "OakLeft", (-4.8, 5.2, 0), 35, 1.15, tex_idx)
    _import_quaternius(scene, root, "Stylized Nature MegaKit[Standard]/FBX/Bush_Common_Flowers.fbx", "FloweringBush", (-2.2, -2.5, 0), 25, 0.9, tex_idx)
    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel_Apples.fbx", "AppleBarrel", (-2.5, 0.4, 0), 18, 1.0, tex_idx)

    apply_profile_to_scene_materials(profile, quality=tier)

    # Production character (hair-study)
    record = asset_record("hair-study")
    height, bottom, anchor, roles = import_character(prepare(record), record)
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and obj.get("atelier_id") == record["id"])
    rig.location = (0.2, -0.4, -bottom)
    rig.rotation_euler.z = radians(20 - record["front_degrees"])
    rig["role"] = "production character"
    bpy.context.view_layer.update()
    anchor = rig.matrix_world @ rig.pose.bones[record["head"]].head

    style_cfg = json.loads((Path("styles/ink.json")).read_text(encoding="utf-8"))
    light_cfg = {"direction": [0.7, -0.5, 0.55], "tint": [1.0, 0.96, 0.91]}
    for mat, role in roles.items():
        mat["atelier_skip_stylize"] = True
        mat["atelier_character_material"] = True
        shade(mat, role, style_cfg, "three-tone", light_cfg, anchor, height, 20)

    cam = _add_camera(scene, "HeroCam", (2.6, -5.8, 1.7), (-0.4, 0.2, 1.15), lens=42, fstop=4.0)
    LightingDirector(scene).build_rig("AnimeExterior", mode="exterior_golden_hour", profile=profile, camera=cam)
    apply_post_processing(scene, profile, camera=cam)
    return _save_and_render(scene, profile, tier, out_dir, "scene_01_anime_environment", cache_dir=cache_dir)


def scene_02_realistic_pbr(out_dir, tier="preview", use_cycles=False, cache_dir=None):
    """Scene 2: Realistic / semi-realistic PBR material showcase (metal, stone, wood, glass, leather, water)."""
    scene = _reset_scene()
    overrides = {"engine": "CYCLES"} if use_cycles else None
    profile = resolve_profile("realistic_pbr", overrides=overrides)
    configure_render_engine(scene, profile, tier=tier)

    stone_mat = create_material("CarvedStone", "stone", (0.36, 0.35, 0.34, 1.0), profile)
    wood_mat = create_material("OiledOakWood", "wood", (0.26, 0.14, 0.07, 1.0), profile)
    metal_mat = create_material("BrushedBronzeMetal", "metal", (0.76, 0.54, 0.28, 1.0), profile)
    leather_mat = create_material("StitchedLeather", "leather", (0.24, 0.11, 0.06, 1.0), profile)
    glass_mat = create_material("ClearGlass", "glass", (0.85, 0.94, 0.98, 1.0), profile)
    water_mat = create_material("PoolWater", "water", (0.12, 0.32, 0.38, 1.0), profile)

    _add_mesh_primitive(scene, "StoneFloor", "plane", (0, 0, 0), scale=(12, 12, 1), material=stone_mat)
    _add_mesh_primitive(scene, "WoodPlinth", "cube", (0, 0, 0.22), scale=(4.4, 2.0, 0.44), material=wood_mat)
    _add_mesh_primitive(scene, "BronzeSphere", "sphere", (-1.35, 0, 0.95), scale=(1.0, 1.0, 1.0), material=metal_mat, subject_kind="material_specimen")
    _add_mesh_primitive(scene, "LeatherBlock", "cube", (0.0, 0.1, 0.80), scale=(0.82, 0.82, 0.72), rotation=(0, 0, 22), material=leather_mat)
    _add_mesh_primitive(scene, "GlassCylinder", "cylinder", (1.35, -0.1, 0.96), scale=(0.75, 0.75, 1.05), material=glass_mat)
    _add_mesh_primitive(scene, "WaterBasin", "plane", (0, -1.65, 0.03), scale=(2.2, 0.9, 1.0), material=water_mat)

    cam = _add_camera(scene, "MaterialCam", (0.15, -5.2, 2.05), (0.0, -0.2, 0.75), lens=48, fstop=5.6)
    LightingDirector(scene).build_rig("PBRStudio", mode="studio_subject", profile=profile, camera=cam)
    apply_post_processing(scene, profile, camera=cam)
    return _save_and_render(scene, profile, tier, out_dir, "scene_02_realistic_pbr", cache_dir=cache_dir)


def scene_03_exterior_lighting(root, tex_idx, out_dir, tier="preview"):
    """Scene 3: Same exterior courtyard rendered across Daylight, Golden Hour, and Moonlit Night."""
    scene = _reset_scene()
    profile = resolve_profile("stylized_fantasy")
    configure_render_engine(scene, profile, tier=tier)

    ground_mat = create_material("CourtyardGrass", "vegetation", (0.24, 0.34, 0.16, 1.0), profile)
    road_mat = create_material("CourtyardDirt", "stone", (0.45, 0.36, 0.25, 1.0), profile)
    _add_mesh_primitive(scene, "CourtyardGround", "plane", (0, 0, 0), scale=(24, 24, 1), material=ground_mat)
    _add_mesh_primitive(scene, "CourtyardPath", "cube", (0, 0, 0.02), scale=(3.6, 14.0, 0.05), material=road_mat)

    _import_quaternius(scene, root, "Medieval Village MegaKit[Standard]/Medieval Village MegaKit[Standard]/FBX/Wall_Plaster_Window_Wide_Round.fbx", "CourtyardWall", (-3.2, 0.5, 0), 90, 1.0, tex_idx)
    _import_quaternius(scene, root, "Stylized Nature MegaKit[Standard]/FBX/CommonTree_3.fbx", "CourtyardTree", (3.8, 3.0, 0), 40, 1.15, tex_idx)
    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel.fbx", "CourtyardBarrel", (-1.9, -1.2, 0), 15, 1.0, tex_idx)

    apply_profile_to_scene_materials(profile, quality=tier)
    cam = _add_camera(scene, "ExteriorCam", (1.8, -7.2, 2.2), (-0.4, 0.6, 1.3), lens=36, fstop=5.6)
    apply_post_processing(scene, profile, camera=cam)

    director = LightingDirector(scene)
    renders = {}
    for mode in ("exterior_daylight", "exterior_golden_hour", "exterior_moonlit"):
        director.build_rig(f"Rig_{mode}", mode=mode, profile=profile, camera=cam)
        res = _save_and_render(scene, profile, tier, out_dir, f"scene_03_{mode}")
        renders[mode] = res

    comp = director.compare_before_after(out_dir, "exterior_daylight", "exterior_moonlit", profile=profile, camera=cam)
    renders["comparison"] = comp
    return renders


def scene_04_interior_practicals(root, tex_idx, out_dir, tier="preview", cache_dir=None):
    """Scene 4: Interior room with practical warm lantern light sources and Quaternius props."""
    scene = _reset_scene()
    profile = resolve_profile("stylized_fantasy")
    configure_render_engine(scene, profile, tier=tier)

    floor_mat = create_material("TimberFloor", "wood", (0.24, 0.14, 0.08, 1.0), profile)
    wall_mat = create_material("InteriorPlaster", "stone", (0.58, 0.50, 0.40, 1.0), profile)
    lantern_mat = create_material("LanternFlame", "emissive", (1.0, 0.68, 0.25, 1.0), profile, overrides={"emission": 6.5})

    _add_mesh_primitive(scene, "RoomFloor", "cube", (0, 0, -0.05), scale=(7.0, 7.0, 0.1), material=floor_mat)
    _add_mesh_primitive(scene, "RoomBackWall", "cube", (0, 3.4, 1.8), scale=(7.0, 0.2, 3.6), material=wall_mat)
    _add_mesh_primitive(scene, "RoomLeftWall", "cube", (-3.4, 0, 1.8), scale=(0.2, 7.0, 3.6), material=wall_mat)
    _add_mesh_primitive(scene, "RoomCeiling", "cube", (0, 0, 3.65), scale=(7.0, 7.0, 0.1), material=wall_mat)

    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Bench.fbx", "TavernBench", (-1.1, 1.8, 0), 15, 1.1, tex_idx)
    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel_Apples.fbx", "TavernBarrel", (1.6, 2.2, 0), -25, 1.05, tex_idx)
    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Banner_1.fbx", "WallBanner", (0.4, 3.05, 0), 0, 1.0, tex_idx)

    # Practical warm candle/lantern cores
    _add_mesh_primitive(scene, "PracticalLanternLeft", "sphere", (-2.1, 2.1, 1.35), scale=(0.22, 0.22, 0.26), material=lantern_mat, practical=True)
    _add_mesh_primitive(scene, "PracticalLanternRight", "sphere", (1.6, 2.2, 1.15), scale=(0.20, 0.20, 0.24), material=lantern_mat, practical=True)

    apply_profile_to_scene_materials(profile, quality=tier)
    cam = _add_camera(scene, "InteriorCam", (1.8, -2.6, 1.65), (-0.2, 2.0, 1.1), lens=32, fstop=4.0)
    LightingDirector(scene).build_rig("InteriorRig", mode="interior_practical", profile=profile, camera=cam)
    apply_post_processing(scene, profile, camera=cam)
    return _save_and_render(scene, profile, tier, out_dir, "scene_04_interior_practicals", cache_dir=cache_dir)


def scene_05_non_humanoid(out_dir, tier="preview", cache_dir=None):
    """Scene 5: Non-humanoid armored construct/vehicle subject with model-aware studio lighting."""
    scene = _reset_scene()
    profile = resolve_profile("scifi_modern")
    configure_render_engine(scene, profile, tier=tier)

    deck_mat = create_material("HangarDeckStone", "stone", (0.14, 0.16, 0.20, 1.0), profile)
    hull_mat = create_material("TitaniumHullMetal", "metal", (0.58, 0.64, 0.72, 1.0), profile)
    trim_mat = create_material("DarkAlloyMetal", "metal", (0.18, 0.20, 0.25, 1.0), profile)
    canopy_mat = create_material("CockpitGlass", "glass", (0.18, 0.58, 0.85, 1.0), profile)
    core_mat = create_material("ReactorCoreEmissive", "emissive", (0.22, 0.78, 1.0, 1.0), profile, overrides={"emission": 5.0})

    _add_mesh_primitive(scene, "HangarFloor", "plane", (0, 0, 0), scale=(18, 18, 1), material=deck_mat)
    # Non-humanoid Hover-Sentinel Construct
    _add_mesh_primitive(scene, "SentinelChassis", "cube", (0, 0, 1.05), scale=(2.2, 3.1, 0.72), material=hull_mat, subject_kind="non_humanoid_vehicle")
    _add_mesh_primitive(scene, "SentinelWingLeft", "cone", (-1.55, 0.1, 1.1), scale=(1.1, 1.7, 0.4), rotation=(0, 82, 0), material=trim_mat, subject_kind="non_humanoid_vehicle")
    _add_mesh_primitive(scene, "SentinelWingRight", "cone", (1.55, 0.1, 1.1), scale=(1.1, 1.7, 0.4), rotation=(0, -82, 0), material=trim_mat, subject_kind="non_humanoid_vehicle")
    _add_mesh_primitive(scene, "SentinelCanopy", "sphere", (0, -0.65, 1.38), scale=(0.95, 1.45, 0.65), material=canopy_mat, subject_kind="non_humanoid_vehicle")
    _add_mesh_primitive(scene, "SentinelCore", "sphere", (0, -1.52, 1.02), scale=(0.45, 0.32, 0.45), material=core_mat, practical=True)

    cam = _add_camera(scene, "ConstructCam", (3.2, -5.2, 2.1), (0, 0, 1.05), lens=42, fstop=5.6)
    rig_meta = LightingDirector(scene).build_rig("SentinelRig", mode="studio_subject", profile=profile, camera=cam)
    apply_post_processing(scene, profile, camera=cam)
    res = _save_and_render(scene, profile, tier, out_dir, "scene_05_non_humanoid", cache_dir=cache_dir)
    res["lighting_analysis"] = rig_meta["analysis"]
    return res


def scene_06_combined_and_profile_isolation(root, tex_idx, out_dir, tier="preview"):
    """Scene 6: Combined Quaternius + procedural assets rendered under two distinct Art Direction Profiles."""
    scene = _reset_scene()
    base_profile = resolve_profile("stylized_fantasy")
    configure_render_engine(scene, base_profile, tier=tier)

    # Combined scene: Quaternius assets + custom procedural crystal shrine & stone fountain
    ground_mat = create_material("ShrineMeadow", "vegetation", (0.24, 0.34, 0.18, 1.0), base_profile)
    shrine_stone = create_material("ShrinePedestalStone", "stone", (0.52, 0.49, 0.45, 1.0), base_profile)
    crystal_mat = create_material("ArcaneCrystalGlass", "glass", (0.38, 0.72, 0.96, 1.0), base_profile)
    water_mat = create_material("ShrineWater", "water", (0.14, 0.38, 0.46, 1.0), base_profile)

    _add_mesh_primitive(scene, "Meadow", "plane", (0, 0, 0), scale=(22, 22, 1), material=ground_mat)
    _add_mesh_primitive(scene, "CustomFountainBase", "cylinder", (0.2, 0.2, 0.28), scale=(2.2, 2.2, 0.56), material=shrine_stone)
    _add_mesh_primitive(scene, "CustomFountainWater", "cylinder", (0.2, 0.2, 0.50), scale=(1.9, 1.9, 0.12), material=water_mat)
    _add_mesh_primitive(scene, "CustomCrystalSpire", "cone", (0.2, 0.2, 1.35), scale=(0.55, 0.55, 1.45), material=crystal_mat, subject_kind="combined_landmark")

    _import_quaternius(scene, root, "Medieval Village MegaKit[Standard]/Medieval Village MegaKit[Standard]/FBX/Wall_Plaster_Door_RoundInset.fbx", "ShrineWall", (-3.2, 2.2, 0), 75, 1.0, tex_idx)
    _import_quaternius(scene, root, "Stylized Nature MegaKit[Standard]/FBX/Bush_Common_Flowers.fbx", "ShrineFlowers", (-1.5, -1.3, 0), 30, 0.85, tex_idx)
    _import_quaternius(scene, root, "Fantasy Props MegaKit[Standard]/Exports/FBX/Barrel.fbx", "ShrineBarrel", (2.1, -0.8, 0), 20, 1.0, tex_idx)

    cam = _add_camera(scene, "CombinedCam", (2.2, -5.8, 2.15), (-0.3, 0.4, 1.0), lens=38, fstop=5.6)

    outputs = {}
    for prof_name, mode in (("stylized_fantasy", "exterior_daylight"), ("dramatic_noir", "exterior_moonlit")):
        prof = resolve_profile(prof_name)
        configure_render_engine(scene, prof, tier=tier)
        apply_profile_to_scene_materials(prof, quality=tier)
        LightingDirector(scene).build_rig(f"Combined_{prof_name}", mode=mode, profile=prof, camera=cam)
        apply_post_processing(scene, prof, camera=cam)
        outputs[prof_name] = _save_and_render(scene, prof, tier, out_dir, f"scene_06_{prof_name}")

    # Side-by-side comparison proving distinct visual identities from identical source assets
    comp_path = Path(out_dir) / "scene_06_profile_isolation.png"
    with Image.open(outputs["stylized_fantasy"]["render"]) as im_a, Image.open(outputs["dramatic_noir"]["render"]) as im_b:
        w, h = im_a.size
        comp = Image.new("RGB", (w * 2 + 12, h + 38), "#18181d")
        comp.paste(im_a, (0, 38))
        comp.paste(im_b, (w + 12, 38))
        draw = ImageDraw.Draw(comp)
        draw.text((12, 10), "PROFILE 1: stylized_fantasy (Daylight)", fill="#d8ecd0")
        draw.text((w + 24, 10), "PROFILE 2: dramatic_noir (Moonlit)", fill="#b8cde8")
        comp.save(comp_path)
    outputs["profile_comparison"] = str(comp_path)
    return outputs


def run_all(output_root="build/engine-validation", tier="preview", use_cycles_for_pbr=False):
    root = resolve_asset_root()
    tex_idx = build_texture_index(root)
    out = Path(output_root).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = out / ".render_cache"

    caps = detect_graphics_capabilities()
    summary = {
        "capabilities": caps,
        "tier": tier,
        "scenes": {},
    }

    summary["scenes"]["scene_01"] = scene_01_anime_environment(root, tex_idx, out / "scene_01", tier=tier, cache_dir=cache_dir)
    summary["scenes"]["scene_02"] = scene_02_realistic_pbr(out / "scene_02", tier=tier, use_cycles=use_cycles_for_pbr, cache_dir=cache_dir)
    summary["scenes"]["scene_03"] = scene_03_exterior_lighting(root, tex_idx, out / "scene_03", tier=tier)
    summary["scenes"]["scene_04"] = scene_04_interior_practicals(root, tex_idx, out / "scene_04", tier=tier, cache_dir=cache_dir)
    summary["scenes"]["scene_05"] = scene_05_non_humanoid(out / "scene_05", tier=tier, cache_dir=cache_dir)
    summary["scenes"]["scene_06"] = scene_06_combined_and_profile_isolation(root, tex_idx, out / "scene_06", tier=tier)
    summary["resources"] = capture_resource_snapshot()

    (out / "validation-summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="build/engine-validation")
    parser.add_argument("--tier", choices=("viewport", "preview", "cinematic"), default="preview")
    parser.add_argument("--cycles-pbr", action="store_true")
    args = parser.parse_args()
    res = run_all(output_root=args.output, tier=args.tier, use_cycles_for_pbr=args.cycles_pbr)
    print("Validation complete:", args.output)
    for key, val in res["scenes"].items():
        if "inspection" in val:
            print(f"  {key}: passed={val['inspection']['passed']} defects={len(val['inspection']['blocking_defects'])}")
        else:
            for sub_k, sub_v in val.items():
                if isinstance(sub_v, dict) and "inspection" in sub_v:
                    print(f"  {key}/{sub_k}: passed={sub_v['inspection']['passed']} defects={len(sub_v['inspection']['blocking_defects'])}")
