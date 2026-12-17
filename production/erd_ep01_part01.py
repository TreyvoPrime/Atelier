"""Even Roses Die — Episode 01 Part 01 ('Beneath the Light') Full Production Pipeline (24fps, 1080x1920 9:16)."""
import argparse
import json
from math import atan2, cos, pi, radians, sin
from pathlib import Path
from random import Random
import subprocess
import time

import bpy
import bmesh
from mathutils import Euler, Vector
from PIL import Image, ImageDraw, ImageFont

from director import DirectorForge, director_workbench_snapshot, review_against_intent
from forge.modular_kitbash import ModularKitLibrary, place_modular_palace_complex, place_modular_townhouse
from rigging import (
    SecondaryMotionController,
    generate_humanoid_skeleton,
    generate_lipsync_tracks,
    inspect_rig,
    repair_rig,
    rig_garments,
    rig_hair,
    setup_facial_rig,
)
from rigging.performance_rig import GazeController
from storyforge import ContinuityTracker, PostDeliveryConfig, audit_continuity, prepare_post_delivery
from studio.character_importer import (
    add_dialogue_head_acting,
    animate_path_displacement,
    import_rigged_glb,
    spawn_crowd_variant,
)
from studio.effects_forge import EffectDefinition, EffectsForge
from studio.graphics_engine import configure_render_engine
from studio.inspector import inspect_stage
from studio.material_studio import create_material
from studio.shading import build_texture_index, relink_images, stylize_material


ERD_ROOT = Path(r"C:\Users\trey2\Desktop\Even Roses Die")
# Slavic World is permanently revoked as an active production asset pack (kept inactive on disk only).
CHAR_ASSETS_DIR = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets")
BUILD_DIR = Path(r"C:\Users\trey2\Atelier\build\erd-ep01-part01")
VOICE_MANIFEST_PATH = BUILD_DIR / "audio" / "part01_voice_manifest.json"
AUDIO_TIMELINE_PATH = BUILD_DIR / "audio" / "part01_audio_timeline.json"


def _col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def _find_fbx(stem):
    for p in SLAVIC_DIR.rglob("*.fbx"):
        if p.stem.lower() == stem.lower():
            return p
    return None


def _import_fbx_harmonized(filepath, collection, tex_index, *, location=(0, 0, 0), rot_deg=0.0, scale=1.0, name=None):
    """Non-destructively import FBX/OBJ prop/building, relink textures & harmonize to StoryForge anime palette."""
    before = set(bpy.data.objects)
    before_imgs = set(bpy.data.images)
    ext = Path(filepath).suffix.lower()
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(filepath))
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(filepath))
    imported = [o for o in set(bpy.data.objects) - before]

    # Locate Slavica colorsheet & cobble textures for unlinked Unity/Godot FBX materials
    colorsheet_path = next((p for k, p in tex_index.items() if "colorsheet" in str(k).lower()), None)
    cobble_path = next((p for k, p in tex_index.items() if "pobbles" in str(k).lower() or "cobble" in str(k).lower()), None)
    is_road = "road" in Path(filepath).stem.lower() or "cobble" in Path(filepath).stem.lower()

    anchor = bpy.data.objects.new(name or Path(filepath).stem, None)
    collection.objects.link(anchor)
    for o in imported:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
        if o.parent is None:
            o.parent = anchor
        if o.type == "MESH":
            for p in o.data.polygons:
                p.use_smooth = True
            for m in o.data.materials:
                if not m:
                    continue
                if m.use_nodes and m.node_tree:
                    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf and not bsdf.inputs["Base Color"].is_linked:
                        tex_p = cobble_path if (is_road and cobble_path) else colorsheet_path
                        if tex_p and Path(tex_p).is_file():
                            tex = m.node_tree.nodes.new("ShaderNodeTexImage")
                            tex.image = bpy.data.images.load(str(tex_p), check_existing=True)
                            m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
                            bsdf.inputs["Roughness"].default_value = 0.82
                stylize_material(m, quality="production")

    relink_images(tex_index, images=[img for img in bpy.data.images if img not in before_imgs])
    anchor.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else tuple(scale)
    anchor.rotation_euler.z = radians(rot_deg)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in imported if o.type == "MESH" for c in o.bound_box]
    min_z = min((p.z for p in pts), default=0.0)
    anchor.location = (location[0], location[1], location[2] - min_z)
    return anchor


def _darken_doyle_materials(meshes):
    """Darken Doyle's hair and clothing to worn black while preserving linear peach skin & eye tones (§5)."""
    for m_obj in meshes:
        if m_obj.type != "MESH":
            continue
        for mat in m_obj.data.materials:
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bsdf:
                continue
            if bsdf.inputs["Base Color"].is_linked:
                src = bsdf.inputs["Base Color"].links[0].from_socket
                # Linear-space skin detector: warm peach skin has R > 1.32 * B AND (R - G) > 0.045
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(src, sep.inputs["Color"])

                mul_b = nt.nodes.new("ShaderNodeMath")
                mul_b.operation = "MULTIPLY"
                mul_b.inputs[1].default_value = 1.32
                nt.links.new(sep.outputs["Blue"], mul_b.inputs[0])

                ratio_ok = nt.nodes.new("ShaderNodeMath")
                ratio_ok.operation = "GREATER_THAN"
                nt.links.new(sep.outputs["Red"], ratio_ok.inputs[0])
                nt.links.new(mul_b.outputs["Value"], ratio_ok.inputs[1])

                rg_diff = nt.nodes.new("ShaderNodeMath")
                rg_diff.operation = "SUBTRACT"
                nt.links.new(sep.outputs["Red"], rg_diff.inputs[0])
                nt.links.new(sep.outputs["Green"], rg_diff.inputs[1])

                rg_ok = nt.nodes.new("ShaderNodeMath")
                rg_ok.operation = "GREATER_THAN"
                rg_ok.inputs[1].default_value = 0.045
                nt.links.new(rg_diff.outputs["Value"], rg_ok.inputs[0])

                is_skin = nt.nodes.new("ShaderNodeMath")
                is_skin.operation = "MULTIPLY"
                nt.links.new(ratio_ok.outputs["Value"], is_skin.inputs[0])
                nt.links.new(rg_ok.outputs["Value"], is_skin.inputs[1])

                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = 0.16
                hsv.inputs["Value"].default_value = 0.13
                nt.links.new(src, hsv.inputs["Color"])

                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                nt.links.new(is_skin.outputs["Value"], mix.inputs["Factor"])
                nt.links.new(hsv.outputs["Color"], mix.inputs[6])
                nt.links.new(src, mix.inputs[7])
                nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
            else:
                bsdf.inputs["Base Color"].default_value = (0.04, 0.04, 0.05, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.84
            mat["atelier_doyle_identity"] = True


def _build_bread_loaf_prop(name, collection, *, location=(0, 0, 0), scale=1.0):
    """Build 3D artisanal bread loaf geometry (no painted flat planes) (§4)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.095 * scale)
    for v in bm.verts:
        v.co.x *= 1.55
        v.co.y *= 0.88
        if v.co.z < 0:
            v.co.z *= 0.35
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    mat = bpy.data.materials.new(f"{name}_CrustMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.58, 0.34, 0.14, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    mat["atelier_stylized"] = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = Vector(location)
    return obj


def _build_wooden_market_counter(name, collection, *, location=(-1.8, 1.55, 0.0), width=1.95, depth=0.72, height=0.86):
    """Build a solid timber plank market counter so Vendor stands behind it and bread rests flush on top."""
    bm = bmesh.new()
    # Tabletop plank slab
    m_top = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(width, depth, 0.07), verts=m_top["verts"])
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height - 0.035), verts=m_top["verts"])
    # Front/back apron skirt & 4 sturdy legs
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.09, 0.09, height - 0.07), verts=leg["verts"])
            bmesh.ops.translate(bm, vec=(sx * (width * 0.44), sy * (depth * 0.42), (height - 0.07) * 0.5), verts=leg["verts"])
    panel = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(width * 0.88, depth * 0.78, height * 0.55), verts=panel["verts"])
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.44), verts=panel["verts"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new(f"{name}_OakMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.16, 0.09, 0.04, 1.0)
    ramp.color_ramp.elements[1].color = (0.31, 0.19, 0.09, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.82
    mat["atelier_stylized"] = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = Vector(location)
    return obj


def _build_forest_soil_patch(name, collection, *, location=(-21.0, -29.0, 0.008), radius=2.6):
    """Add dark forest moss & earth patch at the woodland edge where Doyle drops the bread beside the crimson rose."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=16, y_segments=16, size=radius)
    for v in bm.verts:
        d = (v.co.x ** 2 + v.co.y ** 2) ** 0.5
        falloff = max(0.0, 1.0 - (d / radius) ** 2)
        v.co.z = 0.03 * falloff + 0.012 * sin(v.co.x * 3.1) * cos(v.co.y * 2.7) * falloff
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    mat = bpy.data.materials.new(f"{name}_MossSoilMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.04, 0.035, 0.025, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.06, 0.11, 0.045, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.90
    mat["atelier_stylized"] = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = Vector(location)
    return obj


def _sculpt_teardrop_rose_petal(petal_obj):
    """Replace flat particle quad with a gracefully curved crimson teardrop rose petal for macro close-up."""
    if petal_obj is None or petal_obj.type != "MESH":
        return
    bm = bmesh.new()
    # Build 4x3 curved petal patch (~4.5 cm across)
    rows = [
        [(-0.004, 0.0, 0.002), (0.0, 0.0, 0.0), (0.004, 0.0, 0.002)],
        [(-0.016, 0.015, 0.004), (0.0, 0.015, -0.003), (0.016, 0.015, 0.004)],
        [(-0.021, 0.032, 0.006), (0.0, 0.033, -0.004), (0.021, 0.032, 0.006)],
        [(-0.011, 0.046, 0.009), (0.0, 0.049, 0.004), (0.011, 0.046, 0.009)],
    ]
    grid = [[bm.verts.new(pt) for pt in r] for r in rows]
    for ri in range(len(grid) - 1):
        for ci in range(len(grid[ri]) - 1):
            bm.faces.new((grid[ri][ci], grid[ri][ci + 1], grid[ri + 1][ci + 1], grid[ri + 1][ci]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(petal_obj.data)
    bm.free()
    for p in petal_obj.data.polygons:
        p.use_smooth = True
    petal_obj.scale = (1.1, 1.1, 1.1)


def _build_valley_terrain_and_roads(env_col, slavic_tex):
    """Construct Radawn valley terrain, central cobblestone plaza, surrounding hills, walls & forest ground."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=48, y_segments=48, size=140.0)
    for v in bm.verts:
        r = (v.co.x ** 2 + v.co.y ** 2) ** 0.5
        if r > 44.0:
            # Gentle rolling valley hills beyond the city walls
            hill = ((r - 44.0) / 30.0) ** 1.6 * (4.5 + 1.8 * sin(v.co.x * 0.08) * cos(v.co.y * 0.08))
            v.co.z = hill
        elif v.co.y > 22.0 and abs(v.co.x) < 28.0:
            # Elevated Imperial Terrace north of the marketplace (§3.1)
            v.co.z = min(2.4, (v.co.y - 22.0) * 0.25)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("RadawnValleyTerrain")
    bm.to_mesh(mesh)
    bm.free()

    gmat = bpy.data.materials.new("RadawnValleyCobbleSoil")
    gmat.use_nodes = True
    nt = gmat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 28.0
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.16, 0.14, 0.12, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.38, 0.34, 0.28, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.82
    gmat["atelier_stylized"] = True
    mesh.materials.append(gmat)

    t_obj = bpy.data.objects.new("RadawnValleyTerrain", mesh)
    env_col.objects.link(t_obj)
    t_obj["walkable"] = True

    # Lay down Slavic World cobble segments along primary avenue
    cobble_fbx = _find_fbx("EA03_Environment_Road_Cobble_01a")
    if cobble_fbx:
        for ry in (-12.0, -4.0, 4.0, 12.0):
            _import_fbx_harmonized(cobble_fbx, env_col, slavic_tex, location=(0.0, ry, 0.02), scale=1.6, name=f"SlavicCobble_{ry}")


def build_radawn_environment(style="production"):
    """Construct Radawn (Imperial District, Marketplace, Residential Skyline, Outskirts Forest) using Slavic World + Modular Kits."""
    env_col = _col("Radawn_World")
    slavic_tex = build_texture_index(SLAVIC_DIR)
    _build_valley_terrain_and_roads(env_col, slavic_tex)

    # 1. Imperial Skyline & Palace Complex on northern terrace (§3.2)
    kit_lib = ModularKitLibrary(ERD_ROOT, _col("_KitProtos"))
    palace_spec = place_modular_palace_complex(kit_lib, env_col, (0.0, 48.0, 2.2), yaw_deg=0.0)

    # Authentic Slavic World Administrative Town Hall + Tower flanking marketplace
    admin_fbx = _find_fbx("EA03_Town_Building_Administrative _01a")
    if admin_fbx:
        _import_fbx_harmonized(admin_fbx, env_col, slavic_tex, location=(-11.5, 17.5, 0.0), rot_deg=-15.0, scale=1.15, name="SlavicImperialAdmin")
    tower_fbx = _find_fbx("EA03_Village_Tover_01a")
    if tower_fbx:
        _import_fbx_harmonized(tower_fbx, env_col, slavic_tex, location=(14.0, 20.0, 0.0), rot_deg=25.0, scale=1.25, name="SlavicWatchTower")

    # Ring of residential/commercial medieval townhouses enclosing the marketplace square + skyline (§3.4, §3.5)
    ring_coords = [
        (-13.5, 6.0, 88.0, 2), (-14.0, -4.0, 92.0, 3), (-13.0, -14.0, 85.0, 2),
        (13.5, 6.0, -90.0, 3), (14.0, -4.0, -88.0, 2), (13.0, -14.0, -95.0, 2),
        (-24.0, 12.0, 75.0, 2), (24.0, 12.0, -75.0, 2),
        (-24.0, -18.0, 65.0, 1), (24.0, -18.0, -65.0, 1),
    ]
    for idx, (bx, by, brot, fl) in enumerate(ring_coords):
        place_modular_townhouse(kit_lib, env_col, (bx, by, 0.0), brot, floors=fl, district_mode="upper" if abs(bx) < 18 else "lower", seed=10 + idx)

    # 2. Central Marketplace Square Props: Slavic World Bread Stand, Crates, Barrels, Benches, Fountain, Carriage (§4)
    mkt_col = _col("Radawn_Marketplace")
    stand_fbx = _find_fbx("EA_Prop_Stand_Sheet_01a")
    if stand_fbx:
        _import_fbx_harmonized(stand_fbx, mkt_col, slavic_tex, location=(-1.8, 3.05, 0.0), rot_deg=0.0, scale=1.0, name="BreadVendorStall")
        _import_fbx_harmonized(stand_fbx, mkt_col, slavic_tex, location=(4.8, 3.6, 0.0), rot_deg=-35.0, scale=1.0, name="FruitMarketStall")
        _import_fbx_harmonized(stand_fbx, mkt_col, slavic_tex, location=(-6.2, 5.2, 0.0), rot_deg=42.0, scale=1.0, name="FabricMarketStall")
    _build_wooden_market_counter("BreadCounterTable", mkt_col, location=(-1.8, 1.52, 0.0), width=1.95, depth=0.72, height=0.86)

    for pname, px, py, rot, sc in (
        ("EA03_Prop_Container_Barrel_01d", -3.4, 1.6, 0.0, 1.0),
        ("EA03_Prop_Container_Crate_01a", -0.5, 2.3, 18.0, 1.0),
        ("EA03_Prop_Container_Basket_01a", -2.1, 1.2, 5.0, 1.0),
        ("EA03_Prop_Town_Bench_01a", 2.2, -3.5, 90.0, 1.0),
        ("EA03_Prop_Vegetable_Basket_02", 4.6, 2.9, 10.0, 1.0),
    ):
        fp = _find_fbx(pname)
        if fp:
            _import_fbx_harmonized(fp, mkt_col, slavic_tex, location=(px, py, 0.0), rot_deg=rot, scale=sc, name=f"{pname}_{px}")

    # Real 3D Bread Loaves resting solidly on the Oak Bread Counter (top z=0.86)
    loaves = []
    for li in range(4):
        loaves.append(_build_bread_loaf_prop(f"StallBreadLoaf_{li}", mkt_col, location=(-2.35 + li * 0.28, 1.48, 0.89), scale=1.0))
    stolen_bread = _build_bread_loaf_prop("StolenBreadLoaf", mkt_col, location=(-1.18, 1.46, 0.89), scale=1.05)

    # Fountain & Carriage + Horse in Plaza
    for gname, gx, gy, grot, gh in (
        ("fountain.glb", 0.5, 9.5, 0.0, 2.4),
        ("carriage.glb", 7.8, 1.5, -18.0, 2.1),
        ("horse_rigged.glb", 7.8, -1.6, -18.0, 1.65),
    ):
        gp = CHAR_ASSETS_DIR / gname
        if gp.is_file():
            import_rigged_glb(gp, mkt_col, location=(gx, gy, 0.0), rotation_deg=grot, height_m=gh, name=f"Plaza_{gp.stem}")

    # 3. Woodland Outskirts & Final Crimson Rose at X=-18, Y=-28 (§8 Scene 3, §9 01:32-01:56)
    for_col = _col("Radawn_ForestOutskirts")
    tree_stems = ["EA03_Nature_Tree_01b", "EA03_Nature_Tree_02b", "EA03_Nature_Tree_03b"]
    rng = Random(77)
    for ti in range(14):
        tx = -22.0 + rng.uniform(-7.0, 7.0)
        ty = -29.0 + rng.uniform(-6.5, 6.5)
        if abs(tx - (-21.0)) < 2.0 and abs(ty - (-29.0)) < 2.0:
            continue
        tfbx = _find_fbx(tree_stems[ti % len(tree_stems)])
        if tfbx:
            _import_fbx_harmonized(tfbx, for_col, slavic_tex, location=(tx, ty, 0.0), rot_deg=rng.uniform(0, 360), scale=rng.uniform(1.1, 1.55), name=f"ForestTree_{ti}")

    _build_forest_soil_patch("ForestRoseMossSoil", for_col, location=(-20.8, -28.8, 0.008), radius=2.8)
    rose_glb = CHAR_ASSETS_DIR / "crimson_rose.glb"
    rose_anchor = import_rigged_glb(rose_glb, for_col, location=(-21.0, -29.0, 0.025), height_m=0.38, name="FinalCrimsonRose") if rose_glb.is_file() else None

    # Animated 3D falling petal separating from crimson rose at frame 2592 (108s) -> ground 2784 (116s)
    fx = EffectsForge(visual_dna="cinematic_anime")
    petal_res = fx.spawn_particle_emitter(
        EffectDefinition(
            effect_id="FinalRoseFallingPetal",
            category="symbolic",
            family="petals",
            source_location=[-20.96, -29.02, 0.34],
            start_sec=108.0,
            duration_sec=8.0,
            intensity=0.1,  # exactly 1 single symbolic petal!
            scale=0.28,
            color_rgba=[0.78, 0.08, 0.14, 1.0],
        ),
        extent=(0.02, 0.02, 0.02),
        frame_count=1,
    )
    petal_obj = petal_res["object"]
    _sculpt_teardrop_rose_petal(petal_obj)
    for fr, p_loc, p_rot in (
        (2568, (-20.96, -29.02, 0.34), (0.0, 0.0, 0.0)),
        (2640, (-20.89, -29.05, 0.22), (0.4, 0.3, 0.8)),
        (2712, (-20.93, -29.00, 0.10), (-0.3, 0.5, 1.7)),
        (2784, (-20.90, -29.02, 0.015), (0.1, 0.1, 2.2)),
    ):
        petal_obj.location = Vector(p_loc)
        petal_obj.rotation_euler = Euler(p_rot, "XYZ")
        petal_obj.keyframe_insert("location", frame=fr)
        petal_obj.keyframe_insert("rotation_euler", frame=fr)

    return {
        "slavic_tex_count": len(slavic_tex),
        "stolen_bread": stolen_bread,
        "petal": petal_obj,
        "rose_anchor": rose_anchor,
        "palace": palace_spec,
    }


def _build_dark_title_plate(out_png):
    w, h = 1080, 1920
    im = Image.new("RGB", (w, h), (9, 8, 12))
    dr = ImageDraw.Draw(im)
    # Subtle burgundy thorn rule
    dr.line([(260, 880), (820, 880)], fill=(128, 32, 46), width=3)
    dr.line([(260, 1020), (820, 1020)], fill=(128, 32, 46), width=3)
    try:
        f_title = ImageFont.truetype("georgia.ttf", 74)
        f_sub = ImageFont.truetype("georgia.ttf", 28)
    except Exception:
        f_title = ImageFont.load_default()
        f_sub = ImageFont.load_default()
    dr.text((w // 2, 920), "EVEN ROSES DIE", fill=(238, 228, 222), anchor="mm", font=f_title)
    dr.text((w // 2, 976), "Part 01  ·  Beneath the Light", fill=(182, 146, 152), anchor="mm", font=f_sub)
    im.save(out_png)
    return str(out_png)


def _relax_t_pose(armature, *, elbow_deg=20.0, drop_deg=72.0):
    """Lower T-pose arms into natural relaxed resting posture along the torso regardless of bone roll."""
    if armature is None:
        return
    for b in armature.pose.bones:
        bl = b.name.lower()
        rest = b.bone
        if any(k in bl for k in ("upper_arm.l", "leftarm", "upperarm_l", "upper_arm.r", "rightarm", "upperarm_r")):
            is_left = bl.endswith(".l") or "left" in bl or bl.endswith("_l")
            # Rotate rest bone axis toward natural relaxed side vector (-Z down, slightly forward & out)
            arm_dir = (rest.tail_local - rest.head_local).normalized()
            target_dir = Vector((0.26 if is_left else -0.26, -0.10, -0.96)).normalized()
            q_world = arm_dir.rotation_difference(target_dir)
            q_local = rest.matrix_local.to_quaternion().inverted() @ q_world @ rest.matrix_local.to_quaternion()
            b.rotation_mode = "QUATERNION"
            b.rotation_quaternion = q_local
        elif any(k in bl for k in ("forearm.l", "leftforearm", "lowerarm_l", "forearm.r", "rightforearm", "lowerarm_r")):
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler((radians(-elbow_deg), 0.0, 0.0), "XYZ")


def assemble_cast_and_animate(world_assets, voice_manifest, total_dur, fps=24):
    """Import approved cast, enforce Rigging Forge 2.0, drive ElevenLabs lip-sync, blocking & pursuit."""
    cast_col = _col("Radawn_Cast")
    end_f = int(round(total_dur * fps))

    # 1. Primary Speaking Cast (Baker stands behind oak counter at y=2.15 facing Customer & Doyle across counter)
    doyle = import_rigged_glb(CHAR_ASSETS_DIR / "young_boy_rigged.glb", cast_col, location=(-3.3, 0.15, 0.0), rotation_deg=-155.0, height_m=1.42, name="Char_Doyle", anim_end_frame=end_f)
    _darken_doyle_materials(doyle["meshes"])
    _relax_t_pose(doyle["armature"])
    vendor = import_rigged_glb(CHAR_ASSETS_DIR / "baker_rigged.glb", cast_col, location=(-1.8, 2.15, 0.0), rotation_deg=0.0, height_m=1.74, name="Char_Vendor", anim_end_frame=end_f)
    _relax_t_pose(vendor["armature"], elbow_deg=24.0)
    customer = import_rigged_glb(CHAR_ASSETS_DIR / "elderly_merchant_rigged.glb", cast_col, location=(-0.75, 0.55, 0.0), rotation_deg=155.0, height_m=1.68, name="Char_Customer", anim_end_frame=end_f)
    _relax_t_pose(customer["armature"])

    # 2. Imperial Secret Police Officers (with darker charcoal/burgundy presence + subtle dark aura on lead)
    lead_officer_glb = (ERD_ROOT / "SecretPoliceOfficer_20261213_image-to-3d-texture.glb" if (ERD_ROOT / "SecretPoliceOfficer_20261213_image-to-3d-texture.glb").is_file() else ERD_ROOT / "Meshy_AI_SecretPoliceOfficer_20261213_image-to-3d-texture.glb")
    sec_officer_glb = (ERD_ROOT / "RedStreakOfficer_20261213_image-to-3d-texture.glb" if (ERD_ROOT / "RedStreakOfficer_20261213_image-to-3d-texture.glb").is_file() else ERD_ROOT / "Meshy_AI_RedStreakOfficer_20261213_image-to-3d-texture.glb")
    officer1 = import_rigged_glb(lead_officer_glb, cast_col, location=(4.2, -1.8, 0.0), rotation_deg=65.0, height_m=1.84, name="Char_SecretPolice1", anim_end_frame=end_f)
    officer2 = import_rigged_glb(sec_officer_glb, cast_col, location=(5.2, -2.6, 0.0), rotation_deg=65.0, height_m=1.80, name="Char_SecretPolice2", anim_end_frame=end_f)

    # Restraint supernatural shadow wisp near lead officer during pursuit only
    fx = EffectsForge(visual_dna="cinematic_anime")
    shadow_res = fx.spawn_particle_emitter(
        EffectDefinition(
            effect_id="OfficerDarkAura",
            category="supernatural",
            family="smoke",
            source_location=[4.2, -1.8, 1.2],
            start_sec=68.0,
            duration_sec=24.0,
            intensity=0.22,
            scale=0.65,
            color_rgba=[0.06, 0.04, 0.09, 0.55],
        ),
        extent=(0.8, 0.8, 1.1),
        frame_count=1,
    )
    shadow_obj = shadow_res["object"]
    shadow_obj.parent = officer1["root"]
    shadow_obj.location = Vector((0.0, 0.0, 1.0))

    # 3. Staggered Marketplace Civilians via Life Forge / Crowd Instancer (§4.1)
    noble_w = import_rigged_glb(CHAR_ASSETS_DIR / "noblewoman_walking_talk.glb", cast_col, location=(3.0, 6.2, 0.0), rotation_deg=-45.0, height_m=1.68, name="Civ_Noblewoman", anim_end_frame=end_f, phase_offset_frames=12)
    noble_m = import_rigged_glb(CHAR_ASSETS_DIR / "nobleman_walking_talk.glb", cast_col, location=(-5.0, 6.8, 0.0), rotation_deg=35.0, height_m=1.78, name="Civ_Nobleman", anim_end_frame=end_f, phase_offset_frames=28)
    spawn_crowd_variant(noble_w, cast_col, name="Civ_StrollerA", location=(5.5, 4.2, 0.0), rotation_deg=110.0, phase_offset_frames=47, start_frame=1, end_frame=end_f)
    spawn_crowd_variant(noble_m, cast_col, name="Civ_StrollerB", location=(-6.5, -2.5, 0.0), rotation_deg=-60.0, phase_offset_frames=71, start_frame=1, end_frame=end_f)

    # Rigging Forge 2.0 audit & lip-sync setup on rigged characters
    role_map = {"doyle": doyle, "vendor": vendor, "customer": customer, "officer": officer1}
    rig_audit = {}
    for role, ch in role_map.items():
        if ch["armature"]:
            repair_rig(ch["armature"], ch["meshes"])
            setup_facial_rig(ch["meshes"], ch["armature"])
            rig_audit[role] = inspect_rig(ch["armature"], ch["meshes"], run_pose_tests=False)["status"]
        else:
            rig_audit[role] = "unrigged_mesh_only"

    # Voice-driven lip-sync + head acting across ALL 18 ElevenLabs WAV lines!
    for rec in voice_manifest["lines"]:
        ch = role_map.get(rec["character"])
        if not ch or not ch["armature"]:
            continue
        f0 = int(round(rec["start_s"] * fps)) + 1
        generate_lipsync_tracks(ch["meshes"], ch["armature"], wav_path=rec["wav"], transcript=rec["text"], start_frame=f0, fps=fps)
        add_dialogue_head_acting(ch, rec["wav"], rec["start_s"], fps=fps)

    # Pursuit Path Blocking (§9 01:06-01:47: Doyle steals bread ~66s -> runs to forest (-20, -27) ~91s)
    animate_path_displacement(
        doyle["root"],
        [(-3.3, 0.15, 0.0), (-2.6, 0.65, 0.0), (-2.25, 0.85, 0.0)],
        start_frame=int(36 * fps),
        end_frame=int(48 * fps),
    )
    animate_path_displacement(
        doyle["root"],
        [(-2.25, 0.85, 0.0), (-8.5, -8.5, 0.0), (-19.2, -26.5, 0.0)],
        start_frame=int(66 * fps),
        end_frame=int(91 * fps),
    )
    animate_path_displacement(
        officer1["root"],
        [(4.2, -1.8, 0.0), (-5.5, -7.2, 0.0), (-17.8, -25.2, 0.0)],
        start_frame=int(70 * fps),
        end_frame=int(94 * fps),
    )
    animate_path_displacement(
        officer2["root"],
        [(5.2, -2.6, 0.0), (-4.5, -8.5, 0.0), (-16.8, -26.0, 0.0)],
        start_frame=int(71 * fps),
        end_frame=int(95 * fps),
    )

    # Dropped bread prop attaches on grab (frame ~1584) then drops near Doyle in forest (frame ~2184)
    bread = world_assets["stolen_bread"]
    for fr, bloc in (
        (1, (-1.18, 1.46, 0.89)),
        (int(65 * fps), (-1.18, 1.46, 0.89)),
        (int(67 * fps), (-1.40, 1.10, 0.85)),
        (int(78 * fps), (-8.50, -8.50, 0.85)),
        (int(91 * fps), (-18.9, -26.1, 0.09)),
    ):
        bread.location = Vector(bloc)
        bread.keyframe_insert("location", frame=fr)

    return {"cast": role_map, "rig_audit": rig_audit}


def setup_timeline_camera_and_lighting(total_dur, fps=24):
    """Natural warm sunlit city -> shaded street/market -> dappled forest canopy lighting & 10-beat 9:16 camera."""
    scene = bpy.context.scene
    end_f = int(round(total_dur * fps))
    scene.frame_start = 1
    scene.frame_end = end_f

    # Physical warm daylight Sun + atmospheric sky
    world = bpy.data.worlds.new("RadawnDaylight")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.55, 0.72, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.72

    bpy.ops.object.light_add(type="SUN", location=(18, -22, 32))
    sun = bpy.context.active_object
    sun.data.energy = 3.6
    sun.data.color = (1.0, 0.94, 0.84)
    sun.data.angle = radians(2.8)
    sun.rotation_euler = Vector((-0.55, 0.42, -0.72)).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.camera_add(location=(0.0, -28.0, 16.0))
    cam = bpy.context.active_object
    cam.data.lens = 35.0
    cam.data.sensor_fit = "VERTICAL"
    scene.camera = cam

    # Camera Track-To empty so every 9:16 composition frames cleanly without jarring math jumps
    aim_tgt = bpy.data.objects.new("CameraAimTarget", None)
    scene.collection.objects.link(aim_tgt)
    con = cam.constraints.new("TRACK_TO")
    con.target = aim_tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = aim_tgt
    cam.data.dof.aperture_fstop = 4.5

    # Keyframe camera cuts & controlled drifts matching the §9 00:00–02:00 breakdown!
    cam_keys = [
        # 00:00-00:19 Aerial skyline -> descend toward imperial & marketplace avenue
        (1, (8.0, -32.0, 19.5), (0.0, 18.0, 3.5), 32.0),
        (int(5 * fps), (2.0, -20.0, 12.0), (0.0, 12.0, 2.8), 35.0),
        (int(18 * fps), (0.0, -7.5, 3.2), (-1.5, 2.0, 1.4), 40.0),
        # 00:19-00:36 Marketplace bread stall conversation (Vendor + Customer)
        (int(19.5 * fps), (-0.4, -2.2, 1.52), (-1.5, 1.5, 1.32), 45.0),
        (int(35.5 * fps), (-0.8, -2.0, 1.48), (-1.6, 1.4, 1.28), 48.0),
        # 00:36-00:47 Reveal Doyle searching pockets beside stall
        (int(36.5 * fps), (-4.2, -2.5, 1.25), (-2.4, 0.8, 1.05), 36.0),
        (int(46.0 * fps), (-2.9, -2.4, 1.22), (-2.1, 1.05, 1.05), 38.0),
        # 00:47-01:06 Doyle asks Vendor across counter -> frame both Doyle (foreground left) & Vendor (counter)
        (int(47.0 * fps), (-0.75, -2.15, 1.32), (-1.95, 1.35, 1.12), 34.0),
        (int(65.0 * fps), (-0.95, -2.05, 1.30), (-1.95, 1.35, 1.12), 36.0),
        # 01:06-01:32 Incident & Pursuit toward outskirts
        (int(66.5 * fps), (-3.8, -4.5, 2.2), (-2.0, 0.5, 1.1), 38.0),
        (int(88.0 * fps), (-16.0, -23.0, 2.0), (-18.0, -25.0, 0.9), 40.0),
        # 01:32-01:47 Forest arrest & dropped bread
        (int(92.0 * fps), (-16.8, -28.8, 1.15), (-18.8, -26.2, 0.72), 46.0),
        (int(105.0 * fps), (-17.2, -28.5, 1.02), (-18.9, -26.1, 0.55), 50.0),
        # 01:47-01:56 Fallen Crimson Rose petal macro reveal
        (int(107.0 * fps), (-20.15, -30.25, 0.44), (-20.98, -29.02, 0.26), 55.0),
        (int(115.5 * fps), (-20.25, -30.10, 0.30), (-20.92, -29.02, 0.14), 60.0),
    ]
    for fr, eye, aim, lens in cam_keys:
        if fr > end_f:
            continue
        cam.location = Vector(eye)
        cam.data.lens = float(lens)
        aim_tgt.location = Vector(aim)
        cam.keyframe_insert("location", frame=fr)
        cam.data.keyframe_insert("lens", frame=fr)
        aim_tgt.keyframe_insert("location", frame=fr)

    return cam


def _render_mp4(scene, out_mp4, master_wav, *, width=540, height=960, samples=8, fps=24, title_start_s=115.5, total_dur=120.0):
    configure_render_engine(
        scene,
        "cinematic_anime",
        tier="preview",
        custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": max(8, samples), "size": (width, height)},
    )
    scene.render.fps = fps

    frames_dir = out_mp4.parent / f"_frames_{out_mp4.stem}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    title_end_f = int(round(title_start_s * fps))
    scene.render.filepath = str(frames_dir / "frame_")
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95

    # Render animation up to title reveal, then append high-contrast dark title plate frames
    scene.frame_end = min(scene.frame_end, title_end_f)
    bpy.ops.render.render(animation=True)

    title_plate = out_mp4.parent / f"_title_{width}x{height}.png"
    tp_im = Image.open(_build_dark_title_plate(title_plate)).resize((width, height))
    end_f = int(round(total_dur * fps))
    for fr in range(title_end_f + 1, end_f + 1):
        tp_im.save(frames_dir / f"frame_{fr:04d}.jpg", quality=95)

    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-framerate", str(fps),
            "-i", str(frames_dir / "frame_%04d.jpg"),
            "-i", str(master_wav),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
            str(out_mp4),
        ],
        check=True,
    )
    return str(out_mp4)


def produce_part01(*, tier="preview_animatic"):
    """Archived v1 builder — rejected per 16:9 quality overhaul; do not run Slavic World pipeline."""
    raise RuntimeError(
        "production.erd_ep01_part01 v1 (Slavic World / 9:16) has been archived under "
        "build/rejected-benchmarks/erd-ep01-part01-v1/. Approve the 16:9 benchmarks first "
        "(see production.erd_quality_showcase_10s)."
    )
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    voice_manifest = json.loads(VOICE_MANIFEST_PATH.read_text(encoding="utf-8"))
    audio_tl = json.loads(AUDIO_TIMELINE_PATH.read_text(encoding="utf-8"))
    total_dur = float(audio_tl["total_duration_sec"])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world_assets = build_radawn_environment(style="production")
    cast_info = assemble_cast_and_animate(world_assets, voice_manifest, total_dur, fps=24)
    cam = setup_timeline_camera_and_lighting(total_dur, fps=24)
    prepare_post_delivery(scene, PostDeliveryConfig(profile_name="instagram_reels", width=1080, height=1920, fps=24), camera=None)

    # Resolve any lingering duplicate image names (e.g. T_VineLeaf.png.003) & stylize remaining materials
    full_tex_idx = build_texture_index(ERD_ROOT)
    for img in bpy.data.images:
        if img.source == "FILE" and not Path(bpy.path.abspath(img.filepath or "")).is_file():
            base = img.name.split(".0")[0].lower()
            match = full_tex_idx.get(base) or full_tex_idx.get(Path(base).stem)
            if match:
                img.filepath = str(match)
    relink_images(full_tex_idx)
    for mat in bpy.data.materials:
        if mat and not mat.get("atelier_stylized") and not mat.get("atelier_doyle_identity"):
            stylize_material(mat, quality="production")

    # Render representative comparison keyframe sheets (Iteration 2 -> 3 visual verification!)
    comp_dir = BUILD_DIR / "comparisons"
    comp_dir.mkdir(parents=True, exist_ok=True)
    configure_render_engine(
        scene,
        "cinematic_anime",
        tier="preview",
        custom_settings={"engine": "CYCLES", "cycles_samples": 16, "size": (540, 960)},
    )
    sample_frames = [
        ("01_Aerial_Radawn", 48),
        ("02_Slavic_Market_Cast", 600),
        ("03_Doyle_Bread_Stall", 1180),
        ("04_Forest_Crimson_Rose", 2680),
    ]
    panels = []
    for label, fr in sample_frames:
        scene.frame_set(min(fr, int(round(total_dur * 24)) - 120))
        p_out = comp_dir / f"{label}.png"
        scene.render.filepath = str(p_out)
        bpy.ops.render.render(write_still=True)
        panels.append((label, p_out))

    # Build 4-up storyboard comparison image
    ims = [Image.open(p).convert("RGB") for _, p in panels]
    w, h = ims[0].size
    strip = Image.new("RGB", (w * len(ims), h))
    dr = ImageDraw.Draw(strip)
    for i, ((lbl, _), im) in enumerate(zip(panels, ims)):
        strip.paste(im, (i * w, 0))
        dr.rectangle([i * w + 8, 8, i * w + 280, 34], fill=(10, 12, 18))
        dr.text((i * w + 14, 14), lbl, fill=(244, 244, 248))
    sheet_path = comp_dir / "01_part01_storyboard_strip.png"
    strip.save(sheet_path)

    # Save reusable Radawn blend world & Stage Inspector report
    blend_path = BUILD_DIR / "radawn_ep01_part01.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    insp = inspect_stage(scene, rendered_paths=[str(p) for _, p in panels], quality="production")

    out_mp4 = BUILD_DIR / ("part01_animatic_540x960.mp4" if tier == "preview_animatic" else "EvenRosesDie_Ep01_Part01_1080x1920.mp4")
    if tier == "final_1080x1920":
        _render_mp4(scene, out_mp4, audio_tl["master_wav"], width=1080, height=1920, samples=4, fps=24, total_dur=total_dur)
    elif tier == "preview_animatic":
        _render_mp4(scene, out_mp4, audio_tl["master_wav"], width=540, height=960, samples=6, fps=24, total_dur=total_dur)

    # Persist Production Manifests (§16)
    (BUILD_DIR / "part01_production_report.json").write_text(
        json.dumps({
            "episode": "Episode 01 — The Thorns Beneath the Crown",
            "part": "Part 01 — Beneath the Light",
            "tier": tier,
            "mp4_path": str(out_mp4) if tier != "keyframes_only" else None,
            "blend_path": str(blend_path),
            "storyboard_sheet": str(sheet_path),
            "audio_timeline": audio_tl,
            "rig_audit": cast_info["rig_audit"],
            "inspector_report": insp,
            "slavic_textures_indexed": world_assets["slavic_tex_count"],
        }, indent=2),
        encoding="utf-8",
    )
    return str(sheet_path if tier == "keyframes_only" else out_mp4)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", choices=("keyframes_only", "preview_animatic", "final_1080x1920"), default="keyframes_only")
    args = ap.parse_args()
    print("PRODUCED:", produce_part01(tier=args.tier))
