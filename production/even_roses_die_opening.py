"""Even Roses Die — Official Opening Cinematic (The City of Radawn, 75.0s / 1,800 frames @ 24fps, 1920x1080)."""
import argparse
import json
from math import atan2, cos, pi, radians, sin
from pathlib import Path
from random import Random
import subprocess
import time

import bpy
import bmesh
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

from forge.modular_kitbash import (
    ModularKitLibrary,
    place_modular_palace_complex,
    place_modular_townhouse,
)
from studio.art_direction import resolve_profile
from studio.character_importer import (
    add_dialogue_head_acting,
    animate_path_displacement,
    import_rigged_glb,
    spawn_crowd_variant,
)
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.material_studio import create_material
from studio.pbr_library import build_pbr_material
from terrain.engine import TerrainForge
from terrain.spec import TerrainSpec


ASSET_ROOT = Path(r"C:\Users\trey2\Desktop\Even Roses Die")
CHAR_ASSETS_DIR = (ASSET_ROOT / "Character_Assets" if (ASSET_ROOT / "Character_Assets").is_dir() else ASSET_ROOT / "Meshy_Assets")
AUDIO_MASTER = Path(r"C:\Users\trey2\Atelier\build\even-roses-die\audio\opening_master.wav")
DIALOGUE_MANIFEST = ASSET_ROOT / "Audio" / "Dialogue" / "voice_casting.json"

SHOT_DEFS = [
    {"id": 1, "name": "Shot01_The_Kingdom_Awakens", "start_f": 1, "end_f": 120},
    {"id": 2, "name": "Shot02_The_Magnificent_City", "start_f": 121, "end_f": 317},
    {"id": 3, "name": "Shot03_Civilization_in_Motion", "start_f": 318, "end_f": 456},
    {"id": 4, "name": "Shot04_The_Privileged", "start_f": 457, "end_f": 612},
    {"id": 5, "name": "Shot05_Between_Two_Worlds", "start_f": 613, "end_f": 732},
    {"id": 6, "name": "Shot06_The_Cost_of_Prosperity", "start_f": 733, "end_f": 1056},
    {"id": 7, "name": "Shot07_The_Young_Boy", "start_f": 1057, "end_f": 1272},
    {"id": 8, "name": "Shot08_The_Rose", "start_f": 1273, "end_f": 1560},
    {"id": 9, "name": "Shot09_Even_Roses_Die", "start_f": 1561, "end_f": 1728},
    {"id": 10, "name": "Shot10_Official_Title_Reveal", "start_f": 1729, "end_f": 1800},
]


def _col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def _set_recursive_visibility(root_obj, schedule):
    """Keyframe hide_render & hide_viewport recursively on root and ALL descendant meshes with CONSTANT interpolation."""
    if not root_obj:
        return
    targets = [root_obj] + list(root_obj.children_recursive)
    const_frames = tuple(fr for fr, _ in schedule)
    for obj in targets:
        for fr, visible in schedule:
            obj.hide_render = not visible
            obj.hide_viewport = not visible
            obj.keyframe_insert("hide_render", frame=fr)
            obj.keyframe_insert("hide_viewport", frame=fr)
        _set_interp(obj, "hide_render", constant_frames=const_frames)
        _set_interp(obj, "hide_viewport", constant_frames=const_frames)


def _set_interp(obj, data_path, mode="AUTO_CLAMPED", linear=False, constant_frames=()):
    if not obj or not obj.animation_data or not obj.animation_data.action:
        return
    cset = set(constant_frames)
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                fr = int(round(kp.co.x))
                if fr in cset:
                    kp.interpolation = "CONSTANT"
                elif linear:
                    kp.interpolation = "LINEAR"
                else:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = mode
                    kp.handle_right_type = mode


def render_title_plate(out_path):
    """Render an ultra-crisp Garamond serif dark obsidian Title Plate with subtle crimson rose line symbolism."""
    w, h = 3840, 2160
    im = Image.new("RGB", (w, h), (10, 9, 12))
    dr = ImageDraw.Draw(im)

    # Subtle obsidian vignette wash
    for r_step in range(18):
        frac = r_step / 18.0
        col = (int(18 - 8 * frac), int(11 - 3 * frac), int(14 - 3 * frac))
        inset_x, inset_y = int(w * 0.14 * frac), int(h * 0.14 * frac)
        dr.ellipse([inset_x, inset_y, w - inset_x, h - inset_y], fill=col) if r_step == 0 else None

    # Minimalist restrained crimson botanical rose emblem centered cleanly above title
    cx, cy = w // 2, int(h * 0.355)
    crimson = (168, 30, 48)
    crimson_soft = (128, 22, 38)
    leaf_green = (54, 82, 58)
    gold_hair = (178, 146, 98)
    dr.line([(cx, cy + 44), (cx, cy + 185)], fill=leaf_green, width=5)
    dr.polygon([(cx, cy + 114), (cx - 64, cy + 90), (cx - 26, cy + 130)], outline=leaf_green, width=4)
    dr.polygon([(cx, cy + 136), (cx + 64, cy + 112), (cx + 26, cy + 152)], outline=leaf_green, width=4)
    # Calyx cup
    dr.arc([cx - 34, cy + 20, cx + 34, cy + 56], start=10, end=170, fill=leaf_green, width=4)
    # Symmetrical overlapping calligraphic rose petals
    dr.arc([cx - 56, cy - 44, cx + 56, cy + 42], start=195, end=345, fill=crimson_soft, width=4)
    dr.arc([cx - 46, cy - 38, cx + 46, cy + 38], start=15, end=165, fill=crimson, width=5)
    dr.arc([cx - 36, cy - 42, cx + 22, cy + 22], start=140, end=330, fill=crimson, width=4)
    dr.arc([cx - 22, cy - 42, cx + 36, cy + 22], start=210, end=40, fill=crimson, width=4)
    dr.ellipse([cx - 14, cy - 26, cx + 14, cy + 2], outline=crimson, width=4)
    dr.arc([cx - 7, cy - 19, cx + 7, cy - 5], start=40, end=310, fill=crimson, width=3)

    # Garamond Serif Typography
    font_title_p = Path(r"C:\Windows\Fonts\GARA.TTF")
    font_sub_p = Path(r"C:\Windows\Fonts\GARAIT.TTF")
    f_title = ImageFont.truetype(str(font_title_p), 164) if font_title_p.is_file() else ImageFont.load_default()
    f_sub = ImageFont.truetype(str(font_sub_p), 72) if font_sub_p.is_file() else ImageFont.load_default()

    # Manual wide tracking for editorial theatrical grace
    title_str = "E V E N   R O S E S   D I E"
    bbox = dr.textbbox((0, 0), title_str, font=f_title)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (w - tw) // 2, int(h * 0.50)
    dr.text((tx, ty), title_str, fill=(238, 229, 214), font=f_title)

    # Restrained thin horizontal rule
    rule_y = ty + th + 68
    dr.line([(cx - 480, rule_y), (cx - 44, rule_y)], fill=gold_hair, width=2)
    dr.ellipse([cx - 6, rule_y - 6, cx + 6, rule_y + 6], fill=crimson)
    dr.line([(cx + 44, rule_y), (cx + 480, rule_y)], fill=gold_hair, width=2)

    sub_str = "A Revolutionary Animatic"
    sb = dr.textbbox((0, 0), sub_str, font=f_sub)
    sw = sb[2] - sb[0]
    dr.text(((w - sw) // 2, rule_y + 52), sub_str, fill=(192, 182, 174), font=f_sub)

    out = im.resize((1920, 1080), Image.Resampling.LANCZOS)
    p = Path(out_path).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(str(p))
    return p


def _build_hanging_clothesline(col, p0, p1, profile=None):
    """Build a weathered hemp line with subtle wind-swaying cloth sheets hanging across lower-district windows."""
    v0, v1 = Vector(p0), Vector(p1)
    mid = 0.5 * (v0 + v1) - Vector((0, 0, 0.22))
    bm_rope = bmesh.new()
    segs = 8
    pts = []
    for i in range(segs + 1):
        t = i / segs
        p = v0.lerp(v1, t)
        p.z -= 0.24 * sin(t * pi)
        pts.append(p)
    for i in range(segs):
        a, b = pts[i], pts[i + 1]
        d = (b - a).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized() * 0.014
        va = bm_rope.verts.new(a - s)
        vb = bm_rope.verts.new(a + s)
        vc = bm_rope.verts.new(b + s)
        vd = bm_rope.verts.new(b - s)
        bm_rope.faces.new((va, vb, vc, vd))
    m_rope = bpy.data.meshes.new("LaundryRope")
    bm_rope.to_mesh(m_rope)
    bm_rope.free()
    ro = bpy.data.objects.new("LaundryRope", m_rope)
    col.objects.link(ro)
    ro.data.materials.append(build_pbr_material("Aged_Leather", variant="cinematic_anime", profile=profile))

    cloth_colors = ((0.64, 0.62, 0.58, 1.0), (0.50, 0.52, 0.58, 1.0), (0.68, 0.58, 0.48, 1.0))
    for k, frac in enumerate((0.28, 0.52, 0.74)):
        top_p = v0.lerp(v1, frac)
        top_p.z -= 0.24 * sin(frac * pi)
        w_cloth, h_cloth = 0.42 + 0.08 * (k % 2), 0.58 + 0.14 * ((k + 1) % 2)
        bm = bmesh.new()
        tang = (v1 - v0).normalized()
        v1a = bm.verts.new((-w_cloth * 0.5, 0, 0))
        v1b = bm.verts.new((w_cloth * 0.5, 0, 0))
        v2b = bm.verts.new((w_cloth * 0.46, 0.06, -h_cloth))
        v2a = bm.verts.new((-w_cloth * 0.46, 0.06, -h_cloth))
        bm.faces.new((v1a, v1b, v2b, v2a))
        me = bpy.data.meshes.new(f"Garment_{k}")
        bm.to_mesh(me)
        bm.free()
        go = bpy.data.objects.new(f"HangingCloth_{k}_{p0[0]:.0f}", me)
        col.objects.link(go)
        go.location = top_p
        go.rotation_euler.z = atan2(tang.y, tang.x)
        go.data.materials.append(create_material(f"LaundryCloth_{k}", "cloth", cloth_colors[k], profile))
        for fr in range(600, 1280, 16):
            go.rotation_euler.x = radians(4.5 * sin(fr * 0.11 + k * 1.4))
            go.keyframe_insert("rotation_euler", frame=fr)


def _build_soaring_birds(col, center_xyz, count=10, frame_end=1800, profile=None):
    mat = create_material("RadawnBird_Plumage", "cloth", (0.14, 0.16, 0.20, 1.0), profile)
    rng = Random(515)
    for i in range(count):
        anc = bpy.data.objects.new(f"SoaringBird_{i:02d}", None)
        col.objects.link(anc)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= 0.16
            v.co.y *= 0.44
            v.co.z *= 0.10
        me = bpy.data.meshes.new(f"BirdBody_{i}")
        bm.to_mesh(me)
        bm.free()
        bo = bpy.data.objects.new(f"BirdBody_{i}", me)
        col.objects.link(bo)
        bo.data.materials.append(mat)
        bo.parent = anc

        wings = []
        for sgn, wn in ((-1, "L"), (1, "R")):
            bw = bmesh.new()
            bmesh.ops.create_cube(bw, size=1.0)
            for v in bw.verts:
                v.co.x = v.co.x * 0.52 + sgn * 0.26
                v.co.y *= 0.24
                v.co.z *= 0.025
            mw = bpy.data.meshes.new(f"BirdW_{i}_{wn}")
            bw.to_mesh(mw)
            bw.free()
            wo = bpy.data.objects.new(f"BirdW_{i}_{wn}", mw)
            col.objects.link(wo)
            wo.data.materials.append(mat)
            wo.parent = anc
            wings.append((sgn, wo))

        rad = rng.uniform(14.0, 42.0)
        alt = center_xyz[2] + rng.uniform(-3.0, 9.0)
        p0 = rng.uniform(0.0, 2 * pi)
        spd = rng.uniform(0.28, 0.52)
        for fr in range(1, frame_end + 1, 12):
            t = (fr - 1) / 24.0
            ang = p0 + t * spd
            anc.location = (center_xyz[0] + rad * cos(ang), center_xyz[1] + rad * sin(ang) * 0.72, alt + 1.1 * sin(t * 0.9 + p0))
            anc.rotation_euler.z = ang + pi * 0.5
            anc.keyframe_insert("location", frame=fr)
            anc.keyframe_insert("rotation_euler", frame=fr)
            flap = sin(t * 8.0 + p0 * 3.0) * radians(26.0)
            for sgn, wo in wings:
                wo.rotation_euler.y = sgn * flap
                wo.keyframe_insert("rotation_euler", frame=fr)


def _create_detached_petal(col, pos_start, pos_end, profile=None):
    """Build a curved velvety crimson rose petal sitting on the rose rim, separating at f=1630 and touching stone at f=1718."""
    bm = bmesh.new()
    rows, cols = 6, 6
    grid = []
    for r in range(rows):
        v_row = []
        vr = r / (rows - 1)
        w = 0.024 * sin(vr * pi) ** 0.75 + 0.004
        for c in range(cols):
            uc = (c / (cols - 1)) - 0.5
            x = uc * 2.0 * w
            y = vr * 0.042
            z = 0.006 * sin(vr * pi) + 0.005 * (uc * 2.0) ** 2
            v_row.append(bm.verts.new((x, y, z)))
        grid.append(v_row)
    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    me = bpy.data.meshes.new("HeroDetachedPetal")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    petal = bpy.data.objects.new("HeroDetachedPetal", me)
    col.objects.link(petal)

    mat = create_material("HeroCrimsonPetal_Velvet", "cloth", (0.56, 0.03, 0.07, 1.0), profile)
    if mat.use_nodes and mat.node_tree:
        pbr = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if pbr:
            pbr.inputs["Roughness"].default_value = 0.42
            if "Sheen Weight" in pbr.inputs:
                pbr.inputs["Sheen Weight"].default_value = 0.65
    petal.data.materials.append(mat)

    # Stay nestled on rose blossom until f=1629, then spiral smoothly downward to touch stone EXACTLY at f=1718
    petal.location = pos_start
    petal.rotation_euler = (radians(-25.0), radians(14.0), radians(32.0))
    petal.keyframe_insert("location", frame=1561)
    petal.keyframe_insert("rotation_euler", frame=1561)
    petal.keyframe_insert("location", frame=1628)
    petal.keyframe_insert("rotation_euler", frame=1628)

    p0, p1 = Vector(pos_start), Vector(pos_end)
    steps = 12
    for i in range(1, steps + 1):
        u = i / steps
        fr = int(round(1630 + (1718 - 1630) * u))
        # Natural air-resistance fluttering curve
        pos = p0.lerp(p1, u ** 1.15)
        pos.x += 0.055 * sin(u * pi * 2.2)
        pos.y += 0.032 * cos(u * pi * 1.8)
        petal.location = pos
        petal.rotation_euler = (
            radians(-25.0 + 35.0 * u + 22.0 * sin(u * pi * 3.0)),
            radians(14.0 + 28.0 * cos(u * pi * 2.5)),
            radians(32.0 + 135.0 * u),
        )
        petal.keyframe_insert("location", frame=fr)
        petal.keyframe_insert("rotation_euler", frame=fr)
    petal.location = pos_end
    petal.rotation_euler = (radians(2.0), radians(4.0), radians(168.0))
    petal.keyframe_insert("location", frame=1728)
    petal.keyframe_insert("rotation_euler", frame=1728)
    _set_interp(petal, "location")
    _set_interp(petal, "rotation_euler")
    return petal


def build_radawn_environment(out_dir, *, profile=None):
    """Construct the reusable Radawn + Rexsomian world from Terrain Forge & modular Quaternius kits."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    prof = resolve_profile(profile or "cinematic_anime")

    # 1. TERRAIN FORGE — Rexsomian Foothills + River + Radawn Citadel Plateau + Distant Northern Alpine Range
    t_spec = TerrainSpec({
        "identity": {"id": "rexsomian-radawn-world", "name": "Rexsomian & Radawn", "seed": 914},
        "geometry": {"width": 260.0, "length": 360.0, "resolution": 128, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "valleys", "type": "rolling_hills", "enabled": True, "amplitude": 6.5, "frequency": 0.018, "octaves": 4},
            {
                "id": "radawn_plateau", "type": "plateau", "enabled": True, "amplitude": 8.5, "frequency": 0.014,
                "mask": {"type": "radial", "center_x": 0.0, "center_y": 62.0, "radius": 74.0, "falloff": 26.0},
            },
            {
                "id": "alpine_peaks", "type": "mountain_range", "enabled": True, "amplitude": 46.0, "frequency": 0.018,
                "octaves": 5, "ridge_angle_deg": 12.0,
                "mask": {"type": "radial", "center_x": 0.0, "center_y": 175.0, "radius": 88.0, "falloff": 30.0},
            },
        ],
        "erosion": {"enabled": True, "hydraulic_iterations": 350, "thermal_iterations": 4},
        "hydrology": {"rivers": [{"id": "radawn_river", "points": [[-85.0, -40.0], [-24.0, -14.0], [18.0, -10.0], [82.0, -42.0]], "width": 10.5, "depth": 2.8, "meander": 4.2}]},
        "geology": {"snow_line": 46.0, "cliff_threshold_deg": 32.0},
        "surfaces": {
            "primary_ground": "grass",
            "rock_surface": "rocky_terrain",
            "dirt_surface": "packed_dirt",
            "moss_strength": 0.78,
            "height_blend_contrast": 0.45,
        },
        "surface_regions": [
            {"id": "market_plaza", "surface": "cobblestone", "shape": "rect", "center_x": 0.0, "center_y": 48.0, "width": 24.0, "length": 58.0, "feather": 2.0},
            {"id": "upper_noble_promenade", "surface": "marble_flooring", "shape": "rect", "center_x": 36.0, "center_y": 56.0, "width": 18.0, "length": 44.0, "feather": 1.6},
            {"id": "lower_weathered_court", "surface": "packed_dirt", "shape": "rect", "center_x": -27.5, "center_y": 56.0, "width": 26.0, "length": 60.0, "feather": 2.5},
            {"id": "palace_citadel_terrace", "surface": "flagstone", "shape": "circle", "center_x": 6.0, "center_y": 124.0, "radius": 24.0, "feather": 3.0},
        ],
        "hero_zones": [
            {"center_x": -28.12, "center_y": 72.14, "radius": 22.0},
            {"center_x": 0.0, "center_y": 40.0, "radius": 24.0},
            {"center_x": 36.0, "center_y": 54.0, "radius": 20.0},
            {"center_x": -28.0, "center_y": 44.0, "radius": 18.0},
        ],
        "roads": [
            {"id": "main_avenue", "type": "medieval_cobblestone", "width": 8.6, "curb_height": 0.14, "sidewalk_width": 1.4, "points": [[0.0, -24.0], [0.0, 22.0], [0.0, 74.0]]},
            {"id": "upper_promenade", "type": "palace_road", "width": 9.0, "curb_height": 0.14, "sidewalk_width": 1.6, "points": [[12.0, 48.0], [36.0, 48.0], [36.0, 74.0]]},
            {"id": "lower_alley", "type": "village_pathway", "width": 6.4, "rut_depth": 0.035, "points": [[-8.0, 36.0], [-28.0, 36.0], [-28.0, 78.0]]},
        ],
        "decals": [
            {"type": "cracks", "x": -28.0, "y": 44.0, "width": 2.4, "length": 2.4},
            {"type": "moss", "x": -31.5, "y": 45.0, "width": 1.8, "length": 3.0},
            {"type": "water_stain", "x": -27.2, "y": 71.0, "width": 3.0, "length": 2.6},
            {"type": "fallen_leaves", "x": -27.8, "y": 73.0, "width": 2.4, "length": 2.4},
            {"type": "worn_pavement", "x": 0.0, "y": 38.0, "width": 3.5, "length": 4.0},
        ],
        "scatter": {
            "enabled": True,
            "density": 0.95,
            "profiles": ["pebbles", "grass_tufts", "fallen_leaves", "moss_patches", "weeds", "wildflowers", "puddles"],
        },
        "biomes": {"presets": ["grassland", "temperate_forest", "alpine"], "moisture_bias": 0.72},
        "vegetation": {"enabled": True, "density": 0.90, "wind_animation": True, "fps": 24, "frame_count": 1800},
        "production": {"art_direction": "cinematic_anime", "hardware_mode": "desktop", "terrain_quality": "production", "frame_count": 1800, "fps": 24},
    })
    t_forge = TerrainForge(scene, cache_dir=out / "terrain_cache")

    # Pre-erosion Urban District Macro Terraces + Post-erosion Level Plazas & Vegetation Exclusion Zones
    t_forge.sculpt("flatten", center=(0.0, 42.0), radius=26.0, strength=1.0, falloff="smooth", target_height=13.6)
    t_forge.sculpt("flatten", center=(36.0, 56.0), radius=24.0, strength=1.0, falloff="smooth", target_height=15.4)
    t_forge.sculpt("flatten", center=(-27.5, 58.0), radius=26.0, strength=1.0, falloff="smooth", target_height=12.5)
    t_forge.sculpt("flatten", center=(6.0, 124.0), radius=28.0, strength=1.0, falloff="smooth", target_height=22.0)

    city_exclusions = [
        {"id": "Market_Zone", "origin": (0.0, 46.0), "width": 26.0, "length": 58.0, "pad_elevation": 13.6, "margin": 8.0, "veg_clearance": 4.0},
        {"id": "Upper_Zone", "origin": (36.0, 56.0), "width": 22.0, "length": 44.0, "pad_elevation": 15.4, "margin": 7.0, "veg_clearance": 4.0},
        {"id": "Carriage_Zone", "origin": (-17.5, 35.0), "width": 12.0, "length": 22.0, "pad_elevation": 13.0, "margin": 6.0, "veg_clearance": 4.0},
        {"id": "Lower_Alley_Zone", "origin": (-28.0, 46.0), "width": 20.0, "length": 42.0, "pad_elevation": 12.4, "margin": 5.5, "veg_clearance": 4.0},
        {"id": "Courtyard_Zone", "origin": (-25.0, 77.0), "width": 30.0, "length": 26.0, "pad_elevation": 12.6, "margin": 6.0, "veg_clearance": 4.0},
        {"id": "Palace_Zone", "origin": (6.0, 124.0), "width": 40.0, "length": 36.0, "pad_elevation": 22.0, "margin": 10.0, "veg_clearance": 6.0},
        {"id": "Bridge_Zone", "origin": (0.0, -5.0), "width": 12.0, "length": 36.0, "level_pad": False, "veg_clearance": 4.0},
    ]
    t_forge.generate(t_spec, building_placements=city_exclusions, camera_pos=(-28.12, 69.0, 14.0))
    surface_resolver = t_forge.surface_resolver()

    def gz(x, y):
        return float(surface_resolver.query(x, y, prefer_raycast=True)["z"])

    proto_col = _col("Atelier_Prototypes")
    kit = ModularKitLibrary(ASSET_ROOT, proto_col, profile=prof)

    # 2. RADAWN ARCHITECTURE — Viaduct Bridge + Citadel Royal Palace + 55+ Modular Buildings Across 3 Districts
    bridge_col = _col("Radawn | River Bridge")
    citadel_col = _col("Radawn | Royal Palace & Towers")
    market_col = _col("Radawn | Market Square District")
    upper_col = _col("Radawn | Upper Noble District")
    lower_col = _col("Radawn | Lower District & Courtyard")
    env_props_col = _col("Radawn | Streets, Banners & Vegetation")

    # Multi-span Modular Stone Bridge spanning Radawn River at Y = -14..+6
    z_br = gz(0.0, -8.0) + 0.6
    for seg_y in (-18.0, -13.0, -8.0, -3.0, 2.0):
        kit.spawn("BridgeSection.fbx", bridge_col, (0.0, seg_y, z_br), 0.0, scale=1.45, district_mode="upper")
        kit.spawn("Column_BridgeSupport.fbx", bridge_col, (0.0, seg_y, z_br - 2.6), 0.0, scale=1.35, district_mode="upper")

    # Monumental Royal Palace towering solidly atop stone citadel bastion (X=+6, Y=124 -> anchored, zero hover gap!)
    z_pal = gz(6.0, 124.0)
    # Deep grounded stone bastion plinth anchoring Royal Palace solidly into acropolis terrain
    bastion = bpy.data.meshes.new("PalaceStoneBastion")
    bm_b = bmesh.new()
    bmesh.ops.create_cube(bm_b, size=1.0)
    for v in bm_b.verts:
        v.co.x *= 36.0
        v.co.y *= 24.0
        v.co.z = v.co.z * 8.0 + (z_pal - 1.5)
    bm_b.to_mesh(bastion)
    bm_b.free()
    b_obj = bpy.data.objects.new("PalaceStoneBastion", bastion)
    b_obj.location = (6.0, 124.0, 0.0)
    citadel_col.objects.link(b_obj)
    from studio.pbr_library import ensure_mesh_uvs
    ensure_mesh_uvs(b_obj, scale=0.35)
    b_obj.data.materials.append(build_pbr_material("Castle_Limestone", variant="cinematic_anime", profile=prof))
    place_modular_palace_complex(kit, citadel_col, (6.0, 124.0, z_pal + 2.4), yaw_deg=0.0)

    # Market Square District (X in [-16, +16], Y in [16, 78]) + Continuous Textured Cobblestones
    market_specs = [
        (-8.5, 22.0, 90.0, 3, 2, 2, "plaster", True, False),
        (-8.5, 34.0, 90.0, 4, 2, 3, "plaster", True, True),
        (-8.5, 48.0, 90.0, 3, 2, 2, "plaster", False, False),
        (8.5, 24.0, -90.0, 3, 2, 2, "plaster", True, False),
        (8.5, 38.0, -90.0, 4, 2, 3, "plaster", True, False),
        (8.5, 52.0, -90.0, 3, 2, 3, "plaster", False, True),
        (-9.0, 64.0, 90.0, 4, 2, 3, "plaster", True, False),
        (9.0, 68.0, -90.0, 4, 2, 3, "plaster", True, True),
        (-5.8, 76.0, 180.0, 3, 2, 2, "plaster", True, False),
        (6.4, 76.0, 180.0, 3, 2, 3, "plaster", True, True),
    ]
    for idx, (bx, by, byaw, bw, bd, bfl, bws, bal, tow) in enumerate(market_specs):
        place_modular_townhouse(
            kit, market_col, (bx, by, gz(bx, by)), byaw,
            width_units=bw, depth_units=bd, floors=bfl, wall_style=bws,
            district_mode="market", has_balcony=bal, has_tower=tow, seed=200 + idx,
        )
    # Continuous Flagstone Paving across Market Square (X=-7..7, Y=20..76) & Grand Stepped Causeway up to Royal Palace (Y=78..112)
    for my in range(20, 78, 2):
        for mx in range(-6, 8, 2):
            kit.spawn("Floor_UnevenBrick.fbx", market_col, (float(mx), float(my), gz(mx, my) + 0.06), 0.0, district_mode="market")
    for cy in range(78, 112, 3):
        for cx in (-3.0, 0.0, 3.0, 6.0):
            kit.spawn("Floor_Brick.fbx", citadel_col, (cx, float(cy), gz(cx, cy) + 0.08), 0.0, scale=(1.6, 1.8, 1.0), district_mode="upper")
    place_modular_townhouse(kit, citadel_col, (0.3, 84.0, gz(0.3, 84.0)), 180.0, width_units=5, depth_units=2, floors=2, wall_style="plaster", district_mode="market", has_balcony=True, has_tower=False, seed=290)
    place_modular_townhouse(kit, citadel_col, (-4.5, 92.0, gz(-4.5, 92.0)), 180.0, width_units=3, depth_units=2, floors=3, wall_style="plaster", district_mode="upper", has_balcony=True, has_tower=True, seed=291)
    place_modular_townhouse(kit, citadel_col, (9.5, 94.0, gz(9.5, 94.0)), 180.0, width_units=3, depth_units=2, floors=3, wall_style="plaster", district_mode="upper", has_balcony=True, has_tower=False, seed=292)

    # Upper Noble District (East Promenade: X in [29, 43], Y in [34, 78])
    upper_specs = [
        (30.2, 42.0, -90.0, 4, 2, 3, "plaster", True, False),
        (30.2, 54.0, -90.0, 4, 2, 3, "plaster", True, True),
        (30.2, 68.0, -90.0, 3, 2, 3, "plaster", True, False),
        (41.8, 42.0, 90.0, 4, 2, 3, "plaster", True, False),
        (41.8, 54.0, 90.0, 4, 2, 3, "plaster", True, True),
        (41.8, 68.0, 90.0, 3, 2, 3, "plaster", True, False),
        (36.0, 74.0, 180.0, 4, 2, 3, "plaster", True, True),  # Ornate Grand Establishment Closing North Vista!
    ]
    for idx, (bx, by, byaw, bw, bd, bfl, bws, bal, tow) in enumerate(upper_specs):
        place_modular_townhouse(
            kit, upper_col, (bx, by, gz(bx, by)), byaw,
            width_units=bw, depth_units=bd, floors=bfl, wall_style=bws,
            district_mode="upper", has_balcony=bal, has_tower=tow, seed=300 + idx,
        )

    # Full Marble/Brick Promenade Paving + Ornate Columns along Upper Promenade
    for py in range(36, 72, 2):
        for px in (33.5, 35.5, 37.5, 39.5):
            kit.spawn("Floor_Brick.fbx", upper_col, (px, float(py), gz(px, py) + 0.06), 0.0, district_mode="upper")
    for cy in (43.0, 51.0, 59.0):
        for cx in (32.6, 39.4):
            kit.spawn_grounded("Column_Round.fbx", upper_col, (cx, cy, gz(cx, cy)), 0.0, target_height=3.6, district_mode="upper")

    # Lower Weathered District (West Alley: X in [-36, -20], Y in [26, 66]) + Wide 12m South-East Carriage Gateway (Y=28..40)
    # Leaves open skyline sightline gap NNE of (-28, 74) toward Royal Palace (6, 124)!
    lower_specs = [
        (-22.2, 24.5, 90.0, 3, 2, 3, "brick", False, False),
        (-22.2, 44.0, 90.0, 3, 2, 3, "brick", False, False),
        (-22.2, 54.0, 90.0, 3, 2, 3, "brick", False, False),
        (-22.2, 64.0, 90.0, 3, 2, 2, "brick", False, False),
        (-33.8, 28.0, -90.0, 3, 2, 3, "brick", False, False),
        (-33.8, 43.0, -90.0, 3, 2, 3, "brick", False, False),
        (-33.8, 56.0, -90.0, 3, 2, 3, "brick", False, False),
        (-34.2, 74.0, -90.0, 3, 2, 2, "brick", False, False),
        (-33.5, 86.0, 180.0, 4, 2, 2, "brick", False, False),
        (-13.5, 86.0, 180.0, 3, 2, 2, "plaster", True, False),
    ]
    for idx, (bx, by, byaw, bw, bd, bfl, bws, bal, tow) in enumerate(lower_specs):
        place_modular_townhouse(
            kit, lower_col, (bx, by, gz(bx, by)), byaw,
            width_units=bw, depth_units=bd, floors=bfl, wall_style=bws,
            district_mode="lower", has_balcony=bal, has_tower=tow, seed=400 + idx,
        )

    # Outer City Skyline Ring (establishing sprawling Radawn city silhouette for Shot 02, grounded to lowest footprint corner & keeping Shot 08 Palace skyline notch open!)
    ring_coords = [
        (-48, 40), (-48, 62), (-46, 86), (-36, 108), (-38, 96),
        (22, 98), (44, 96), (54, 70), (54, 46), (48, 22),
        (-30, 16), (26, 20), (22, 108), (-52, 18), (52, 102),
    ]
    for idx, (rx, ry) in enumerate(ring_coords):
        z_ring = min(gz(rx + dx, ry + dy) for dx in (-3.2, 0.0, 3.2) for dy in (-3.2, 0.0, 3.2))
        place_modular_townhouse(
            kit, citadel_col, (rx, ry, z_ring), float((idx * 45) % 360),
            width_units=3 + (idx % 2), depth_units=2, floors=2 + (idx % 3),
            wall_style="plaster" if idx % 3 != 0 else "brick",
            district_mode="market", has_balcony=False, has_tower=(idx % 4 == 0), seed=600 + idx,
        )

    # Full Uneven Brick Cobblestones across Gateway (X=-25..-15, Y=28..42), Lower Alley & Fountain Courtyard (-28, 74)
    for gy_f in range(28, 43, 2):
        for gx_f in range(-25, -15, 2):
            kit.spawn("Floor_UnevenBrick.fbx", lower_col, (float(gx_f), float(gy_f), gz(gx_f, gy_f) + 0.06), 0.0, district_mode="lower")
    for ay in range(24, 66, 2):
        for ax in range(-31, -24, 2):
            kit.spawn("Floor_UnevenBrick.fbx", lower_col, (float(ax), float(ay), gz(ax, ay) + 0.06), 0.0, district_mode="lower")
    for cy in range(66, 86, 2):
        for cx in range(-33, -18, 2):
            kit.spawn("Floor_UnevenBrick.fbx", lower_col, (float(cx), float(cy), gz(cx, cy) + 0.06), 0.0, district_mode="lower")

    # Hanging Clotheslines across Lower District Alley (X=-31..-24)
    for ly in (46.5, 52.5, 58.5):
        zl = gz(-28.0, ly) + 4.35
        _build_hanging_clothesline(lower_col, (-31.5, ly, zl), (-24.5, ly, zl), profile=prof)

    # Crimson Imperial Banners fluttering in wind (Market Square & Upper Noble Promenade)
    banner_locs = [
        (-4.5, 26.0, 0.0, "market"), (4.5, 29.0, 180.0, "market"),
        (-4.5, 38.0, 0.0, "market"), (4.5, 42.0, 180.0, "market"),
        (31.8, 46.0, 0.0, "upper"), (40.2, 50.0, 180.0, "upper"),
        (31.8, 62.0, 0.0, "upper"), (40.2, 66.0, 180.0, "upper"),
        (-2.0, 114.0, 0.0, "upper"), (14.0, 114.0, 0.0, "upper"),
    ]
    for b_idx, (bx, by, brot, dmode) in enumerate(banner_locs):
        bo = kit.spawn_grounded(
            "Banner_1_Cloth.fbx" if b_idx % 2 == 0 else "Banner_2_Cloth.fbx",
            env_props_col, (bx, by, gz(bx, by)), brot, scale=1.35, district_mode=dmode,
            name=f"ImperialBanner_{b_idx:02d}",
        )
        if bo:
            for fr in range(1, 1801, 12):
                bo.rotation_euler.y = radians(4.2 * sin((fr - 1) / 24.0 * 2.5 + b_idx))
                bo.keyframe_insert("rotation_euler", frame=fr)

    # Market Square Stalls & Rich Artisanal Goods (Shot 03)
    for sx, sy, srot in ((-3.5, 31.0, 90.0), (3.6, 35.0, -90.0), (-3.8, 43.0, 90.0), (3.6, 46.0, -90.0)):
        sz = gz(sx, sy)
        kit.spawn_grounded("Stall_Empty.fbx", env_props_col, (sx, sy, sz), srot, scale=1.08, district_mode="market")
        for dy, pname in ((-0.5, "FarmCrate_Apple.fbx"), (0.55, "FarmCrate_Carrot.fbx"), (1.15, "Barrel_Apples.fbx")):
            kit.spawn_grounded(pname, env_props_col, (sx + (0.65 if sx < 0 else -0.65), sy + dy, sz), srot, district_mode="market")

    # Upper District ornamental flower bushes & sculpted courtyard greenery
    for fx, fy in ((32.8, 45.0), (32.8, 53.0), (32.8, 61.0), (39.2, 45.0), (39.2, 53.0), (39.2, 61.0)):
        kit.spawn_grounded("Bush_Common_Flowers.fbx", env_props_col, (fx, fy, gz(fx, fy)), float(fx * 11), scale=1.15, district_mode="upper")

    # Lower District Merchant Modest Battered Stall (Shot 06) + weathered barrel
    z_m_stall = gz(-29.2, 44.2)
    stall_obj = kit.spawn_grounded("Stall_Empty.fbx", lower_col, (-29.2, 44.2, z_m_stall), 90.0, scale=0.98, district_mode="lower", name="MerchantModestStall")
    kit.spawn_grounded("FarmCrate_Empty.fbx", lower_col, (-29.3, 42.9, z_m_stall), 18.0, district_mode="lower", name="MerchantEmptyCrate")

    # Stylized Nature Vegetation extra framing around River, Bridge & Countryside (with subtle wind sway!)
    rng_v = Random(707)
    nature_trees = ("Pine_1.fbx", "Pine_3.fbx", "CommonTree_2.fbx", "CommonTree_4.fbx", "TwistedTree_2.fbx")
    for k in range(36):
        vx = rng_v.uniform(-90.0, 90.0)
        vy = rng_v.uniform(-145.0, -28.0)
        if abs(vx) < 11.0 and vy > -35.0:
            continue
        vo = kit.spawn_grounded(rng_v.choice(nature_trees), env_props_col, (vx, vy, gz(vx, vy)), rng_v.uniform(0, 360), scale=rng_v.uniform(0.95, 1.45), district_mode="market")
        if vo and k < 14:
            for fr in range(1, 360, 24):
                vo.rotation_euler.y = radians(2.0 * sin(fr * 0.1 + k))
                vo.keyframe_insert("rotation_euler", frame=fr)

    # Save standalone Reusable Radawn Environment BEFORE populating cast!
    env_blend = out / "radawn_environment.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(env_blend), compress=True)
    return env_blend, t_forge, kit


def build_full_opening_production(output_dir="build/even-roses-die"):
    """Assemble Reusable Radawn World + Hero Cast + Hero Props + 10-Shot Camera & Title Pipeline."""
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    profile = resolve_profile("cinematic_anime")

    env_blend, t_forge, kit = build_radawn_environment(out, profile=profile)
    scene = bpy.context.scene

    def gz(x, y):
        return float(t_forge.query_ground(x, y)["position"][2])

    cast_col = _col("Even Roses Die | Cast & Creatures")
    props_col = _col("Even Roses Die | Hero Props")

    casting = json.loads(DIALOGUE_MANIFEST.read_text(encoding="utf-8"))
    lines = casting["lines"]

    # 1. SHOT 08 HERO FOUNTAIN (-28.0, 74.0)
    z_fount = gz(-28.0, 74.0)
    fountain_obj = kit.spawn_grounded(
        "fountain.glb", props_col, (-28.0, 74.0, z_fount), rotation_deg=25.0, target_height=2.35,
        district_mode="lower", name="CourtyardFountain",
    )

    # 2. SHOT 03 BAKER & CROWD + CARRIAGE & HORSE (Market Square)
    z_baker = gz(-2.3, 30.8)
    baker = import_rigged_glb(
        CHAR_ASSETS_DIR / "baker_walking.glb", cast_col,
        location=(-2.3, 30.8, z_baker), rotation_deg=-90.0, height_m=1.76,
        profile=profile, name="Baker_Market", anim_start_frame=318, anim_end_frame=460, time_scale=0.65,
    )
    animate_path_displacement(
        baker["root"], [(-2.3, 30.8), (-2.3, 33.4), (-2.3, 30.8)], 318, 456,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=baker["ground_offset_z"] - z_baker,
    )
    add_dialogue_head_acting(baker, lines["03_baker_bread"]["wav"], start_s=13.60, look_yaw_deg=-12.0, amplitude_deg=6.0)

    # Youth running joyfully across far Market Square in Shot 03
    z_kid_run = gz(3.0, 40.0)
    kid_run = import_rigged_glb(
        CHAR_ASSETS_DIR / "young_boy_running.glb", cast_col,
        location=(3.0, 39.5, z_kid_run), rotation_deg=-45.0, height_m=1.32,
        profile=profile, name="SquareChildRunner", anim_start_frame=318, anim_end_frame=460,
    )
    animate_path_displacement(
        kid_run["root"], [(3.5, 38.0), (-2.8, 46.5)], 320, 456,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=kid_run["ground_offset_z"] - z_kid_run,
    )

    # Horse + Enclosed Carriage in Shot 03 (driving South->North on right lane X=+1.8, Y=16..46)
    z_h3 = gz(1.8, 16.0)
    horse_s3 = import_rigged_glb(
        CHAR_ASSETS_DIR / "horse_walking.glb", cast_col,
        location=(1.8, 16.0, z_h3), rotation_deg=-90.0, height_m=1.62,
        profile=profile, name="Horse_Market_S3", anim_start_frame=318, anim_end_frame=460, time_scale=0.95,
    )
    carriage_s3 = kit.spawn_grounded(
        "carriage.glb", props_col, (1.8, 13.3, z_h3), rotation_deg=-90.0, target_height=2.35,
        district_mode="upper", name="Carriage_Market_S3",
    )
    animate_path_displacement(
        horse_s3["root"], [(1.8, 18.0), (1.8, 46.0)], 318, 456,
        facing_offset_deg=180.0, keep_terrain_sampler=gz, z_adjust=horse_s3["ground_offset_z"] - z_h3,
    )
    if carriage_s3:
        animate_path_displacement(
            carriage_s3, [(1.8, 15.2), (1.8, 43.2)], 318, 456,
            facing_offset_deg=180.0, keep_terrain_sampler=gz,
        )

    # Baker's Market Bread Basket & Crowd Variations
    if baker["armature"] and "hand.L" in baker["armature"].pose.bones:
        b_anc = bpy.data.objects.new("BakerBreadAnchor", None)
        props_col.objects.link(b_anc)
        cl = b_anc.constraints.new("COPY_LOCATION")
        cl.target = baker["armature"]
        cl.subtarget = "hand.L"
        cl.head_tail = 0.5
        bread = kit.spawn_grounded("Bag.fbx", props_col, (0.0, 0.0, 0.0), 0.0, target_height=0.36, district_mode="market", name="BakerBreadBasket")
        if bread:
            bread.parent = b_anc
            bread.location = (0.0, 0.05, 0.04)

    # 3. SHOT 04 WEALTHY NOBLES & UPPER PROMENADE (X=33..39, Y=42..60, strolling South toward Camera!)
    z_nob = gz(35.0, 58.0)
    nobleman = import_rigged_glb(
        CHAR_ASSETS_DIR / "nobleman_walking_talk.glb", cast_col,
        location=(35.0, 58.0, z_nob), rotation_deg=0.0, height_m=1.80,
        profile=profile, name="Nobleman_Upper", anim_start_frame=457, anim_end_frame=620,
    )
    noblewoman = import_rigged_glb(
        CHAR_ASSETS_DIR / "noblewoman_walking_talk.glb", cast_col,
        location=(36.1, 57.8, z_nob), rotation_deg=0.0, height_m=1.68,
        profile=profile, name="Noblewoman_Upper", anim_start_frame=457, anim_end_frame=620, phase_offset_frames=28.0,
    )
    animate_path_displacement(
        nobleman["root"], [(35.0, 58.0), (35.3, 44.5)], 457, 612,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=nobleman["ground_offset_z"] - z_nob,
    )
    animate_path_displacement(
        noblewoman["root"], [(36.1, 57.8), (36.4, 44.3)], 457, 612,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=noblewoman["ground_offset_z"] - z_nob,
    )
    # Government Official & Servant carrying expensive packages across Upper Promenade
    z_off_u = gz(38.0, 58.0)
    off_u_res = import_rigged_glb(
        CHAR_ASSETS_DIR / "tax_collector_walking.glb", cast_col,
        location=(38.0, 58.0, z_off_u), rotation_deg=0.0, height_m=1.84,
        profile=profile, name="Official_Upper", anim_start_frame=457, anim_end_frame=620,
    )
    animate_path_displacement(
        off_u_res["root"], [(38.0, 58.0), (37.8, 43.0)], 457, 612,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=off_u_res["ground_offset_z"] - z_off_u,
    )
    z_srv = gz(33.7, 55.5)
    servant = spawn_crowd_variant(
        nobleman, cast_col, name="Servant_Upper", location=(33.7, 55.5, z_srv),
        scale_mult=0.92, phase_offset_frames=18.0, start_frame=457, end_frame=620,
    )
    animate_path_displacement(
        servant["root"], [(33.7, 55.5), (33.9, 43.0)], 457, 612,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=servant["ground_offset_z"] - z_srv,
    )
    # Dress Servant_Upper distinctly in humble charcoal-slate servant garb
    for m in servant.get("meshes", []):
        if m.type == "MESH":
            for mi, mat in enumerate(list(m.data.materials)):
                if mat and mat.use_nodes and "skin" not in mat.name.lower() and "hair" not in mat.name.lower() and "eye" not in mat.name.lower():
                    mc = mat.copy()
                    pbr = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if pbr:
                        hsv = mc.node_tree.nodes.new("ShaderNodeHueSaturation")
                        hsv.inputs["Saturation"].default_value = 0.25
                        hsv.inputs["Value"].default_value = 0.42
                        if pbr.inputs["Base Color"].is_linked:
                            src = pbr.inputs["Base Color"].links[0].from_socket
                            mc.node_tree.links.new(src, hsv.inputs["Color"])
                            mc.node_tree.links.new(hsv.outputs["Color"], pbr.inputs["Base Color"])
                    m.material_slots[mi].link = "OBJECT"
                    m.material_slots[mi].material = mc
    if servant["armature"] and "hand.R" in servant["armature"].pose.bones:
        s_anc = bpy.data.objects.new("ServantPackageAnchor", None)
        props_col.objects.link(s_anc)
        cs = s_anc.constraints.new("COPY_LOCATION")
        cs.target = servant["armature"]
        cs.subtarget = "hand.R"
        cs.head_tail = 0.4
        pkg = kit.spawn_grounded("Crate.fbx", props_col, (0.0, 0.0, 0.0), 12.0, target_height=0.38, district_mode="upper", name="NobleLuxuryPackages")
        if pkg:
            pkg.parent = s_anc
            pkg.location = (-0.08, 0.04, 0.06)

    # Hero Market & Upper visibility schedules are applied BELOW crowd_paths so spawn_crowd_variant never shares an Action!

    # 4. SHOT 05 MOTIVATED CARRIAGE WIPE TRANSITION (sweeps right across lens X=-19.0 along Y=44->24 at f=613..665)
    z_h5 = gz(-19.0, 44.0)
    horse_s5 = import_rigged_glb(
        CHAR_ASSETS_DIR / "horse_walking.glb", cast_col,
        location=(-19.0, 44.0, z_h5), rotation_deg=90.0, height_m=1.62,
        profile=profile, name="Horse_Wipe_S5", anim_start_frame=613, anim_end_frame=680, time_scale=1.15,
    )
    carriage_s5 = kit.spawn_grounded(
        "carriage.glb", props_col, (-19.0, 46.8, z_h5), rotation_deg=90.0, target_height=2.35,
        district_mode="upper", name="Carriage_Wipe_S5",
    )
    animate_path_displacement(
        horse_s5["root"], [(-19.0, 43.5), (-19.0, 22.0)], 613, 668,
        facing_offset_deg=180.0, keep_terrain_sampler=gz, z_adjust=horse_s5["ground_offset_z"] - z_h5,
    )
    if carriage_s5:
        animate_path_displacement(
            carriage_s5, [(-19.0, 46.3), (-19.0, 24.8)], 613, 668,
            facing_offset_deg=180.0, keep_terrain_sampler=gz,
        )
    _set_recursive_visibility(horse_s5["root"], [(1, False), (613, True), (675, False)])
    _set_recursive_visibility(carriage_s5, [(1, False), (613, True), (675, False)])

    # 5. SHOT 06 ELDERLY MERCHANT & IMPERIAL TAX COLLECTOR (Dead-level Lower Alley X=-29..-26, Y=43..44)
    z_em = gz(-28.15, 43.15)
    merchant = import_rigged_glb(
        CHAR_ASSETS_DIR / "elderly_merchant_sit.glb", cast_col,
        location=(-28.15, 43.15, z_em), rotation_deg=98.0, height_m=1.68,
        profile=profile, name="ElderlyMerchant", anim_start_frame=680, anim_end_frame=1150, time_scale=0.85,
    )
    # Seat weathered Stool directly under seated merchant hips
    bpy.context.scene.frame_set(750)
    bpy.context.view_layer.update()
    hip_pos = merchant["armature"].matrix_world @ merchant["armature"].pose.bones["spine"].head
    kit.spawn_grounded("Stool.fbx", props_col, (hip_pos.x, hip_pos.y, z_em), 15.0, scale=0.92, district_mode="lower", name="MerchantStool")

    # Raycast actual tabletop surface (casting BELOW awning canopy at z_em+1.25!) so Coins rest visibly on table!
    stall_obj = bpy.data.objects.get("MerchantModestStall")
    table_z = z_em + 0.817
    if stall_obj:
        bpy.context.view_layer.update()
        res_st, hit_st, *_ = scene.ray_cast(bpy.context.view_layer.depsgraph, (-28.95, 44.10, z_em + 1.25), (0.0, 0.0, -1.0))
        if res_st and z_em + 0.45 < hit_st.z < z_em + 1.20:
            table_z = hit_st.z + 0.008
    coins = kit.spawn_grounded("Coin_Pile.fbx", props_col, (-28.45, 43.88, table_z), 0.0, target_height=0.055, district_mode="upper", name="MerchantCoins")
    if coins:
        c_sc0 = tuple(coins.scale)
        coins.keyframe_insert("scale", frame=733)
        coins.keyframe_insert("location", frame=1006)
        coins.keyframe_insert("scale", frame=1022)
        coins.location = (-27.95, 43.65, table_z)
        coins.keyframe_insert("location", frame=1016)
        coins.location = (-27.20, 43.35, table_z + 0.14)
        coins.keyframe_insert("location", frame=1024)
        coins.scale = (0.001, 0.001, 0.001)
        coins.keyframe_insert("scale", frame=1028)

    add_dialogue_head_acting(merchant, lines["06b_merchant_plea"]["wav"], start_s=34.55, look_pitch_deg=-6.0, look_yaw_deg=-8.0, amplitude_deg=4.5)

    # Tax Collector: walking approach (f=733..789), upright poised stand (f=790..1019), walks off (f=1020..1056)
    z_tc_w0 = gz(-24.2, 40.2)
    tc_walk = import_rigged_glb(
        CHAR_ASSETS_DIR / "tax_collector_walking.glb", cast_col,
        location=(-24.2, 40.2, z_tc_w0), rotation_deg=45.0, height_m=1.84,
        profile=profile, name="TaxCollector_Walk", anim_start_frame=733, anim_end_frame=1056,
    )
    z_tc_stand = gz(-26.85, 43.05)
    tc_stand = import_rigged_glb(
        CHAR_ASSETS_DIR / "tax_collector_rigged.glb", cast_col,
        location=(-26.85, 43.05, z_tc_stand), rotation_deg=-74.0, height_m=1.84,
        profile=profile, name="TaxCollector_Stand", anim_start_frame=790, anim_end_frame=1025,
    )
    # Lower T-pose arms smoothly DOWN at waist/hip (verified: upper_arm.R +76 deg lowers dZ=-0.355m!)
    if tc_stand["armature"]:
        pb = tc_stand["armature"].pose.bones
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            if f"upper_arm.{side}" in pb:
                pb[f"upper_arm.{side}"].rotation_mode = "XYZ"
                pb[f"upper_arm.{side}"].rotation_euler = (radians(6.0), 0.0, radians(sgn * 76.0))
            if f"forearm.{side}" in pb:
                pb[f"forearm.{side}"].rotation_mode = "XYZ"
                pb[f"forearm.{side}"].rotation_euler = (radians(-22.0 if side == "R" else -8.0), 0.0, 0.0)
    add_dialogue_head_acting(tc_stand, lines["06a_tax_overdue"]["wav"], start_s=32.35, look_pitch_deg=5.0, amplitude_deg=3.5)
    add_dialogue_head_acting(tc_stand, lines["06c_tax_crown"]["wav"], start_s=40.50, look_pitch_deg=6.0, amplitude_deg=4.0)

    animate_path_displacement(
        tc_walk["root"], [(-24.2, 40.2), (-26.85, 43.05)], 733, 790,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=tc_walk["ground_offset_z"] - z_tc_w0,
    )
    animate_path_displacement(
        tc_walk["root"], [(-26.85, 43.05), (-26.2, 51.0)], 1020, 1056,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=tc_walk["ground_offset_z"] - z_tc_w0,
    )
    _set_recursive_visibility(tc_walk["root"], [(1, False), (733, True), (790, False), (1020, True), (1057, False)])
    _set_recursive_visibility(tc_stand["root"], [(1, False), (790, True), (1020, False)])
    _set_recursive_visibility(merchant["root"], [(1, False), (660, True), (1280, False)])

    # Background Citizen Variety (Preserve natural human skin tone by muting saturation/value slightly instead of blue-green color multiply!)
    crowd_paths = [
        (noblewoman, "AlleyPasser_1", [(-25.8, 54.0), (-26.0, 34.0)], 733, 1060, 0.94, 15.0, (0.52, 0.68)),
        (nobleman, "AlleyPasser_2", [(-30.0, 35.0), (-29.8, 56.0)], 750, 1060, 0.93, 35.0, (0.55, 0.70)),
        (noblewoman, "CourtyardPasser_1", [(-34.0, 81.0), (-16.5, 81.0)], 1273, 1560, 0.96, 10.0, (0.56, 0.72)),
        (nobleman, "MarketShopper_1", [(2.2, 49.0), (2.2, 23.0)], 318, 460, 0.97, 24.0, (0.62, 0.76)),
        (noblewoman, "MarketShopper_2", [(-1.2, 26.0), (-0.8, 45.0)], 318, 460, 0.95, 42.0, (0.58, 0.74)),
    ]
    for tmpl, cname, wps, sf, ef, sc, ph, (csat, cval) in crowd_paths:
        z_c0 = gz(wps[0][0], wps[0][1])
        ci = spawn_crowd_variant(tmpl, cast_col, name=cname, location=(wps[0][0], wps[0][1], z_c0), scale_mult=sc, phase_offset_frames=ph, start_frame=sf, end_frame=ef)
        animate_path_displacement(ci["root"], wps, sf, ef, facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=ci["ground_offset_z"] - z_c0)
        _set_recursive_visibility(ci["root"], [(1, False), (sf, True), (ef, False)])
        for m in ci.get("meshes", []):
            if m.type == "MESH":
                for mi, mat in enumerate(list(m.data.materials)):
                    if mat and mat.use_nodes:
                        mc = mat.copy()
                        mc.name = f"{mat.name}_{cname}"
                        pbr = next((n for n in mc.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                        if pbr and pbr.inputs["Base Color"].is_linked:
                            hsv = mc.node_tree.nodes.new("ShaderNodeHueSaturation")
                            hsv.inputs["Saturation"].default_value = csat
                            hsv.inputs["Value"].default_value = cval
                            orig = pbr.inputs["Base Color"].links[0].from_socket
                            mc.node_tree.links.new(orig, hsv.inputs["Color"])
                            mc.node_tree.links.new(hsv.outputs["Color"], pbr.inputs["Base Color"])
                        m.material_slots[mi].link = "OBJECT"
                        m.material_slots[mi].material = mc

    # Now apply Hero Market & Upper visibility schedules safely AFTER all crowd copies exist!
    for act_obj, sf_v, ef_v in (
        (baker["root"], 318, 460),
        (kid_run["root"], 318, 460),
        (horse_s3["root"], 318, 460),
        (carriage_s3, 318, 460),
        (nobleman["root"], 457, 616),
        (noblewoman["root"], 457, 616),
        (off_u_res["root"], 457, 616),
        (servant["root"], 457, 616),
    ):
        if act_obj:
            _set_recursive_visibility(act_obj, [(1, False), (sf_v, True), (ef_v, False)])

    # Disable backface culling across cast materials so flowing capes/skirts render cleanly from low angles
    for obj in cast_col.objects:
        if obj.type == "MESH":
            for m in obj.data.materials:
                if m:
                    m.use_backface_culling = False

    # 6. SHOTS 07-09 YOUNG BOY & HERO CRIMSON ROSE + DETACHING PETAL
    z_boy0 = gz(-26.2, 41.5)
    boy_walk = import_rigged_glb(
        CHAR_ASSETS_DIR / "young_boy_walking.glb", cast_col,
        location=(-26.2, 41.5, z_boy0), rotation_deg=180.0, height_m=1.38,
        profile=profile, name="YoungBoy_Walk", anim_start_frame=1057, anim_end_frame=1335, time_scale=0.92,
    )
    animate_path_displacement(
        boy_walk["root"],
        [(-26.2, 41.5), (-26.8, 45.5), (-27.8, 56.5), (-28.3, 71.2)],
        1057, 1332, facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=boy_walk["ground_offset_z"] - z_boy0,
    )
    # Concerned glance toward Merchant stall in Shot 07
    if boy_walk["armature"] and "spine.006_end" in boy_walk["armature"].pose.bones:
        hb = boy_walk["armature"].pose.bones["spine.006_end"]
        hb.rotation_mode = "XYZ"
        act_g = bpy.data.actions.new("BoyShot07Glance")
        boy_walk["armature"].animation_data.action = act_g
        for fr, ydeg, pdeg in ((1075, 0.0, 0.0), (1092, -30.0, 4.0), (1116, -26.0, 3.0), (1135, 0.0, 0.0)):
            hb.rotation_euler = (radians(pdeg), 0.0, radians(ydeg))
            hb.keyframe_insert("rotation_euler", frame=fr)
        t_gl = boy_walk["armature"].animation_data.nla_tracks.new()
        s_gl = t_gl.strips.new("BoyGlance", 1075, act_g)
        s_gl.blend_type = "ADD"
        boy_walk["armature"].animation_data.action = None

    # Hero Crimson Rose held in YoungBoy_Walk's right hand across f=1057..1340 using true world COPY_LOCATION/COPY_ROTATION!
    rose_hand = kit.spawn_grounded(
        "crimson_rose.glb", props_col, (0.0, 0.0, 0.0), 0.0, target_height=0.34,
        district_mode="upper", name="HeroCrimsonRose_Hand",
    )
    if rose_hand and boy_walk["armature"] and "hand.R" in boy_walk["armature"].pose.bones:
        grip_anchor = bpy.data.objects.new("BoyRoseGripAnchor", None)
        props_col.objects.link(grip_anchor)
        cl = grip_anchor.constraints.new("COPY_LOCATION")
        cl.target = boy_walk["armature"]
        cl.subtarget = "hand.R"
        cl.head_tail = 0.55
        cr = grip_anchor.constraints.new("COPY_ROTATION")
        cr.target = boy_walk["armature"]
        cr.subtarget = "hand.R"
        rose_hand.parent = grip_anchor
        rose_hand.location = (0.0, 0.03, -0.05)
        rose_hand.rotation_euler = (radians(55.0), radians(12.0), radians(-15.0))

    # Young Boy kneeling on ONE KNEE beside Fountain (f=1332..1560), looking up toward Royal Palace Skyline
    # Verified from Kneel_on_One_Knee_and_Stand: lowest single-knee pose occurs at action frame 8.0!
    z_fk = gz(-28.60, 71.10)
    boy_kneel = import_rigged_glb(
        CHAR_ASSETS_DIR / "young_boy_kneel.glb", cast_col,
        location=(-28.60, 71.10, z_fk), rotation_deg=155.0, height_m=1.38,
        profile=profile, name="YoungBoy_Kneel", anim_start_frame=1330, anim_end_frame=1565,
        loop_action=False, hold_action_frame=8.0, time_scale=0.65,
    )
    add_dialogue_head_acting(boy_kneel, lines["08_boy_hope"]["wav"], start_s=59.15, look_pitch_deg=-14.0, look_yaw_deg=-12.0, amplitude_deg=3.5)

    # Hero Crimson Rose resting solidly on cobblestone beside Fountain stone base (Shots 08 & 09)
    rose_pos = (-28.08, 72.12, z_fount + 0.005)
    rose_rest = kit.spawn_grounded(
        "crimson_rose.glb", props_col, rose_pos, rotation_deg=22.0, target_height=0.33,
        district_mode="upper", name="HeroCrimsonRose_Resting",
    )
    if rose_rest:
        rose_rest.rotation_euler = (radians(-24.0), radians(14.0), radians(22.0))
        for fr in range(1561, 1730, 6):
            rose_rest.rotation_euler.y = radians(14.0 + 1.8 * sin((fr - 1561) * 0.25))
            rose_rest.keyframe_insert("rotation_euler", frame=fr)

    # Detached petal hovering on blossom rim then drifting smoothly onto actual raycasted cobblestone top at exact frame 1718 (t=71.58s)!
    petal_x, petal_y = rose_pos[0] + 0.14, rose_pos[1] - 0.10
    p_hit_z = z_fount + 0.078
    bpy.context.view_layer.update()
    res_p, loc_p, *_ = scene.ray_cast(bpy.context.view_layer.depsgraph, (petal_x, petal_y, z_fount + 0.45), (0.0, 0.0, -1.0))
    if res_p:
        p_hit_z = loc_p.z + 0.008
    petal_start = (rose_pos[0] + 0.03, rose_pos[1] + 0.04, z_fount + 0.28)
    petal_end = (petal_x, petal_y, p_hit_z)
    petal_obj = _create_detached_petal(props_col, petal_start, petal_end, profile=profile)

    # Clean Recursive Child-Mesh Visibility Schedules across ALL 1,800 frames (ZERO stray/twin ghost characters!)
    _set_recursive_visibility(boy_walk["root"], [(1, False), (1057, True), (1332, False)])
    _set_recursive_visibility(boy_kneel["root"], [(1, False), (1332, True)])
    _set_recursive_visibility(rose_hand, [(1, False), (1057, True), (1332, False)])
    _set_recursive_visibility(rose_rest, [(1, False), (1332, True)])
    _set_recursive_visibility(petal_obj, [(1, False), (1561, True)])

    # Birds across sky horizon (Shots 01 & 02 & 08)
    sky_col = _col("Even Roses Die | Sky & Wildlife")
    _build_soaring_birds(sky_col, center_xyz=(2.0, 52.0, gz(2.0, 52.0) + 22.0), count=11, frame_end=1800, profile=profile)

    # 7. CINEMATOGRAPHY — 10-SHOT CAMERA TRACKING + SHARP SHOT CUTS
    cam_data = bpy.data.cameras.new("OpeningDirectorCam")
    cam_data.lens = 35.0
    cam_data.clip_end = 650.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 4.0
    cam = bpy.data.objects.new("OpeningDirectorCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    aim = bpy.data.objects.new("DirectorAimTarget", None)
    scene.collection.objects.link(aim)
    c_tr = cam.constraints.new("TRACK_TO")
    c_tr.target = aim
    c_tr.track_axis = "TRACK_NEGATIVE_Z"
    c_tr.up_axis = "UP_Y"

    z_cit = gz(0.0, 42.0)
    z_mkt = gz(0.0, 32.0)
    z_upp = gz(36.0, 52.0)
    z_cr = gz(-18.5, 35.0)
    z_low = gz(-27.5, 43.2)
    z_aly = gz(-27.8, 56.0)
    z_ct = gz(-28.0, 74.0)

    # Exact (frame, is_cut, cam_pos, aim_pos, lens_mm, fstop, dof_dist)
    cam_keyframes = [
        # SHOT 01 (1..120): Expansive sunrise valley toward distant Radawn
        (1, True, (-16.0, -142.0, max(gz(-16, -142) + 28.0, 32.0)), (0.0, -10.0, 12.0), 30.0, 8.0, 90.0),
        (120, False, (-4.0, -76.0, max(gz(-4, -76) + 24.0, 29.0)), (0.0, 54.0, z_cit + 12.0), 32.0, 8.0, 110.0),
        # SHOT 02 (121..317): Reveal Radawn Citadel, Bridge, Cathedral Spires & Royal Palace
        (121, True, (9.0, -42.0, z_cit + 22.0), (0.0, 72.0, z_cit + 11.0), 34.0, 8.0, 95.0),
        (317, False, (2.5, 4.0, z_cit + 14.5), (1.0, 88.0, z_cit + 12.0), 38.0, 6.5, 80.0),
        # SHOT 03 (318..456): Eye-level Market Square glide (Baker, Stalls, Banners, Horse Carriage)
        (318, True, (-0.4, 23.0, z_mkt + 1.66), (-0.4, 38.0, z_mkt + 1.42), 34.0, 4.5, 10.5),
        (456, False, (-0.8, 35.0, z_mkt + 1.58), (0.2, 46.0, z_mkt + 1.42), 36.0, 4.5, 9.0),
        # SHOT 04 (457..612): Upper Privileged Noble Promenade (Both Nobles cleanly framed inside Left Third + Facing Official)
        (457, True, (37.5, 48.8, z_upp + 1.56), (35.5, 56.8, z_upp + 1.38), 35.0, 4.0, 7.8),
        (612, False, (38.0, 37.8, z_upp + 1.60), (35.7, 46.2, z_upp + 1.38), 36.0, 4.0, 7.6),
        # SHOT 05 (613..732): Motivated Carriage Wipe -> Smooth Unobstructed Glide Through 12m Lower Gateway into Alley
        (613, True, (-16.6, 33.8, z_cr + 1.52), (-26.8, 42.2, z_low + 1.45), 36.0, 4.5, 8.5),
        (652, False, (-17.4, 34.4, z_cr + 1.52), (-27.4, 42.8, z_low + 1.40), 36.0, 4.5, 8.5),
        (732, False, (-24.4, 36.2, z_low + 1.56), (-28.0, 43.8, z_low + 1.25), 38.0, 4.0, 6.2),
        # SHOT 06 (733..1056): Elderly Merchant sitting beside sparse Stall vs Imperial Tax Collector
        (733, True, (-24.6, 40.4, z_low + 1.50), (-27.7, 43.3, z_low + 1.15), 40.0, 3.2, 4.2),
        (820, False, (-25.0, 40.8, z_low + 1.44), (-27.6, 43.3, z_low + 1.12), 42.0, 3.0, 3.4),
        (1056, False, (-25.5, 41.3, z_low + 1.40), (-28.1, 43.5, z_low + 1.05), 44.0, 2.8, 3.1),
        # SHOT 07 (1057..1272): Low Intimate Front-3/4 Tracking Centered on Young Boy Holding Crimson Rose
        (1057, True, (-26.8, 45.2, z_low + 0.86), (-26.2, 41.5, z_low + 0.90), 36.0, 3.5, 3.8),
        (1185, False, (-28.2, 58.8, z_aly + 0.82), (-27.6, 54.4, z_aly + 0.90), 35.0, 3.5, 4.4),
        (1272, False, (-28.9, 69.8, z_ct + 0.82), (-28.2, 64.5, z_ct + 0.92), 35.0, 3.5, 4.4),
        # SHOT 08 (1273..1560): Aged Stone Fountain Courtyard + Boy Kneeling Looking Toward Distant Royal Palace
        (1273, True, (-30.6, 68.8, z_ct + 1.08), (-27.6, 74.0, z_ct + 0.95), 35.0, 3.8, 5.2),
        (1390, False, (-30.5, 69.1, z_ct + 0.96), (-27.6, 73.6, z_ct + 0.78), 28.0, 3.2, 3.2),
        (1475, False, (-30.4, 69.2, z_ct + 0.96), (-27.5, 73.8, z_ct + 0.85), 28.0, 3.0, 2.9),
        (1560, False, (-28.9, 71.1, z_ct + 0.54), (rose_pos[0], rose_pos[1], z_fount + 0.22), 52.0, 2.4, 1.3),
        # SHOT 09 (1561..1728): Macro Close-Up on Crimson Rose Against Weathered Stone -> Petal Falls to Cobbles at f=1718
        (1561, True, (rose_pos[0] - 0.62, rose_pos[1] - 0.72, z_fount + 0.38), (rose_pos[0] + 0.04, rose_pos[1], z_fount + 0.20), 68.0, 2.2, 0.96),
        (1655, False, (rose_pos[0] - 0.58, rose_pos[1] - 0.68, z_fount + 0.34), (rose_pos[0] + 0.06, rose_pos[1] - 0.02, z_fount + 0.16), 72.0, 2.2, 0.92),
        (1718, False, (rose_pos[0] - 0.54, rose_pos[1] - 0.64, z_fount + 0.30), (rose_pos[0] + 0.12, rose_pos[1] - 0.08, z_fount + 0.05), 74.0, 2.2, 0.88),
        (1728, False, (rose_pos[0] - 0.54, rose_pos[1] - 0.64, z_fount + 0.30), (rose_pos[0] + 0.12, rose_pos[1] - 0.08, z_fount + 0.05), 74.0, 2.2, 0.88),
        # SHOT 10 (1729..1800): Dark Title Plate Hold
        (1729, True, (0.0, 0.0, 200.0), (0.0, 10.0, 200.0), 50.0, 8.0, 10.0),
    ]

    cut_frames = [kf[0] for kf in cam_keyframes if kf[1]]
    for fr, _, cloc, aloc, lens, fstop, fdist in cam_keyframes:
        cam.location = cloc
        cam.keyframe_insert("location", frame=fr)
        aim.location = aloc
        aim.keyframe_insert("location", frame=fr)
        cam_data.lens = lens
        cam_data.keyframe_insert("lens", frame=fr)
        cam_data.dof.aperture_fstop = fstop
        cam_data.keyframe_insert("dof.aperture_fstop", frame=fr)
        cam_data.dof.focus_distance = fdist
        cam_data.keyframe_insert("dof.focus_distance", frame=fr)

    # Constant hold on end frames right before cuts (fr-1 = cut frame - 1 already defined nicely)
    cut_end_frames = [kf[0] for idx, kf in enumerate(cam_keyframes) if idx + 1 < len(cam_keyframes) and cam_keyframes[idx + 1][1]]
    for obj, dpath in ((cam, "location"), (aim, "location"), (cam_data, "lens"), (cam_data, "dof.focus_distance"), (cam_data, "dof.aperture_fstop")):
        _set_interp(obj, dpath, constant_frames=cut_end_frames)

    # 8. RENDER ENGINE, NISHITA MORNING SKY, LIGHTING DIRECTOR, COMPOSITOR & TITLE REVEAL
    configure_render_engine(scene, profile, tier="preview")
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 1800
    scene.eevee.taa_render_samples = 16
    scene.eevee.use_raytracing = False

    director = LightingDirector(scene)
    director.build_rig("RadawnSunriseRig", mode="exterior_golden_hour", profile=profile, camera=cam, clear_others=True)
    sun = bpy.data.objects.get("RadawnSunriseRig_Key")
    if sun and sun.data:
        sun.data.energy = 5.4
        sun.data.angle = radians(2.0)
        sun.data.color = (1.0, 0.91, 0.78)
        sun.rotation_euler = Vector((-0.55, -0.45, -0.46)).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.objects.get("RadawnSunriseRig_Fill")
    if fill and fill.data:
        fill.data.energy *= 0.25

    world = scene.world or bpy.data.worlds.new("RexsomianMorningSky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    bg_w = nt.nodes.new("ShaderNodeBackground")
    sky_w = nt.nodes.new("ShaderNodeTexSky")
    sky_w.sky_type = "NISHITA"
    sky_w.sun_disc = False
    sky_w.sun_elevation = radians(18.0)
    sky_w.sun_rotation = radians(42.0)
    sky_w.air_density = 1.2
    sky_w.dust_density = 0.9
    sky_w.ozone_density = 1.3
    nt.links.new(sky_w.outputs["Color"], bg_w.inputs["Color"])
    bg_w.inputs["Strength"].default_value = 0.22
    nt.links.new(bg_w.outputs["Background"], out_w.inputs["Surface"])

    # Compositor: Mist Haze (masked off sky) + Lower District Cool Color Shift + Fade/Cut Black + Shot 10 Title Plate
    title_plate_path = render_title_plate(out / "title_plate_shot10.png")
    scene.view_layers[0].use_pass_mist = True
    world.mist_settings.use_mist = True
    world.mist_settings.start = 52.0
    world.mist_settings.depth = 280.0
    world.mist_settings.falloff = "QUADRATIC"

    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new("CompositorNodeRLayers")
    comp = ct.nodes.new("CompositorNodeComposite")

    not_sky = ct.nodes.new("CompositorNodeMapRange")
    not_sky.use_clamp = True
    not_sky.inputs["From Min"].default_value = 0.88
    not_sky.inputs["From Max"].default_value = 0.998
    not_sky.inputs["To Min"].default_value = 1.0
    not_sky.inputs["To Max"].default_value = 0.0
    ct.links.new(rl.outputs["Mist"], not_sky.inputs["Value"])

    mist_mask = ct.nodes.new("CompositorNodeMath")
    mist_mask.operation = "MULTIPLY"
    ct.links.new(rl.outputs["Mist"], mist_mask.inputs[0])
    ct.links.new(not_sky.outputs["Value"], mist_mask.inputs[1])

    mist_mul = ct.nodes.new("CompositorNodeMath")
    mist_mul.operation = "MULTIPLY"
    mist_mul.inputs[1].default_value = 0.26
    ct.links.new(mist_mask.outputs["Value"], mist_mul.inputs[0])

    mist_mix = ct.nodes.new("CompositorNodeMixRGB")
    mist_mix.blend_type = "MIX"
    mist_mix.inputs[2].default_value = (0.89, 0.91, 0.95, 1.0)
    ct.links.new(mist_mul.outputs["Value"], mist_mix.inputs["Fac"])
    ct.links.new(rl.outputs["Image"], mist_mix.inputs[1])

    # Subtle district mood grading: warm sunrise (Shots 1..4) -> slightly cooler muted tones (Shots 5..9)
    mood_mul = ct.nodes.new("CompositorNodeMixRGB")
    mood_mul.blend_type = "MULTIPLY"
    mood_mul.inputs["Fac"].default_value = 0.16
    ct.links.new(mist_mix.outputs["Image"], mood_mul.inputs[1])
    tint_sock = mood_mul.inputs[2]
    for fr, col_t in ((1, (1.04, 1.00, 0.94, 1.0)), (638, (1.04, 1.00, 0.94, 1.0)), (646, (0.90, 0.94, 1.02, 1.0)), (1728, (0.90, 0.94, 1.02, 1.0))):
        tint_sock.default_value = col_t
        tint_sock.keyframe_insert("default_value", frame=fr)

    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    glare.quality = "MEDIUM"
    glare.threshold = 1.25
    glare.mix = -0.82
    ct.links.new(mood_mul.outputs["Image"], glare.inputs["Image"])

    # Black Fade-In (f=1..24) + Cut to Black after petal hits ground (f=1727..1728)
    fade_mix = ct.nodes.new("CompositorNodeMixRGB")
    fade_mix.blend_type = "MIX"
    fade_mix.inputs[1].default_value = (0.0, 0.0, 0.0, 1.0)
    ct.links.new(glare.outputs["Image"], fade_mix.inputs[2])

    fac = fade_mix.inputs["Fac"]
    for fr, fv in ((1, 0.0), (24, 1.0), (1727, 1.0), (1728, 0.0), (1800, 0.0)):
        fac.default_value = fv
        fac.keyframe_insert("default_value", frame=fr)

    # Shot 10 Title Overlay (f=1729..1800 fades black -> obsidian plate)
    title_img_node = ct.nodes.new("CompositorNodeImage")
    title_img_node.image = bpy.data.images.load(str(title_plate_path), check_existing=True)

    title_fade = ct.nodes.new("CompositorNodeMixRGB")
    title_fade.blend_type = "MIX"
    title_fade.inputs[1].default_value = (0.0, 0.0, 0.0, 1.0)
    ct.links.new(title_img_node.outputs["Image"], title_fade.inputs[2])
    tf_fac = title_fade.inputs["Fac"]
    for fr, fv in ((1728, 0.0), (1732, 0.0), (1774, 1.0), (1800, 1.0)):
        tf_fac.default_value = fv
        tf_fac.keyframe_insert("default_value", frame=fr)

    final_switch = ct.nodes.new("CompositorNodeMixRGB")
    final_switch.blend_type = "MIX"
    ct.links.new(fade_mix.outputs["Image"], final_switch.inputs[1])
    ct.links.new(title_fade.outputs["Image"], final_switch.inputs[2])
    ct.links.new(final_switch.outputs["Image"], comp.inputs["Image"])
    sw_fac = final_switch.inputs["Fac"]
    for fr, sv in ((1, 0.0), (1728, 0.0), (1729, 1.0), (1800, 1.0)):
        sw_fac.default_value = sv
        sw_fac.keyframe_insert("default_value", frame=fr)

    # Save Shot Config & Asset Provenance Manifest
    (out / "shots_config.json").write_text(json.dumps({"fps": 24, "total_frames": 1800, "shots": SHOT_DEFS}, indent=2) + "\n", encoding="utf-8")
    provenance = {
        "character_assets": sorted(p.name for p in CHAR_ASSETS_DIR.glob("*.glb")),
        "elevenlabs_voices": casting["cast"],
        "elevenlabs_music": r"C:\Users\trey2\Desktop\Even Roses Die\Audio\Beneath_The_Golden_Crown.mp3",
        "quaternius_packs": ["Medieval Village MegaKit[Standard]", "Fantasy Props MegaKit[Standard]", "Stylized Nature MegaKit[Standard]", "Ultimate Modular Ruins Pack"],
        "pbr_pack": r"C:\Users\trey2\Desktop\Even Roses Die\Atelier_Medieval_Materials\manifest.json",
        "reusable_radawn_environment": str(env_blend),
    }
    (out / "asset_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")

    master_blend = out / "even_roses_die_opening.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend), compress=True)
    print(f"Built Reusable Radawn Environment ({env_blend}) & Opening Scene ({master_blend})")
    return master_blend


def render_keyframes_and_storyboard(output_dir="build/even-roses-die", rebuild=False):
    out = Path(output_dir).resolve()
    master_blend = out / "even_roses_die_opening.blend"
    if rebuild or not master_blend.is_file():
        build_full_opening_production(out)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(master_blend))

    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.eevee.taa_render_samples = 14
    kf_dir = out / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)

    sample_frames = [
        ("shot01", 65),
        ("shot02", 210),
        ("shot03", 385),
        ("shot04", 535),
        ("shot05a_wipe", 638),
        ("shot05b_alley", 705),
        ("shot06", 880),
        ("shot07", 1185),
        ("shot08", 1445),
        ("shot09a_rose", 1605),
        ("shot09b_petal", 1690),
        ("shot10_title", 1775),
    ]
    imgs = []
    for label, fr in sample_frames:
        scene.frame_set(fr)
        fp = kf_dir / f"{label}_f{fr:04d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        imgs.append((label, fr, fp))

    # Build 4x3 Storyboard Contact Sheet
    tw, th = 480, 270
    sheet = Image.new("RGB", (4 * tw, 3 * th), (18, 20, 26))
    dr = ImageDraw.Draw(sheet)
    for idx, (label, fr, fp) in enumerate(imgs):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = (idx % 4) * tw, (idx // 4) * th
        sheet.paste(im, (x, y))
        dr.rectangle([x + 6, y + 6, x + 210, y + 28], fill=(12, 12, 16))
        dr.text((x + 12, y + 10), f"{label} (f{fr})", fill=(240, 225, 200))
    sb_path = out / "storyboard_contact_sheet.png"
    sheet.save(str(sb_path))
    print(f"Saved 12 representative keyframes + storyboard contact sheet -> {sb_path}")
    return sb_path


def render_animatic_or_final(output_dir="build/even-roses-die", mode="animatic", shot_filter=None):
    out = Path(output_dir).resolve()
    master_blend = out / "even_roses_die_opening.blend"
    if not master_blend.is_file():
        build_full_opening_production(out)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(master_blend))

    scene = bpy.context.scene
    if mode == "animatic":
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        scene.eevee.taa_render_samples = 6
        frames_dir = out / "animatic_frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        # Render full 1,800 frames at low-res 960x540 (6 samples) for fast animatic timing review
        scene.frame_start = 1
        scene.frame_end = 1800
        scene.render.filepath = str(frames_dir / "f_")
        bpy.ops.render.render(animation=True)
        anim_mp4 = out / "animatic_preview.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-framerate", "24",
            "-i", str(frames_dir / "f_%04d.png"), "-i", str(AUDIO_MASTER),
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-t", "75.0", str(anim_mp4),
        ], check=True)
        print(f"Rendered 75s Preview Animatic -> {anim_mp4}")
        return anim_mp4

    # Final 1920x1080 Shot-by-Shot Production Pipeline with Selective Shot Rendering
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.eevee.taa_render_samples = 16
    shots_dir = out / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    rendered_shots = []
    for sd in SHOT_DEFS:
        if shot_filter and sd["id"] not in shot_filter:
            continue
        sf, ef = sd["start_f"], sd["end_f"]
        s_frames = out / "final_frames" / f"shot_{sd['id']:02d}"
        s_frames.mkdir(parents=True, exist_ok=True)
        scene.frame_start = sf
        scene.frame_end = ef
        scene.render.filepath = str(s_frames / "frame_")
        bpy.ops.render.render(animation=True)

        # Mux individual shot MP4 with exact audio slice
        ss_s = (sf - 1) / 24.0
        dur_s = (ef - sf + 1) / 24.0
        s_mp4 = shots_dir / f"{sd['name']}.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-y",
            "-framerate", "24", "-start_number", str(sf), "-i", str(s_frames / "frame_%04d.png"),
            "-ss", f"{ss_s:.6f}", "-t", f"{dur_s:.6f}", "-i", str(AUDIO_MASTER),
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k", str(s_mp4),
        ], check=True)
        rendered_shots.append(s_mp4)
        # Free intermediate lossless PNG frames once individual shot MP4 is verified on disk
        if s_mp4.is_file() and s_mp4.stat().st_size > 10000:
            import shutil
            shutil.rmtree(s_frames, ignore_errors=True)
        print(f"Completed Shot {sd['id']:02d} ({sf}..{ef}) -> {s_mp4}")

    all_shot_mp4s = [shots_dir / f"{sd['name']}.mp4" for sd in SHOT_DEFS]
    if all(p.is_file() and p.stat().st_size > 10000 for p in all_shot_mp4s):
        # Assemble seamless 1,800-frame Full HD 75.0s master film from all 10 verified shot MP4s + 48kHz master audio
        concat_txt = out / "shots_concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in all_shot_mp4s) + "\n", encoding="utf-8")
        final_mp4 = out / "even_roses_die_opening.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(AUDIO_MASTER), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-t", "75.0", str(final_mp4),
        ], check=True)
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(final_mp4)]))
        rep = {
            "passed": True,
            "master_mp4": str(final_mp4),
            "shots_count": len(all_shot_mp4s),
            "video_probe": probe,
        }
        (out / "quality_report.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        print(f"Final 75s Opening Cinematic -> {final_mp4}")
    return rendered_shots


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["build", "keyframes", "animatic", "final"], default="keyframes")
    p.add_argument("--output", default="build/even-roses-die")
    p.add_argument("--shots", default="")
    p.add_argument("--rebuild", action="store_true")
    args = p.parse_args()
    if args.stage == "build":
        build_full_opening_production(args.output)
    elif args.stage == "keyframes":
        render_keyframes_and_storyboard(args.output, rebuild=args.rebuild)
    elif args.stage == "animatic":
        render_animatic_or_final(args.output, mode="animatic")
    elif args.stage == "final":
        sfilt = {int(x) for x in args.shots.split(",") if x.strip()} if args.shots else None
        render_animatic_or_final(args.output, mode="final", shot_filter=sfilt)


if __name__ == "__main__":
    main()
