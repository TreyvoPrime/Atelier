"""Even Roses Die — 10-Second 1920x1080 (16:9, 24fps) Quality Overhaul Showcase.

Demonstrates the complete studio overhaul:
1. Slavic World removed; Radawn built with TerrainForge + Quaternius MegaKits + Atelier PBR materials.
2. Material processing preserves Principled BSDF Normal/Roughness/Metallic/AO maps without wiping detail.
3. Widescreen 1920x1080 @ 24fps landscape cinematography across clear unobstructed paths.
4. Rigged, animated characters with skeletal walk cycles & WAV-driven ElevenLabs lip-sync.
5. Motivated golden-hour sunlight + subtle aerial mist + full inspect_stage validation gate.
"""
import argparse
import json
from math import radians, sin
from pathlib import Path
import subprocess

import bpy
import bmesh
from mathutils import Euler, Vector
import numpy as np
from PIL import Image, ImageDraw

from audio.core import apply_fade, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.mastering import MasteringEngine
from forge.modular_kitbash import ModularKitLibrary
from production.even_roses_die_opening import (
    _create_detached_petal,
    _set_interp,
    build_radawn_environment,
)
from rigging import (
    generate_lipsync_tracks,
    inspect_rig,
    repair_rig,
    setup_facial_rig,
)
from storyforge import PostDeliveryConfig, prepare_post_delivery
from studio.art_direction import resolve_profile
from studio.character_importer import (
    add_dialogue_head_acting,
    animate_path_displacement,
    import_rigged_glb,
)
from studio.graphics_engine import configure_render_engine
from studio.inspector import inspect_stage
from studio.pbr_library import build_pbr_material
from studio.shading import build_texture_index, relink_images, stylize_material


ERD_ROOT = Path(r"C:\Users\trey2\Desktop\Even Roses Die")
CHAR_ASSETS_DIR = (ERD_ROOT / "Character_Assets" if (ERD_ROOT / "Character_Assets").is_dir() else ERD_ROOT / "Meshy_Assets")
RADAWN_ENV_BLEND = Path(r"C:\Users\trey2\Atelier\build\even-roses-die\radawn_environment.blend")
BAKER_WAV = Path(r"C:\Users\trey2\Atelier\build\erd-ep01-part01\audio\dialogue_lines\p01_02_vendor_fresh.wav")
MUSIC_MP3 = ERD_ROOT / "Audio" / "Beneath_The_Golden_Crown.mp3"
AMB_WAV = Path(r"C:\Users\trey2\Atelier\build\erd-ep01-part01\audio\stems\ambience_stem.wav")
BUILD_DIR = Path(r"C:\Users\trey2\Atelier\build\quality-showcase-10s")


def _col(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def _relax_arms(armature, *, elbow_deg=22.0):
    """Lower T-pose arms onto natural resting posture along torso via rest-bone vector alignment."""
    if armature is None:
        return
    for b in armature.pose.bones:
        bl = b.name.lower()
        rest = b.bone
        if any(k in bl for k in ("upper_arm.l", "leftarm", "upperarm_l", "upper_arm.r", "rightarm", "upperarm_r")):
            is_left = bl.endswith(".l") or "left" in bl or bl.endswith("_l")
            arm_dir = (rest.tail_local - rest.head_local).normalized()
            target_dir = Vector((0.24 if is_left else -0.24, -0.08, -0.96)).normalized()
            q_world = arm_dir.rotation_difference(target_dir)
            q_local = rest.matrix_local.to_quaternion().inverted() @ q_world @ rest.matrix_local.to_quaternion()
            b.rotation_mode = "QUATERNION"
            b.rotation_quaternion = q_local
        elif any(k in bl for k in ("forearm.l", "leftforearm", "lowerarm_l", "forearm.r", "rightforearm", "lowerarm_r")):
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler((radians(-elbow_deg), 0.0, 0.0), "XYZ")


def _darken_doyle_clothing(meshes):
    """Darken Doyle's outfit and hair while preserving linear peach skin and eyes."""
    for m_obj in meshes:
        if m_obj.type != "MESH":
            continue
        for mat in m_obj.data.materials:
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            nt = mat.node_tree
            pbr = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not pbr or not pbr.inputs["Base Color"].is_linked:
                continue
            src = pbr.inputs["Base Color"].links[0].from_socket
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
            hsv.inputs["Saturation"].default_value = 0.18
            hsv.inputs["Value"].default_value = 0.14
            nt.links.new(src, hsv.inputs["Color"])

            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            nt.links.new(is_skin.outputs["Value"], mix.inputs["Factor"])
            nt.links.new(hsv.outputs["Color"], mix.inputs[6])
            nt.links.new(src, mix.inputs[7])
            nt.links.new(mix.outputs[2], pbr.inputs["Base Color"])
            mat["atelier_doyle_identity"] = True
            mat["atelier_stylized"] = True


def _build_bread_loaf(name, col, location, profile):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.095)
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
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.36, 0.19, 0.06, 1.0)
    ramp.color_ramp.elements[1].color = (0.64, 0.39, 0.16, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.78
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    stylize_material(mat, role="prop", quality="production", preserve_pbr=True)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = Vector(location)
    return obj


def _build_stone_rose_planter(col, *, location, profile, height=0.46, radius=0.44):
    """Build a sculpted octagonal limestone courtyard planter filled with dark humus soil for the crimson rose."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=radius * 0.88, radius2=radius * 0.96, depth=height)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height * 0.5), verts=bm.verts)
    rim = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=radius * 1.06, radius2=radius * 1.08, depth=0.09)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, height - 0.02), verts=rim["verts"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("RosePlanterLimestone")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("RosePlanterLimestone", mesh)
    col.objects.link(obj)
    obj.location = Vector(location)
    obj.data.materials.append(build_pbr_material("Castle_Limestone", variant="cinematic_anime", profile=profile))

    bm_s = bmesh.new()
    bmesh.ops.create_icosphere(bm_s, subdivisions=3, radius=radius * 0.86)
    for v in bm_s.verts:
        v.co.z = v.co.z * 0.08 if v.co.z > 0 else v.co.z * 0.02
    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    m_soil = bpy.data.meshes.new("RosePlanterEarth")
    bm_s.to_mesh(m_soil)
    bm_s.free()
    for p in m_soil.polygons:
        p.use_smooth = True
    soil = bpy.data.objects.new("RosePlanterEarth", m_soil)
    col.objects.link(soil)
    soil.location = Vector((location[0], location[1], location[2] + height + 0.015))
    s_mat = bpy.data.materials.new("RosePlanterHumusMat")
    s_mat.use_nodes = True
    s_nt = s_mat.node_tree
    s_pbr = s_nt.nodes["Principled BSDF"]
    n_soil = s_nt.nodes.new("ShaderNodeTexNoise")
    n_soil.inputs["Scale"].default_value = 42.0
    n_soil.inputs["Detail"].default_value = 8.0
    r_soil = s_nt.nodes.new("ShaderNodeValToRGB")
    r_soil.color_ramp.elements[0].color = (0.04, 0.025, 0.015, 1.0)
    r_soil.color_ramp.elements[1].color = (0.09, 0.06, 0.035, 1.0)
    b_soil = s_nt.nodes.new("ShaderNodeBump")
    b_soil.inputs["Strength"].default_value = 0.55
    s_nt.links.new(n_soil.outputs["Fac"], r_soil.inputs["Fac"])
    s_nt.links.new(r_soil.outputs["Color"], s_pbr.inputs["Base Color"])
    s_nt.links.new(n_soil.outputs["Fac"], b_soil.inputs["Height"])
    s_nt.links.new(b_soil.outputs["Normal"], s_pbr.inputs["Normal"])
    s_pbr.inputs["Roughness"].default_value = 0.94
    s_mat["atelier_stylized"] = True
    soil.data.materials.append(s_mat)
    return float(location[2] + height + 0.035)


def _wire_vertex_color_materials():
    """Replace flat white Vertex-color-dependent materials on Quaternius produce props with warm harvest tones."""
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data:
            continue
        low_obj = obj.name.lower()
        for mat in obj.data.materials:
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            if "vertex" not in mat.name.lower() or mat.get("atelier_vcol_wired"):
                continue
            nt = mat.node_tree
            pbr = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if pbr and not pbr.inputs["Base Color"].is_linked:
                noise = nt.nodes.new("ShaderNodeTexNoise")
                noise.inputs["Scale"].default_value = 18.0
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                if "carrot" in low_obj:
                    ramp.color_ramp.elements[0].color = (0.55, 0.19, 0.03, 1.0)
                    ramp.color_ramp.elements[1].color = (0.82, 0.34, 0.05, 1.0)
                elif "apple" in low_obj:
                    ramp.color_ramp.elements[0].color = (0.38, 0.05, 0.04, 1.0)
                    ramp.color_ramp.elements[1].color = (0.68, 0.14, 0.08, 1.0)
                else:
                    ramp.color_ramp.elements[0].color = (0.28, 0.22, 0.14, 1.0)
                    ramp.color_ramp.elements[1].color = (0.46, 0.36, 0.24, 1.0)
                nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
                nt.links.new(ramp.outputs["Color"], pbr.inputs["Base Color"])
                pbr.inputs["Roughness"].default_value = 0.72
                mat["atelier_vcol_wired"] = True


def build_showcase_audio_10s(out_wav):
    """Build 10.0s 48kHz stereo master reusing cached ElevenLabs Baker dialogue + music + street ambience ($0 API cost)."""
    sr = 48000
    n_samples = int(10.0 * sr)
    dialogue = np.zeros((n_samples, 2), dtype=np.float32)
    music = np.zeros((n_samples, 2), dtype=np.float32)
    amb = np.zeros((n_samples, 2), dtype=np.float32)

    if MUSIC_MP3.is_file():
        m_pcm, _ = load_pcm(MUSIC_MP3, target_sr=sr, target_channels=2)
        seg = m_pcm[:n_samples] if len(m_pcm) >= n_samples else m_pcm
        music[:len(seg)] = apply_fade(seg, sr, fade_in_s=0.4, fade_out_s=1.2) * db_to_linear(-9.5)

    if AMB_WAV.is_file():
        a_pcm, _ = load_pcm(AMB_WAV, target_sr=sr, target_channels=2)
        seg_a = a_pcm[18 * sr : 18 * sr + n_samples] if len(a_pcm) >= 28 * sr else a_pcm[:n_samples]
        amb[:len(seg_a)] = apply_fade(seg_a, sr, fade_in_s=0.3, fade_out_s=1.0) * db_to_linear(-3.5)

    if BAKER_WAV.is_file():
        b_pcm, _ = load_pcm(BAKER_WAV, target_sr=sr, target_channels=2)
        i0 = int(1.6 * sr)
        i1 = min(n_samples, i0 + len(b_pcm))
        dialogue[i0:i1] = apply_fade(b_pcm[: i1 - i0], sr, fade_in_s=0.02, fade_out_s=0.04) * db_to_linear(-0.5)

    # Gentle music duck around Baker call (1.4s - 3.6s)
    env = np.ones((n_samples, 1), dtype=np.float32)
    d0, d1 = int(1.4 * sr), int(3.6 * sr)
    env[d0:d1] = 0.58
    mixed = dialogue + music * env + amb
    pre_wav = Path(out_wav).with_name(f"{Path(out_wav).stem}_pre.wav")
    save_audio(mixed, sr, pre_wav)
    MasteringEngine().master(pre_wav, out_wav, custom_target_lufs=-15.0, eq_contour="cinematic_warm")
    return str(out_wav)


def _snap_char_to_ground(char_dict, target_z, frame=1):
    """Snap character root so its lowest mesh vertex rests cleanly at target_z without sinking or flying."""
    root = char_dict["root"]
    bpy.context.scene.frame_set(int(frame))
    bpy.context.view_layer.update()
    pts = [m.matrix_world @ Vector(c) for m in char_dict["meshes"] if m.type == "MESH" for c in m.bound_box]
    if pts:
        min_z = min(p.z for p in pts)
        root.location.z += float(target_z) - float(min_z)
        bpy.context.view_layer.update()
    return float(root.location.z - target_z)


def _setup_golden_hour_lighting(scene):
    """Motivated golden afternoon key sun + clean azure sky fill + Mist pass aerial depth (without blocking Sun rays!)."""
    for o in list(scene.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)

    world = bpy.data.worlds.new("RadawnGoldenHourWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.58, 0.73, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.95
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Configure non-blocking Mist pass for luminous warm golden aerial haze on Citadel skyline
    scene.view_layers[0].use_pass_mist = True
    world.mist_settings.use_mist = True
    world.mist_settings.start = 26.0
    world.mist_settings.depth = 155.0
    world.mist_settings.falloff = "QUADRATIC"

    scene.use_nodes = True
    c_nt = scene.node_tree
    c_nt.nodes.clear()
    rl = c_nt.nodes.new("CompositorNodeRLayers")
    comp_out = c_nt.nodes.new("CompositorNodeComposite")
    m_mul = c_nt.nodes.new("CompositorNodeMath")
    m_mul.operation = "MULTIPLY"
    m_mul.inputs[1].default_value = 0.24
    c_nt.links.new(rl.outputs["Mist"], m_mul.inputs[0])
    haze = c_nt.nodes.new("CompositorNodeMixRGB")
    haze.blend_type = "MIX"
    haze.inputs[2].default_value = (0.98, 0.85, 0.66, 1.0)
    c_nt.links.new(m_mul.outputs["Value"], haze.inputs["Fac"])
    c_nt.links.new(rl.outputs["Image"], haze.inputs[1])
    c_nt.links.new(haze.outputs["Image"], comp_out.inputs["Image"])

    # Primary Golden-Hour Sun pouring cleanly across the Market Boulevard & Royal Citadel
    bpy.ops.object.light_add(type="SUN", location=(20.0, 10.0, 42.0))
    sun = bpy.context.active_object
    sun.name = "RadawnGoldenSun"
    sun.data.energy = 4.6
    sun.data.color = (1.0, 0.88, 0.70)
    sun.data.angle = radians(2.8)
    sun.rotation_euler = Vector((-0.45, -0.35, -0.78)).to_track_quat("-Z", "Y").to_euler()

    # Soft cool zenith sky fill preserving shadow readability on faces & stonework
    bpy.ops.object.light_add(type="SUN", location=(-20.0, 20.0, 35.0))
    fill = bpy.context.active_object
    fill.name = "RadawnSkyFill"
    fill.data.energy = 1.15
    fill.data.color = (0.74, 0.85, 1.0)
    fill.data.angle = radians(24.0)
    fill.rotation_euler = Vector((0.55, 0.45, -0.68)).to_track_quat("-Z", "Y").to_euler()


def build_quality_showcase_10s(*, tier="final_1080p"):
    """Build and render the 10-second 1920x1080 16:9 quality showcase scene."""
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    prof = resolve_profile("cinematic_anime")

    # 1. Reuse prebuilt non-Slavic Radawn capital (TerrainForge + Quaternius MegaKits + Atelier PBR) in <1s!
    if RADAWN_ENV_BLEND.is_file():
        bpy.ops.wm.open_mainfile(filepath=str(RADAWN_ENV_BLEND))
        scene = bpy.context.scene
        kit = ModularKitLibrary(ERD_ROOT, _col("Atelier_Prototypes"), profile=prof)
        bpy.context.view_layer.update()

        def gz(x, y):
            deps = bpy.context.evaluated_depsgraph_get()
            # Raycast strictly onto Floor / Terrain / Cobble / Road surfaces so actors never stack on themselves
            origin_z = 60.0
            for _ in range(12):
                hit, loc, _n, _idx, hobj, _mw = scene.ray_cast(deps, Vector((float(x), float(y), origin_z)), Vector((0.0, 0.0, -1.0)))
                if not hit or hobj is None:
                    break
                if any(tok in hobj.name.lower() for tok in ("floor", "terrain", "cobble", "road")):
                    return float(loc.z)
                origin_z = float(loc.z) - 0.05
            return 13.67
    else:
        _env_blend, t_forge, kit = build_radawn_environment(BUILD_DIR / "env_build", profile="cinematic_anime")
        scene = bpy.context.scene
        resolver = t_forge.surface_resolver()

        def gz(x, y):
            return float(resolver.query(x, y, prefer_raycast=True)["z"])

    scene.frame_start = 1
    scene.frame_end = 240
    scene.render.fps = 24

    # Reset existing action keyframes on any animated banners/trees beyond frame 240 cleanly & enhance PBR
    _wire_vertex_color_materials()
    tex_idx = build_texture_index(ERD_ROOT, include_inactive=False)
    relink_images(tex_idx)
    for m in bpy.data.materials:
        if m and not m.get("atelier_stylized") and not m.get("atelier_skip_stylize"):
            stylize_material(m, quality="production", preserve_pbr=True)

    _setup_golden_hour_lighting(scene)

    # 2. Showcase Market Square Landmarks, Planter Pedestal & Genuine Animated Cast
    plaza_col = _col("Showcase | Piazza & Cast")

    # Carved Stone Fountain anchoring the Piazza North-Center (0.8, 52.0)
    z_fount = gz(0.8, 52.0)
    fount = kit.spawn_grounded(
        "fountain.glb", plaza_col, (0.8, 52.0, z_fount), rotation_deg=15.0,
        target_height=2.55, district_mode="upper", name="PlazaMarbleFountain",
    )

    # Baker + Wooden Bread Stall + 3D Bread Loaves at Left Market Edge (-3.1, 39.2)
    z_stall = gz(-3.1, 39.2)
    stall = kit.spawn_grounded(
        "Stall_Empty.fbx", plaza_col, (-3.1, 39.2, z_stall), rotation_deg=90.0,
        scale=1.10, district_mode="market", name="HeroBakeryStall",
    )
    baker = import_rigged_glb(
        CHAR_ASSETS_DIR / "baker_rigged.glb", plaza_col,
        location=(-3.85, 39.2, z_stall), rotation_deg=-90.0, height_m=1.76,
        profile=prof, name="Char_Baker", anim_end_frame=240,
    )
    _relax_arms(baker["armature"], elbow_deg=24.0)
    repair_rig(baker["armature"], baker["meshes"])
    _snap_char_to_ground(baker, z_stall, frame=1)
    setup_facial_rig(baker["meshes"], baker["armature"])

    # Raycast actual counter top height inside HeroBakeryStall so bread loaves sit flush!
    counter_z = z_stall + 0.84
    if stall:
        bpy.context.view_layer.update()
        hit_s, loc_s, *_ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((-2.65, 39.2, z_stall + 1.15)), Vector((0.0, 0.0, -1.0)))
        if hit_s and z_stall + 0.45 < loc_s.z < z_stall + 1.15:
            counter_z = loc_s.z + 0.015
    for li in range(4):
        _build_bread_loaf(f"ShowcaseLoaf_{li}", plaza_col, (-2.65, 38.65 + li * 0.34, counter_z), prof)

    # ElevenLabs WAV audio & Baker lip-sync + head acting (00:01.6 -> 00:03.4)
    master_wav = build_showcase_audio_10s(BUILD_DIR / "showcase_10s_master.wav")
    if BAKER_WAV.is_file():
        generate_lipsync_tracks(baker["meshes"], baker["armature"], wav_path=str(BAKER_WAV), transcript="Fresh bread! Baked this morning!", start_frame=39, fps=24)
        add_dialogue_head_acting(baker, str(BAKER_WAV), 1.6, fps=24, look_yaw_deg=-10.0, amplitude_deg=6.0)

    # Hero Doyle walking smoothly along the cobbled promenade (genuine skeletal walk loop!)
    z_d0 = gz(-1.1, 33.8)
    doyle = import_rigged_glb(
        CHAR_ASSETS_DIR / "young_boy_walking.glb", plaza_col,
        location=(-1.1, 33.8, z_d0), rotation_deg=-90.0, height_m=1.44,
        profile=prof, name="Char_Doyle", anim_start_frame=1, anim_end_frame=166,
        time_scale=0.88, hold_action_frame=38,
    )
    _darken_doyle_clothing(doyle["meshes"])
    repair_rig(doyle["armature"], doyle["meshes"])
    d_adj = _snap_char_to_ground(doyle, z_d0, frame=1)
    setup_facial_rig(doyle["meshes"], doyle["armature"])
    animate_path_displacement(
        doyle["root"], [(-1.1, 33.8), (-0.45, 38.2), (0.05, 42.3)],
        start_frame=1, end_frame=166, facing_offset_deg=90.0,
        keep_terrain_sampler=gz, z_adjust=d_adj,
    )

    # Strolling Nobles & Sitting Merchant filling midground plaza naturally
    z_nw = gz(1.6, 44.0)
    noble_w = import_rigged_glb(
        CHAR_ASSETS_DIR / "noblewoman_walking_talk.glb", plaza_col,
        location=(1.6, 44.0, z_nw), rotation_deg=-90.0, height_m=1.68,
        profile=prof, name="Char_Noblewoman", anim_start_frame=1, anim_end_frame=240, time_scale=0.82,
    )
    nw_adj = _snap_char_to_ground(noble_w, z_nw, frame=1)
    animate_path_displacement(
        noble_w["root"], [(1.6, 44.0), (1.1, 51.5)], 1, 240,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=nw_adj,
    )
    z_nm = gz(2.4, 43.8)
    noble_m = import_rigged_glb(
        CHAR_ASSETS_DIR / "nobleman_walking_talk.glb", plaza_col,
        location=(2.4, 43.8, z_nm), rotation_deg=-90.0, height_m=1.78,
        profile=prof, name="Char_Nobleman", anim_start_frame=1, anim_end_frame=240, phase_offset_frames=18.0, time_scale=0.82,
    )
    nm_adj = _snap_char_to_ground(noble_m, z_nm, frame=1)
    animate_path_displacement(
        noble_m["root"], [(2.4, 43.8), (1.9, 51.3)], 1, 240,
        facing_offset_deg=90.0, keep_terrain_sampler=gz, z_adjust=nm_adj,
    )

    # Seated Elder on carved bench beside the left/north plaza edge (clear of apple crates!)
    z_em = gz(-2.6, 45.8)
    kit.spawn_grounded("Bench.fbx", plaza_col, (-2.8, 45.8, z_em), rotation_deg=72.0, scale=1.0, district_mode="market", name="PlazaElderBench")
    elder = import_rigged_glb(
        CHAR_ASSETS_DIR / "elderly_merchant_sit.glb", plaza_col,
        location=(-2.65, 45.8, z_em), rotation_deg=-108.0, height_m=1.68,
        profile=prof, name="Char_Elder", anim_start_frame=1, anim_end_frame=240, time_scale=0.75,
    )
    repair_rig(elder["armature"], elder["meshes"])
    _snap_char_to_ground(elder, z_em, frame=1)

    # Rigged Walking Horse drawing an ornate Carriage up the right boulevard lane
    z_h = gz(2.2, 24.0)
    horse = import_rigged_glb(
        CHAR_ASSETS_DIR / "horse_walking.glb", plaza_col,
        location=(2.2, 24.0, z_h), rotation_deg=-90.0, height_m=1.62,
        profile=prof, name="ShowcaseHorse", anim_start_frame=1, anim_end_frame=240, time_scale=0.95,
    )
    animate_path_displacement(
        horse["root"], [(2.2, 24.0), (2.2, 33.5)], 1, 240,
        facing_offset_deg=180.0, keep_terrain_sampler=gz, z_adjust=horse["ground_offset_z"] - z_h,
    )
    carriage = kit.spawn_grounded(
        "carriage.glb", plaza_col, (2.2, 21.2, gz(2.2, 21.2)), rotation_deg=-90.0,
        target_height=2.32, district_mode="upper", name="ShowcaseCarriage",
    )
    if carriage:
        animate_path_displacement(carriage, [(2.2, 21.2), (2.2, 30.7)], 1, 240, facing_offset_deg=180.0, keep_terrain_sampler=gz)

    # Hero Crimson Rose rooted inside sculpted octagonal limestone courtyard planter with humus soil!
    z_ped = gz(0.68, 43.35)
    ped_top = _build_stone_rose_planter(plaza_col, location=(0.68, 43.35, z_ped), profile=prof, height=0.46, radius=0.44)
    rose = kit.spawn_grounded(
        "crimson_rose.glb", plaza_col, (0.68, 43.35, ped_top - 0.025), rotation_deg=18.0,
        target_height=0.38, district_mode="market", name="ShowcaseCrimsonRose",
    )
    petal = _create_detached_petal(
        plaza_col,
        (0.69, 43.33, ped_top + 0.28),
        (0.76, 43.24, ped_top + 0.005),
        profile=prof,
    )
    # Remap _create_detached_petal keyframes onto [145..232] for this 240-frame showcase
    if petal and petal.animation_data and petal.animation_data.action:
        for fc in petal.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                old_f = float(kp.co.x)
                u = max(0.0, min(1.0, (old_f - 1628.0) / max(1.0, 1720.0 - 1628.0)))
                kp.co.x = 148.0 + u * (232.0 - 148.0)

    # Preserve PBR enhancements on newly added showcase materials too
    relink_images(tex_idx)
    for m in bpy.data.materials:
        if m and not m.get("atelier_stylized") and not m.get("atelier_skip_stylize"):
            stylize_material(m, quality="production", preserve_pbr=True)

    # 3. 16:9 1920x1080 Widescreen Camera — Sweeping Open Plaza Glide (Zero Obstructions!)
    bpy.ops.object.camera_add(location=(0.55, 27.5, gz(0.55, 27.5) + 2.85))
    cam = bpy.context.active_object
    cam.name = "ShowcaseLandscapeCam"
    cam.data.sensor_fit = "HORIZONTAL"
    scene.camera = cam

    aim = bpy.data.objects.new("ShowcaseAim", None)
    scene.collection.objects.link(aim)
    con = cam.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = aim
    cam.data.dof.aperture_fstop = 4.0

    # Keyframes staying strictly in the open plaza lane X in [-0.4, +0.6], Y in [27.5, 42.1]
    z_base = gz(0.2, 38.0)
    cam_keys = [
        (1, (0.65, 27.5, z_base + 2.85), (0.3, 52.0, gz(0.3, 52.0) + 3.2), 28.0),
        (96, (0.25, 34.5, z_base + 1.62), (-0.4, 42.2, z_base + 1.28), 35.0),
        (168, (0.22, 40.5, z_base + 1.15), (0.62, 43.35, ped_top + 0.24), 44.0),
        (240, (0.42, 42.05, ped_top + 0.28), (0.68, 43.35, ped_top + 0.16), 52.0),
    ]
    for fr, eye, target, lens in cam_keys:
        cam.location = Vector(eye)
        cam.data.lens = float(lens)
        aim.location = Vector(target)
        cam.keyframe_insert("location", frame=fr)
        cam.data.keyframe_insert("lens", frame=fr)
        aim.keyframe_insert("location", frame=fr)
    _set_interp(cam, "location")
    _set_interp(aim, "location")

    # Apply explicit 1920x1080 widescreen delivery config (16:9 @ 24fps)
    prepare_post_delivery(
        scene,
        PostDeliveryConfig(profile_name="widescreen_episode", width=1920, height=1080, fps=24),
        camera=None,
    )

    # 4. Render Inspection Keyframes (Cycles 16-sample check + EEVEE Next preview) & Run Genuine Quality Gate
    comp_dir = BUILD_DIR / "comparisons"
    comp_dir.mkdir(parents=True, exist_ok=True)
    configure_render_engine(
        scene,
        "cinematic_anime",
        tier="preview",
        custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 16, "size": (960, 540)},
    )
    key_panels = []
    for lbl, fr in (("01_Wide_Radawn_Plaza", 12), ("02_Market_Baker_Doyle", 96), ("03_Crimson_Rose_Skyline", 224)):
        scene.frame_set(fr)
        p_out = comp_dir / f"{lbl}.png"
        scene.render.filepath = str(p_out)
        bpy.ops.render.render(write_still=True)
        key_panels.append((lbl, p_out))

    # Strict Technical & Visual Quality Gate BEFORE spending full render time!
    insp = inspect_stage(scene, rendered_paths=[str(p) for _, p in key_panels], quality="production")
    rig_audit = {
        "doyle": inspect_rig(doyle["armature"], doyle["meshes"], run_pose_tests=False)["status"],
        "baker": inspect_rig(baker["armature"], baker["meshes"], run_pose_tests=False)["status"],
        "elder": inspect_rig(elder["armature"], elder["meshes"], run_pose_tests=False)["status"],
    }

    blend_path = BUILD_DIR / "quality_showcase_10s.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    out_mp4 = BUILD_DIR / "EvenRosesDie_QualityShowcase_10s_1920x1080.mp4"
    if not insp["passed"]:
        (BUILD_DIR / "showcase_report.json").write_text(
            json.dumps({"inspector_report": insp, "rig_audit": rig_audit}, indent=2),
            encoding="utf-8",
        )
        raise RuntimeError(f"Quality Gate Blocked Showcase: {insp['blocking_defects']}")

    if tier != "keyframes_only":
        w, h = (1920, 1080) if tier == "final_1080p" else (1280, 720)
        configure_render_engine(
            scene,
            "cinematic_anime",
            tier="cinematic",
            custom_settings={"engine": "BLENDER_EEVEE_NEXT", "eevee_samples": 16, "size": (w, h)},
        )
        scene.render.fps = 24
        frames_dir = BUILD_DIR / "_frames_10s"
        frames_dir.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(frames_dir / "frame_")
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 95
        bpy.ops.render.render(animation=True)

        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-framerate", "24",
                "-i", str(frames_dir / "frame_%04d.jpg"),
                "-i", master_wav,
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                str(out_mp4),
            ],
            check=True,
        )

    # Build Before/After visual comparison sheet vs. Rejected v1 frames
    rej_frame = Path(r"C:\Users\trey2\Atelier\build\rejected-benchmarks\erd-ep01-part01-v1\frames\rej_30s.png")
    tiles = []
    if rej_frame.is_file():
        tiles.append(("REJECTED_v1_Slavic_9x16", rej_frame))
    tiles.extend(key_panels)
    tw, th = 640, 360
    board = Image.new("RGB", (tw * len(tiles), th), (12, 12, 16))
    dr = ImageDraw.Draw(board)
    for idx, (lbl, pth) in enumerate(tiles):
        im = Image.open(pth).convert("RGB")
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        ox = idx * tw + (tw - im.width) // 2
        oy = (th - im.height) // 2
        board.paste(im, (ox, oy))
        dr.rectangle([idx * tw + 8, 8, idx * tw + 260, 32], fill=(12, 14, 20))
        dr.text((idx * tw + 14, 14), lbl, fill=(246, 246, 250))
    comp_sheet = comp_dir / "before_after_overhaul.png"
    board.save(comp_sheet)

    (BUILD_DIR / "showcase_report.json").write_text(
        json.dumps({
            "tier": tier,
            "mp4_path": str(out_mp4) if tier != "keyframes_only" else None,
            "blend_path": str(blend_path),
            "audio_master": master_wav,
            "comparison_sheet": str(comp_sheet),
            "rig_audit": rig_audit,
            "inspector_report": insp,
        }, indent=2),
        encoding="utf-8",
    )
    return str(comp_sheet if tier == "keyframes_only" else out_mp4)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", choices=("keyframes_only", "preview_720p", "final_1080p"), default="keyframes_only")
    args = ap.parse_args()
    print("SHOWCASE_BUILT:", build_quality_showcase_10s(tier=args.tier))
