"""The Kingdom Awakens (Radawn, Rexsomian) — 15s (360 frames @ 24fps, 1920x1080) Multi-Forge Cinematic Production."""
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

from audio.ambience import synthesize_ambience_bed
from audio.core import apply_fade, db_to_linear, ensure_stereo, load_pcm, save_audio
from audio.engine import AudioForge
from audio.music import MusicCueSheet, synthesize_underscore_stem
from forge.components import _create_box_part, _finalize_bmesh
from forge.engine import ArchitectureForge, _ensure_collection
from forge.inputs import create_from_template
from geometry.importers import load_objects
from interior.assets import discover_external_prop_paths
from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.material_studio import apply_material_profile, classify_material_class, create_material
from studio.shading import build_texture_index, relink_images
from terrain.engine import TerrainForge
from terrain.integration import TerrainFieldSource
from terrain.spec import TerrainSpec


def _set_smooth_fcurve(obj, data_path, index=-1):
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == data_path and (index == -1 or fc.array_index == index):
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"


def _set_linear_fcurve(obj, data_path):
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


def _load_clean_prop(filepath, collection, location, rotation_deg=0.0, scale=1.0, profile=None, name=None, tex_index=None):
    """Import an external FBX/GLB prop, normalize bottom-center, stylize, and place cleanly."""
    before = set(bpy.data.objects)
    objs = load_objects(filepath)
    meshes = [o for o in objs if o.type == "MESH"]
    if tex_index:
        relink_images(tex_index, extra_dirs=(filepath.parent, filepath.parent.parent / "Textures"))
    anchor = bpy.data.objects.new(name or filepath.stem, None)
    collection.objects.link(anchor)
    anchor.location = location
    anchor.rotation_euler.z = radians(rotation_deg)
    anchor.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else tuple(scale)

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_z = min((p.z for p in pts), default=0.0)
    cx = 0.5 * (min((p.x for p in pts), default=0.0) + max((p.x for p in pts), default=0.0))
    cy = 0.5 * (min((p.y for p in pts), default=0.0) + max((p.y for p in pts), default=0.0))

    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
        if o.parent is None:
            o.parent = anchor
            o.location.x -= cx
            o.location.y -= cy
            o.location.z -= min_z
        if o.type == "MESH" and profile is not None:
            for m in o.data.materials:
                if m is not None:
                    apply_material_profile(m, profile=profile, mat_class=classify_material_class(m.name), quality="preview")
    return anchor, meshes


def _build_stylized_citizen(name, collection, *, palette_robe=(0.48, 0.14, 0.18, 1.0), palette_hair=(0.24, 0.16, 0.12, 1.0), skin_color=(0.88, 0.72, 0.62, 1.0), trim_color=(0.78, 0.62, 0.28, 1.0), profile=None, is_elder=False, height_m=1.70):
    """Build an articulated, smoothly beveled stylized 3D anime citizen or merchant with anime eyes, hair, and layered attire."""
    sc = height_m / 1.70
    mat_skin = create_material(f"{name}_Skin", "skin", skin_color, profile)
    mat_robe = create_material(f"{name}_Cloth", "cloth", palette_robe, profile)
    mat_hair = create_material(f"{name}_Hair", "hair", palette_hair, profile)
    mat_trim = create_material(f"{name}_Trim", "leather", trim_color, profile)
    mat_eye = create_material(f"{name}_Eye", "cloth", (0.12, 0.16, 0.24, 1.0), profile)

    root = bpy.data.objects.new(name, None)
    collection.objects.link(root)

    def make_part(pname, boxes, mat_list, pivot_pos, parent_obj, bevel_amt=0.018):
        bm = bmesh.new()
        for center, size, mi in boxes:
            _create_box_part(bm, center, size, mi)
        if bevel_amt > 0.0 and bm.edges:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_amt * sc, segments=2, affect="EDGES", clamp_overlap=True)
        obj = _finalize_bmesh(bm, f"{name}_{pname}", collection, mat_list, location=pivot_pos, role="character_part")
        obj.parent = parent_obj
        for p in obj.data.polygons:
            p.use_smooth = True
        return obj

    # Torso / Layered Tunic / Collar & Belt (origin at hips ~0.86m)
    torso_boxes = [
        ((0, 0, 0.24 * sc), (0.34 * sc, 0.20 * sc, 0.46 * sc), 0),
        ((0, 0, 0.04 * sc), (0.36 * sc, 0.22 * sc, 0.10 * sc), 1),  # waist sash / belt
        ((0, -0.05 * sc, 0.37 * sc), (0.38 * sc, 0.16 * sc, 0.15 * sc), 1),  # shawl / lapel collar
        ((0, 0, -0.07 * sc), (0.37 * sc, 0.24 * sc, 0.22 * sc), 0),  # tunic skirt tails
    ]
    torso = make_part("Torso", torso_boxes, [mat_robe, mat_trim], (0, 0, 0.86 * sc), root, bevel_amt=0.024)

    # Articulated Anime Head: rounded skull sphere + jaw + anime eyes/brows + styled hair
    bm_h = bmesh.new()
    # Smooth skull + tapered chin
    bmesh.ops.create_uvsphere(bm_h, u_segments=14, v_segments=10, radius=0.115 * sc)
    for v in bm_h.verts:
        v.co.y *= 1.04
        v.co.z = v.co.z * 1.15 + 0.13 * sc
        if v.co.z < 0.09 * sc:
            v.co.x *= 0.80
            v.co.y *= 0.84
    for f in bm_h.faces:
        f.material_index = 0
    # Eyes + expressive brows + subtle nose bridge (-Y is forward face)
    eye_z = 0.125 * sc
    brow_z = 0.160 * sc if not is_elder else 0.150 * sc
    _create_box_part(bm_h, (-0.044 * sc, -0.108 * sc, eye_z), (0.028 * sc, 0.014 * sc, 0.032 * sc), 2)
    _create_box_part(bm_h, (0.044 * sc, -0.108 * sc, eye_z), (0.028 * sc, 0.014 * sc, 0.032 * sc), 2)
    _create_box_part(bm_h, (-0.044 * sc, -0.112 * sc, brow_z), (0.038 * sc, 0.012 * sc, 0.010 * sc), 1)
    _create_box_part(bm_h, (0.044 * sc, -0.112 * sc, brow_z), (0.038 * sc, 0.012 * sc, 0.010 * sc), 1)
    # Hair cap & side locks (smooth rounded sphere crown + layered locks)
    res_hair = bmesh.ops.create_uvsphere(bm_h, u_segments=14, v_segments=8, radius=0.126 * sc)
    for v in res_hair["verts"]:
        v.co.y = v.co.y * 1.10 + 0.015 * sc
        v.co.z = v.co.z * 1.08 + 0.165 * sc
        if v.co.z < 0.145 * sc and v.co.y < -0.02 * sc:
            v.co.z = 0.145 * sc
    for f in bm_h.faces:
        if all(v in res_hair["verts"] for v in f.verts):
            f.material_index = 1
    _create_box_part(bm_h, (0, 0.095 * sc, 0.095 * sc), (0.21 * sc, 0.08 * sc, 0.19 * sc), 1)
    _create_box_part(bm_h, (-0.105 * sc, -0.015 * sc, 0.105 * sc), (0.04 * sc, 0.11 * sc, 0.16 * sc), 1)
    _create_box_part(bm_h, (0.105 * sc, -0.015 * sc, 0.105 * sc), (0.04 * sc, 0.11 * sc, 0.16 * sc), 1)
    if is_elder:
        _create_box_part(bm_h, (0, -0.105 * sc, 0.038 * sc), (0.11 * sc, 0.045 * sc, 0.10 * sc), 1)
        _create_box_part(bm_h, (0, -0.112 * sc, 0.068 * sc), (0.09 * sc, 0.025 * sc, 0.022 * sc), 1)
    head = _finalize_bmesh(bm_h, f"{name}_Head", collection, [mat_skin, mat_hair, mat_eye], location=(0, 0, 0.49 * sc), role="character_part")
    head.parent = torso
    for p in head.data.polygons:
        p.use_smooth = True

    # Tapered Sleeves + Hands + Boots
    arm_l = make_part("ArmL", [((0, 0, -0.22 * sc), (0.105 * sc, 0.105 * sc, 0.44 * sc), 0), ((0, 0, -0.47 * sc), (0.075 * sc, 0.075 * sc, 0.09 * sc), 1)], [mat_robe, mat_skin], (-0.22 * sc, 0, 0.43 * sc), torso, bevel_amt=0.020)
    arm_r = make_part("ArmR", [((0, 0, -0.22 * sc), (0.105 * sc, 0.105 * sc, 0.44 * sc), 0), ((0, 0, -0.47 * sc), (0.075 * sc, 0.075 * sc, 0.09 * sc), 1)], [mat_robe, mat_skin], (0.22 * sc, 0, 0.43 * sc), torso, bevel_amt=0.020)

    leg_l = make_part("LegL", [((0, 0, -0.32 * sc), (0.125 * sc, 0.135 * sc, 0.64 * sc), 0), ((0, -0.025 * sc, -0.73 * sc), (0.125 * sc, 0.19 * sc, 0.18 * sc), 1)], [mat_robe, mat_trim], (-0.095 * sc, 0, 0.84 * sc), root, bevel_amt=0.020)
    leg_r = make_part("LegR", [((0, 0, -0.32 * sc), (0.125 * sc, 0.135 * sc, 0.64 * sc), 0), ((0, -0.025 * sc, -0.73 * sc), (0.125 * sc, 0.19 * sc, 0.18 * sc), 1)], [mat_robe, mat_trim], (0.095 * sc, 0, 0.84 * sc), root, bevel_amt=0.020)

    return {"root": root, "torso": torso, "head": head, "arm_l": arm_l, "arm_r": arm_r, "leg_l": leg_l, "leg_r": leg_r}


def _animate_walk_cycle(parts, start_pos, end_pos, start_f, end_f, *, stride_cycles=5.0, facing_deg=None):
    """Animate walking displacement + alternating arm/leg swing across keyframes."""
    root = parts["root"]
    dx, dy = end_pos[0] - start_pos[0], end_pos[1] - start_pos[1]
    yaw = radians(facing_deg) if facing_deg is not None else atan2(dy, dx) + pi * 0.5
    root.rotation_euler.z = yaw
    root.location = start_pos
    root.keyframe_insert("location", frame=start_f)
    root.location = end_pos
    root.keyframe_insert("location", frame=end_f)
    _set_linear_fcurve(root, "location")

    steps = int(stride_cycles * 4) + 1
    for i in range(steps):
        fr = int(round(start_f + (end_f - start_f) * (i / max(1, steps - 1))))
        phase = (i / max(1, steps - 1)) * stride_cycles * 2.0 * pi
        sw = sin(phase)
        parts["leg_l"].rotation_euler.x = radians(26.0 * sw)
        parts["leg_r"].rotation_euler.x = radians(-26.0 * sw)
        parts["arm_l"].rotation_euler.x = radians(-18.0 * sw)
        parts["arm_r"].rotation_euler.x = radians(18.0 * sw)
        parts["torso"].location.z = 0.86 + 0.025 * abs(sw)
        parts["torso"].keyframe_insert("location", frame=fr)
        for p in (parts["leg_l"], parts["leg_r"], parts["arm_l"], parts["arm_r"]):
            p.keyframe_insert("rotation_euler", frame=fr)


def _build_soaring_birds(collection, center_xyz=(0.0, 48.0, 24.0), count=7, frame_end=360, profile=None):
    """Create articulated wing-flapping bird flock gliding smoothly over Radawn's rooftops."""
    mat_bird = create_material("Radawn_BirdPlumage", "cloth", (0.18, 0.20, 0.26, 1.0), profile)
    rng = Random(404)
    birds = []
    for i in range(count):
        anchor = bpy.data.objects.new(f"Bird_{i:02d}", None)
        collection.objects.link(anchor)

        bm_body = bmesh.new()
        _create_box_part(bm_body, (0, 0, 0), (0.14, 0.36, 0.10), 0)
        body = _finalize_bmesh(bm_body, f"BirdBody_{i:02d}", collection, [mat_bird], role="bird")
        body.parent = anchor

        wings = []
        for side, wname in ((-1, "WL"), (1, "WR")):
            bm_w = bmesh.new()
            _create_box_part(bm_w, (side * 0.26, 0.02, 0.0), (0.52, 0.22, 0.03), 0)
            wo = _finalize_bmesh(bm_w, f"Bird{wname}_{i:02d}", collection, [mat_bird], role="bird_wing")
            wo.parent = anchor
            wings.append((side, wo))

        rad = rng.uniform(10.0, 24.0)
        alt = center_xyz[2] + rng.uniform(-2.0, 6.5)
        phase0 = rng.uniform(0.0, 2.0 * pi)
        spd = rng.uniform(0.85, 1.25)

        for fr in range(1, frame_end + 1, 6):
            t = (fr - 1) / 24.0
            ang = phase0 + t * 0.42 * spd
            bx = center_xyz[0] + rad * cos(ang)
            by = center_xyz[1] + rad * sin(ang) * 0.75
            bz = alt + 0.9 * sin(t * 1.1 + phase0)
            anchor.location = (bx, by, bz)
            anchor.rotation_euler.z = ang + pi * 0.5
            anchor.keyframe_insert("location", frame=fr)
            anchor.keyframe_insert("rotation_euler", frame=fr)
            flap = sin(t * 9.5 + phase0 * 2.0) * radians(28.0)
            for side, wo in wings:
                wo.rotation_euler.y = side * flap
                wo.keyframe_insert("rotation_euler", frame=fr)
        birds.append(anchor)
    return birds


def _build_cloud_deck(collection, profile=None):
    """Build soft fluffy morning anime clouds catching warm sunlight along the sky."""
    mat_cloud = create_material("Morning_Clouds", "cloth", (1.0, 0.98, 0.95, 1.0), profile)
    rng = Random(808)
    clouds = []
    for i in range(11):
        bm = bmesh.new()
        for k in range(5):
            bm_sub = bmesh.new()
            bmesh.ops.create_uvsphere(bm_sub, u_segments=12, v_segments=8, radius=rng.uniform(4.2, 7.5))
            ox = k * 5.2 - 10.4 + rng.uniform(-1.2, 1.2)
            oy = rng.uniform(-2.4, 2.4)
            oz = rng.uniform(-0.8, 2.2) - abs(k - 2) * 0.6
            for v in bm_sub.verts:
                v.co.x = v.co.x * 1.45 + ox
                v.co.y = v.co.y * 0.95 + oy
                v.co.z = v.co.z * 0.58 + oz
                bm.verts.new(v.co)
            bm_sub.free()
        # Use clean smooth puffy convex icosphere clusters directly in bm
        bm.clear()
        for k in range(5):
            res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=rng.uniform(4.0, 6.8))
            ox = k * 4.8 - 9.6 + rng.uniform(-1.0, 1.0)
            oy = rng.uniform(-2.0, 2.0)
            oz = rng.uniform(-0.6, 1.9) - abs(k - 2) * 0.5
            for v in res["verts"]:
                v.co.x = v.co.x * 1.4 + ox
                v.co.y = v.co.y * 0.9 + oy
                v.co.z = v.co.z * 0.52 + oz
        co = _finalize_bmesh(bm, f"MorningCloud_{i:02d}", collection, [mat_cloud], location=(rng.uniform(-110.0, 110.0), rng.uniform(135.0, 200.0), rng.uniform(42.0, 68.0)), smooth=True, role="cloud")
        co.keyframe_insert("location", frame=1)
        co.location.x += 5.5
        co.keyframe_insert("location", frame=360)
        _set_linear_fcurve(co, "location")
        clouds.append(co)
    return clouds


def _setup_morning_sky_and_compositor(scene, profile, cam_obj):
    """Configure pale morning sky gradient, LightingDirector sunrise rig, sky-preserving mist haze, and Fade-In/Cut-to-Black."""
    configure_render_engine(scene, profile, tier="preview")
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 360
    scene.eevee.taa_render_samples = 12
    scene.eevee.use_raytracing = False

    # 1. Build LightingDirector rig FIRST (so our gradient world sky below is NOT overwritten!)
    director = LightingDirector(scene)
    director.build_rig("RadawnMorningRig", mode="exterior_golden_hour", profile=profile, camera=cam_obj, clear_others=True)
    sun = bpy.data.objects.get("RadawnMorningRig_Key")
    if sun and sun.data:
        sun.data.energy = 5.6
        sun.data.angle = radians(2.0)
        sun.data.color = (1.0, 0.93, 0.82)
        sun.rotation_euler = Vector((-0.56, -0.48, -0.48)).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.objects.get("RadawnMorningRig_Fill")
    if fill and fill.data:
        fill.data.energy *= 0.28

    # 2. Pale Morning Sky via Nishita physical sky shader (clear blue zenith + pale sunrise horizon, controlled bounce)
    world = scene.world or bpy.data.worlds.new("RadawnMorningSky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = radians(20.0)
    sky.sun_rotation = radians(38.0)
    sky.air_density = 1.15
    sky.dust_density = 0.85
    sky.ozone_density = 1.35
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Enable Mist Pass for true atmospheric perspective haze on distant hills & mountains ONLY (not infinite sky!)
    scene.view_layers[0].use_pass_mist = True
    world.mist_settings.use_mist = True
    world.mist_settings.start = 58.0
    world.mist_settings.depth = 270.0
    world.mist_settings.falloff = "QUADRATIC"

    # Compositor: Mist Haze Blend (masked to geometry so sky stays crisp cerulean!) + Fade In / Cut to Black
    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new("CompositorNodeRLayers")
    comp = ct.nodes.new("CompositorNodeComposite")

    # Mask out sky pixels (Mist >= 0.999) so atmospheric mist illuminates distant hills & city without dulling blue sky
    not_sky = ct.nodes.new("CompositorNodeMath")
    not_sky.operation = "LESS_THAN"
    not_sky.inputs[1].default_value = 0.998
    ct.links.new(rl.outputs["Mist"], not_sky.inputs[0])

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
    mist_mix.inputs[2].default_value = (0.88, 0.91, 0.96, 1.0)
    ct.links.new(mist_mul.outputs["Value"], mist_mix.inputs["Fac"])
    ct.links.new(rl.outputs["Image"], mist_mix.inputs[1])

    # Subtle bloom glare
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    glare.quality = "MEDIUM"
    glare.threshold = 1.25
    glare.mix = -0.80
    ct.links.new(mist_mix.outputs["Image"], glare.inputs["Image"])

    # Fade from Black (1..24) & sharp Cut to Black at frames 357..359
    fade_mix = ct.nodes.new("CompositorNodeMixRGB")
    fade_mix.blend_type = "MIX"
    fade_mix.inputs[1].default_value = (0.0, 0.0, 0.0, 1.0)
    ct.links.new(glare.outputs["Image"], fade_mix.inputs[2])
    ct.links.new(fade_mix.outputs["Image"], comp.inputs["Image"])

    fac = fade_mix.inputs["Fac"]
    fac.default_value = 0.0
    fac.keyframe_insert("default_value", frame=1)
    fac.default_value = 1.0
    fac.keyframe_insert("default_value", frame=24)
    fac.default_value = 1.0
    fac.keyframe_insert("default_value", frame=357)
    fac.default_value = 0.0
    fac.keyframe_insert("default_value", frame=359)


def _animate_camera(scene, t_forge):
    """Build smooth continuous 360-frame terrain-aware aerial->city->street->merchant cinematography."""
    cam_data = bpy.data.cameras.new("KingdomAwakensCam")
    cam_data.lens = 34.0
    cam_data.clip_end = 600.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 4.5
    cam = bpy.data.objects.new("KingdomAwakensCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Camera target anchor for silky continuous tracking across all 3 acts
    aim = bpy.data.objects.new("CameraAimTarget", None)
    scene.collection.objects.link(aim)

    c_track = cam.constraints.new("TRACK_TO")
    c_track.target = aim
    c_track.track_axis = "TRACK_NEGATIVE_Z"
    c_track.up_axis = "UP_Y"

    gz_act1_start = t_forge.query_ground(-16.0, -118.0)["position"][2]
    gz_act1_mid = t_forge.query_ground(-7.0, -72.0)["position"][2]
    gz_city = t_forge.query_ground(0.0, 48.0)["position"][2]
    gz_avenue = t_forge.query_ground(0.0, 24.0)["position"][2]
    gz_merchant = t_forge.query_ground(-2.95, 23.25)["position"][2]

    # Keyframes:
    # Act 1 (1..120): Clear high aerial glide above hills & forest canopy toward distant Radawn plateau
    # Act 2 (121..240): Approach & descend toward ornate Radawn towers, palace, and soaring birds
    # Act 3 (241..360): Enter bustling street, frame wealthy passersby beside seated elderly merchant
    cam_keys = [
        (1, (-16.0, -118.0, max(gz_act1_start + 30.0, 36.0)), (-2.0, 12.0, gz_city + 4.0), 30.0, 80.0),
        (60, (-7.0, -72.0, max(gz_act1_mid + 26.0, 33.0)), (0.0, 44.0, gz_city + 7.5), 32.0, 90.0),
        (120, (4.0, -28.0, gz_city + 24.0), (0.0, 58.0, gz_city + 11.0), 35.0, 80.0),
        (180, (6.0, 2.0, gz_city + 15.0), (0.0, 62.0, gz_city + 9.5), 38.0, 58.0),
        (240, (1.6, 13.0, gz_avenue + 4.0), (-0.3, 32.0, gz_avenue + 1.8), 40.0, 19.0),
        (300, (0.65, 17.2, gz_avenue + 1.95), (-1.35, 24.5, gz_merchant + 0.98), 42.0, 7.6),
        (360, (-0.25, 19.6, gz_avenue + 1.42), (-2.35, 23.6, gz_merchant + 0.90), 50.0, 4.6),
    ]
    for fr, cloc, aloc, lens, fdist in cam_keys:
        cam.location = cloc
        cam.keyframe_insert("location", frame=fr)
        aim.location = aloc
        aim.keyframe_insert("location", frame=fr)
        cam_data.lens = lens
        cam_data.keyframe_insert("lens", frame=fr)
        cam_data.dof.focus_distance = fdist
        cam_data.keyframe_insert("dof.focus_distance", frame=fr)

    _set_smooth_fcurve(cam, "location")
    _set_smooth_fcurve(aim, "location")
    _set_smooth_fcurve(cam_data, "lens")
    return cam


def _build_scene(output_dir):
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    profile = resolve_profile("cinematic_anime")

    # 1. TERRAIN FORGE — Continuous rolling green hills -> Radawn city plateau -> Alpine mountain backdrop
    t_spec = TerrainSpec({
        "identity": {"id": "radawn-kingdom", "name": "Radawn Kingdom", "seed": 732},
        "geometry": {"width": 260.0, "length": 340.0, "resolution": 100, "tile_grid": [2, 2]},
        "landforms": [
            {"id": "hills", "type": "rolling_hills", "enabled": True, "amplitude": 6.5, "frequency": 0.022, "octaves": 4},
            {"id": "plateau_city", "type": "plateau", "enabled": True, "amplitude": 7.6, "plateau_flatness": 0.92, "region": {"center_x": 0.0, "center_y": 50.0, "radius": 46.0, "falloff": 14.0}},
            {"id": "north_peaks", "type": "mountain_range", "enabled": True, "amplitude": 36.0, "frequency": 0.018, "octaves": 5, "ridge_angle_deg": 8.0, "region": {"center_x": 0.0, "center_y": 148.0, "radius": 92.0, "falloff": 26.0}},
        ],
        "erosion": {"enabled": True, "hydraulic_iterations": 450, "thermal_iterations": 6},
        "hydrology": {"rivers": [{"id": "kingdom_river", "points": [[-48.0, 95.0], [-28.0, 20.0], [-36.0, -60.0], [-18.0, -140.0]], "width": 8.0, "depth": 2.2, "meander": 4.0}]},
        "roads": [{"id": "radawn_avenue", "type": "paved_road", "width": 8.5, "points": [[0.0, -40.0], [0.0, 12.0], [0.0, 66.0]]}],
        "biomes": {"presets": ["grassland", "temperate_forest", "alpine"], "moisture_bias": 0.68},
        "vegetation": {"enabled": True, "density": 0.85, "wind_animation": True, "fps": 24, "frame_count": 360},
        "production": {"art_direction": "cinematic_anime", "hardware_mode": "desktop"},
    })
    t_forge = TerrainForge(scene, cache_dir=out / "terrain_cache")
    t_res = t_forge.generate(t_spec)

    # Sample exact avenue elevation on Radawn's plateau & adapt ArchitectureForge via TerrainFieldSource
    ground_z = t_forge.query_ground(0.0, 24.0)["position"][2]
    t_source = TerrainFieldSource("radawn-kingdom", t_forge.heightfield, t_forge.coords)

    # 2. ARCHITECTURE FORGE — Capital City of Radawn + Ornate Government Palace seated atop plateau terrain
    _ensure_collection("Radawn | Capital Architecture", scene.collection)
    arch_specs = [
        # (id, name, style, origin_x, origin_y, width, length, floors, roof_type, tower)
        ("radawn_palace", "Government Palace", "ornate_fantasy", 0.0, 74.0, 22.0, 14.0, 3, "dome", {"radius": 2.4, "height": 18.0}),
        ("radawn_guild_l", "Civic Archive", "civic_classical", -11.5, 48.0, 9.5, 8.5, 3, "mansard", None),
        ("radawn_guild_r", "Treasury Hall", "civic_classical", 11.5, 48.0, 9.5, 8.5, 3, "mansard", None),
        ("radawn_shop_l1", "Merchant House W1", "urban_commercial", -9.5, 32.0, 8.0, 7.2, 3, "gable", None),
        ("radawn_shop_r1", "Merchant House E1", "urban_commercial", 9.5, 32.0, 8.0, 7.2, 3, "mansard", None),
        ("radawn_town_l2", "Clockwork Tower W", "ornate_fantasy", -14.0, 60.0, 7.5, 7.5, 4, "tower", {"radius": 1.6, "height": 15.0}),
        ("radawn_town_r2", "Watchtower East", "ornate_fantasy", 14.0, 60.0, 7.5, 7.5, 4, "tower", None),
        ("radawn_house_l0", "South Gate Inn", "rural_timber", -10.0, 20.0, 8.2, 6.8, 2, "gable", None),
        ("radawn_house_r0", "Gatekeeper Tailor", "urban_commercial", 10.0, 20.0, 8.2, 6.8, 2, "gable", None),
    ]
    for bid, bname, style, ox, oy, bw, bl, nfl, rtype, tow in arch_specs:
        bz = t_forge.query_ground(ox, oy)["position"][2]
        bspec = create_from_template(
            style,
            name=bname,
            building_id=bid,
            overrides={
                "identity": {"art_direction": "cinematic_anime"},
                "dimensions": {"width": bw, "length": bl, "floor_count": nfl, "floor_heights": [3.2] * nfl},
                "architecture": {"roof_type": rtype, "tower": tow},
                "visual": {
                    "materials": {
                        "wall": {"class": "stone", "color": [0.83, 0.74, 0.62, 1.0], "name": "RadawnPlaster"},
                        "roof": {"class": "stone", "color": [0.25, 0.38, 0.48, 1.0], "name": "RadawnSlate"},
                        "trim": {"class": "metal" if "palace" in bid else "stone", "color": [0.86, 0.65, 0.27, 1.0] if "palace" in bid else [0.65, 0.60, 0.53, 1.0], "name": "RadawnTrim"},
                    }
                },
            },
        )
        af = ArchitectureForge(scene)
        af.generate(bspec, terrain=t_source, origin=(ox, oy), quality="production")

    # 3. MARKET STREET PROPS, STALLS, BANNERS & CHARACTERS (Act 3)
    street_col = _ensure_collection("Radawn | Market Street", scene.collection)
    props_map = discover_external_prop_paths()
    tex_idx = build_texture_index(Path.home() / "Desktop" / "Even Roses Die") if (Path.home() / "Desktop" / "Even Roses Die").is_dir() else {}

    # Wealthy bustling stalls along the avenue
    for sx, sy, srot, is_empty in (
        (-2.25, 24.4, 25.0, True),   # Foreground struggling merchant's nearly empty stall!
        (3.4, 27.0, -90.0, False),
        (-3.6, 33.5, 90.0, False),
        (3.5, 36.5, -90.0, False),
    ):
        sz = t_forge.query_ground(sx, sy)["position"][2]
        stall_fbx = props_map.get("Stall_Empty.fbx")
        if stall_fbx:
            _load_clean_prop(stall_fbx, street_col, (sx, sy, sz), srot, 1.05, profile, name=f"Stall_{sx:.1f}_{sy:.1f}", tex_index=tex_idx)
        if not is_empty:
            for offset_y, pname in ((-0.5, "FarmCrate_Apple.fbx"), (0.5, "FarmCrate_Carrot.fbx"), (1.1, "Barrel.fbx")):
                if pname in props_map:
                    _load_clean_prop(props_map[pname], street_col, (sx - (0.6 if sx > 0 else -0.6), sy + offset_y, sz), srot, 1.0, profile, tex_index=tex_idx)
        else:
            # Nearly empty stall: single lonely empty wooden crate + small weathered stool positioned cleanly beside stall
            if "FarmCrate_Empty.fbx" in props_map:
                _load_clean_prop(props_map["FarmCrate_Empty.fbx"], street_col, (sx + 0.35, sy + 0.15, sz), 12.0, 0.95, profile, tex_index=tex_idx)
            stool_height = 0.46
            if "Stool.fbx" in props_map:
                _, smeshes = _load_clean_prop(props_map["Stool.fbx"], street_col, (-2.95, 23.25, sz), 0.0, 0.92, profile, tex_index=tex_idx)
                bpy.context.view_layer.update()
                spts = [o.matrix_world @ Vector(c) for o in smeshes for c in o.bound_box]
                if spts:
                    stool_height = max(p.z for p in spts) - sz

    # Swaying Cloth Banners along Radawn street (frames 1..360 wind sway)
    for b_idx, (bx, by, brot) in enumerate(((-4.2, 26.0, 0.0), (4.2, 29.0, 180.0), (-4.2, 37.0, 0.0), (4.2, 41.0, 180.0))):
        bz = t_forge.query_ground(bx, by)["position"][2]
        bfbx = props_map.get("Banner_1_Cloth.fbx") or props_map.get("Banner_1.fbx")
        if bfbx:
            ban, _ = _load_clean_prop(bfbx, street_col, (bx, by, bz), brot, 1.25, profile, name=f"StreetBanner_{b_idx}", tex_index=tex_idx)
            for fr in range(1, 361, 8):
                t = (fr - 1) / 24.0
                ban.rotation_euler.y = radians(3.8 * sin(t * 2.4 + b_idx * 1.1))
                ban.keyframe_insert("rotation_euler", frame=fr)

    # Struggling Elderly Merchant seated cleanly ON TOP of his stool beside his nearly empty stall
    mz = t_forge.query_ground(-2.95, 23.25)["position"][2]
    merchant = _build_stylized_citizen(
        "ElderlyMerchant",
        street_col,
        palette_robe=(0.30, 0.25, 0.21, 1.0),
        palette_hair=(0.76, 0.75, 0.73, 1.0),
        skin_color=(0.80, 0.66, 0.56, 1.0),
        trim_color=(0.24, 0.19, 0.16, 1.0),
        profile=profile,
        is_elder=True,
        height_m=1.64,
    )
    sc_m = 1.64 / 1.70
    # Seat hips cleanly ON TOP of stool_height (offset forward slightly onto seat cushion with feet down)
    merchant["root"].location = (-2.88, 23.18, mz + stool_height - 0.56 * sc_m)
    merchant["root"].rotation_euler.z = radians(126.0)
    # Natural seated thighs angled down so boots rest solidly on ground
    merchant["leg_l"].rotation_euler.x = radians(-28.0)
    merchant["leg_r"].rotation_euler.x = radians(-26.0)
    merchant["arm_l"].rotation_euler.x = radians(-28.0)
    merchant["arm_r"].rotation_euler.x = radians(-34.0)

    # Subtle weary head drop & shoulder exhale across Act 3 (frames 220..360)
    for fr, pitch_t, pitch_h, yaw_h in (
        (220, 10.0, 8.0, 4.0),
        (275, 13.0, 13.0, -5.0),
        (318, 16.0, 18.0, -9.0),
        (360, 18.0, 20.0, -7.0),
    ):
        merchant["torso"].rotation_euler.x = radians(pitch_t)
        merchant["torso"].keyframe_insert("rotation_euler", frame=fr)
        merchant["head"].rotation_euler = (radians(pitch_h), 0.0, radians(yaw_h))
        merchant["head"].keyframe_insert("rotation_euler", frame=fr)

    # Wealthy passing citizens walking oblivious past the merchant's stall
    citizens_cfg = [
        ("NobleCitizen_A", (0.58, 0.14, 0.20, 1.0), (0.85, 0.66, 0.26, 1.0), (1.6, 19.0, 0.0), (0.8, 34.0, 0.0), 220, 360),
        ("NobleCitizen_B", (0.14, 0.26, 0.52, 1.0), (0.82, 0.68, 0.30, 1.0), (-0.4, 34.0, 0.0), (-0.6, 18.5, 0.0), 215, 360),
        ("Citizen_C", (0.22, 0.42, 0.28, 1.0), (0.64, 0.50, 0.32, 1.0), (2.2, 37.0, 0.0), (2.4, 21.0, 0.0), 205, 360),
        ("Citizen_D", (0.48, 0.24, 0.48, 1.0), (0.88, 0.72, 0.34, 1.0), (0.9, 25.0, 0.0), (1.1, 41.0, 0.0), 225, 360),
    ]
    for cname, rcol, tcol, p0, p1, f0, f1 in citizens_cfg:
        z0 = t_forge.query_ground(p0[0], p0[1])["position"][2]
        z1 = t_forge.query_ground(p1[0], p1[1])["position"][2]
        parts = _build_stylized_citizen(cname, street_col, palette_robe=rcol, trim_color=tcol, profile=profile)
        _animate_walk_cycle(parts, (p0[0], p0[1], z0), (p1[0], p1[1], z1), f0, f1, stride_cycles=6.5)

    # 4. BIRDS & MORNING CLOUDS (Act 2 & Sky)
    sky_col = _ensure_collection("Radawn | Sky & Wildlife", scene.collection)
    _build_soaring_birds(sky_col, center_xyz=(0.0, 48.0, ground_z + 18.0), count=8, frame_end=360, profile=profile)
    _build_cloud_deck(sky_col, profile=profile)

    # 5. CAMERA, LIGHTING, MORNING SKY & COMPOSITOR
    cam_obj = _animate_camera(scene, t_forge)
    _setup_morning_sky_and_compositor(scene, profile, cam_obj)

    blend_path = out / "kingdom_awakens.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    return blend_path, t_forge


def _build_15s_soundtrack(out_dir, t_forge):
    """Compose, spatialize, mix, and master the 15.0s Audio Forge soundtrack (-14 LUFS)."""
    out = Path(out_dir).resolve()
    audio_dir = out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    forge = AudioForge({"id": "kingdom-awakens-15s", "fps": 24, "loudness_profile": "online_video"}, work_dir=audio_dir)

    # 1. Gentle Orchestral Score (Warm string/harp harmonic swells across 15s, quiet near tragic end)
    pad_low = audio_dir / "score_strings.wav"
    pad_high = audio_dir / "score_harp.wav"
    synthesize_underscore_stem(pad_low, role="pad", bpm=72.0, duration_s=15.0, root_hz=196.0, intensity=0.52)
    synthesize_underscore_stem(pad_high, role="pulse", bpm=72.0, duration_s=14.6, root_hz=392.0, intensity=0.30)
    sheet = MusicCueSheet(bpm=72.0)
    s1 = sheet.add_stem("strings_bed", pad_low, start_s=0.0, gain_db=-3.0, fade_in_s=0.8, fade_out_s=1.2)
    s1["duration_s"] = 15.0
    s2 = sheet.add_stem("harp_motifs", pad_high, start_s=0.5, gain_db=-8.0, fade_in_s=1.0, fade_out_s=2.0)
    s2["duration_s"] = 14.5
    sheet.add_cue_marker("Act2_Radawn_Reveal", time_s=5.0, event_type="scene_transition")
    sheet.add_cue_marker("Act3_Merchant_Contrast", time_s=10.0, event_type="emotional_shift")
    forge.add_music_cues(sheet)

    # 2. Wind, Birds (Act 1-2), and Distant City / Market Crowd Ambience (Act 2-3) linked to Terrain Forge
    wind_wav = audio_dir / "morning_wind.wav"
    forest_birds_wav = audio_dir / "birds_trees.wav"
    city_amb_wav = audio_dir / "city_market_ambience.wav"
    synthesize_ambience_bed("wind", duration_s=11.0, out_wav=wind_wav, intensity=0.55, seed=101)
    synthesize_ambience_bed("forest", duration_s=10.5, out_wav=forest_birds_wav, intensity=0.70, seed=102)
    # Market chatter approximation: warm filtered voice-band diffused crowd bed + bustling bustle
    synthesize_ambience_bed("river", duration_s=6.5, out_wav=city_amb_wav, intensity=0.45, seed=103)

    forge.add_clip({"id": "amb_morning_wind", "track": "ambience", "source_file": str(wind_wav), "start_s": 0.0, "duration_s": 11.0, "gain_db": -5.0, "fade_in_s": 0.6, "fade_out_s": 2.0})
    forge.add_clip({"id": "amb_birds", "track": "ambience", "source_file": str(forest_birds_wav), "start_s": 0.4, "duration_s": 10.5, "gain_db": -3.5, "fade_in_s": 0.8, "fade_out_s": 1.8})
    forge.add_clip({"id": "amb_market_bustle", "track": "ambience", "source_file": str(city_amb_wav), "start_s": 8.8, "duration_s": 6.2, "gain_db": -6.0, "fade_in_s": 1.4, "fade_out_s": 1.1})

    # 3. Synced Footsteps of wealthy passing citizens in Act 3 (10.2s..14.3s)
    foot_events = [
        {"time_s": round(10.1 + k * 0.46, 3), "kind": "footstep", "surface": "stone", "position": [1.2 - k * 0.25, 22.0 + k * 0.3, 8.0]}
        for k in range(9)
    ]
    forge.sync_foley_events(foot_events)

    listener = {"position": [-0.5, 19.0, 9.0], "forward": [0.0, 1.0, -0.15], "up": [0.0, 0.0, 1.0]}
    forge.mix(audio_dir / "kingdom_premaster.wav", listener=listener, duration_s=15.0)
    master = forge.master(audio_dir / "kingdom_master.wav", profile="online_video", eq_contour="cinematic_warm")
    forge.render_timeline(audio_dir / "kingdom_audio_timeline.png")
    return Path(master["master_file"]), master


def run_kingdom_awakens(output_dir="build/kingdom-awakens", preview_only=False):
    t0 = time.perf_counter()
    out = Path(output_dir).resolve()
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    blend_path, t_forge = _build_scene(out)
    master_wav, audio_report = _build_15s_soundtrack(out, t_forge)

    scene = bpy.context.scene
    if preview_only:
        sample_frames = []
        for fr in (45, 175, 315):
            scene.frame_set(fr)
            p = frames_dir / f"preview_{fr:04d}.png"
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            sample_frames.append(str(p))
        return {"mode": "preview_keyframes", "blend": str(blend_path), "frames": sample_frames, "audio": audio_report, "elapsed_seconds": round(time.perf_counter() - t0, 2)}

    # Render full 360 frames at 1920x1080 24 FPS
    scene.render.filepath = str(frames_dir / "frame_")
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)

    mp4_path = out / "the_kingdom_awakens.mp4"
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-framerate", "24", "-i", str(frames_dir / "frame_%04d.png"),
        "-i", str(master_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k",
        "-t", "15.0",
        str(mp4_path),
    ]
    subprocess.run(cmd, check=True, timeout=180)
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4_path)], timeout=30))

    summary = {
        "passed": True,
        "blend": str(blend_path),
        "mp4": str(mp4_path),
        "audio_master": str(master_wav),
        "audio_report": audio_report,
        "video_probe": probe,
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }
    (out / "production_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered 360 frames + muxed MP4 in {summary['elapsed_seconds']}s -> {mp4_path}")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="build/kingdom-awakens")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    run_kingdom_awakens(args.output, preview_only=args.preview)


if __name__ == "__main__":
    main()
