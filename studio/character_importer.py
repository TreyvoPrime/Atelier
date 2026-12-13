"""Reusable Rigged Meshy/GLB Character Importer, NLA Action Looper, Crowd Instancer & Dialogue Head/Lip-Sync System."""
from math import radians, sin
from pathlib import Path
import subprocess

import bpy
from mathutils import Vector
import numpy as np

from studio.art_direction import resolve_profile
from studio.material_studio import apply_material_profile


def _strip_meshy_helpers(objs):
    """Remove Meshy proxy Icosphere cages that lack material slots."""
    kept = []
    for o in list(objs):
        if o.type == "MESH" and ("icosphere" in o.name.lower()) and len(o.data.materials) == 0:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        kept.append(o)
    return kept


def _stylize_character_materials(meshes, profile=None):
    """Ensure Meshy character shaders preserve baked anime detail without wet/plastic gloss."""
    prof = resolve_profile(profile)
    for m_obj in meshes:
        if m_obj.type != "MESH":
            continue
        for mat in m_obj.data.materials:
            if not mat or not mat.use_nodes or not mat.node_tree:
                continue
            pbr = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if pbr is not None:
                if not pbr.inputs["Roughness"].is_linked:
                    pbr.inputs["Roughness"].default_value = max(0.68, float(pbr.inputs["Roughness"].default_value))
                else:
                    # Clamp linked roughness to avoid plastic shine on fabric/skin/hair
                    src_socket = pbr.inputs["Roughness"].links[0].from_socket
                    rm = mat.node_tree.nodes.new("ShaderNodeMapRange")
                    rm.clamp = True
                    rm.inputs["To Min"].default_value = 0.56
                    rm.inputs["To Max"].default_value = 0.94
                    mat.node_tree.links.new(src_socket, rm.inputs["Value"])
                    mat.node_tree.links.new(rm.outputs["Result"], pbr.inputs["Roughness"])
                if "Specular IOR Level" in pbr.inputs:
                    pbr.inputs["Specular IOR Level"].default_value = 0.28
            mat["atelier_art_profile"] = prof["name"]
            mat["atelier_stylized"] = True


def _apply_nla_loop(arm_obj, *, start_frame=1, end_frame=1800, loop=True, time_scale=1.0, phase_offset_frames=0.0, hold_action_frame=None):
    """Move active armature action onto an NLA strip configured to loop or hold cleanly over [start_frame, end_frame]."""
    if not arm_obj or not arm_obj.animation_data or not arm_obj.animation_data.action:
        return None
    action = arm_obj.animation_data.action
    f0, f1 = action.frame_range
    if hold_action_frame is not None:
        f1 = min(float(f1), float(hold_action_frame))
    dur = max(1.0, (float(f1) - float(f0)) / max(0.1, float(time_scale)))
    track = arm_obj.animation_data.nla_tracks.new()
    track.name = f"NLA_{action.name}"
    strip_start = float(start_frame) - float(phase_offset_frames)
    strip = track.strips.new(action.name, int(round(strip_start)), action)
    strip.action_frame_start = float(f0)
    strip.action_frame_end = float(f1)
    strip.scale = 1.0 / max(0.1, float(time_scale))
    if loop:
        span = max(dur, float(end_frame) - strip_start + dur)
        strip.repeat = max(1.0, span / dur)
    else:
        strip.repeat = 1.0
        strip.extrapolation = "HOLD_FORWARD"
    arm_obj.animation_data.action = None
    return strip


def import_rigged_glb(
    filepath,
    collection,
    *,
    location=(0.0, 0.0, 0.0),
    rotation_deg=0.0,
    scale=1.0,
    height_m=None,
    profile=None,
    name=None,
    loop_action=True,
    anim_start_frame=1,
    anim_end_frame=1800,
    time_scale=1.0,
    phase_offset_frames=0.0,
    hold_action_frame=None,
):
    """Import a Meshy rigged/animated GLB character, strip helpers, ground feet flush at Z, and loop NLA."""
    fp = Path(filepath).resolve()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(fp))
    imported = _strip_meshy_helpers(set(bpy.data.objects) - before)

    arm = next((o for o in imported if o.type == "ARMATURE"), None)
    meshes = [o for o in imported if o.type == "MESH"]

    for o in imported:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)

    root = bpy.data.objects.new(name or fp.stem, None)
    collection.objects.link(root)

    if arm is not None:
        arm.parent = root
    else:
        for o in imported:
            if o.parent is None:
                o.parent = root

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if pts and height_m is not None:
        cur_h = max(0.01, max(p.z for p in pts) - min(p.z for p in pts))
        scale = float(height_m) / cur_h

    root.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else tuple(scale)
    root.rotation_euler.z = radians(rotation_deg)
    bpy.context.view_layer.update()

    # Ground feet cleanly to target Z at anim_start_frame
    bpy.context.scene.frame_set(int(anim_start_frame))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_z = min((p.z for p in pts), default=0.0)
    cx = 0.5 * (min((p.x for p in pts), default=0.0) + max((p.x for p in pts), default=0.0))
    cy = 0.5 * (min((p.y for p in pts), default=0.0) + max((p.y for p in pts), default=0.0))

    root.location = (
        location[0] - cx,
        location[1] - cy,
        location[2] - min_z,
    )

    _stylize_character_materials(meshes, profile=profile)
    strip = _apply_nla_loop(
        arm,
        start_frame=anim_start_frame,
        end_frame=anim_end_frame,
        loop=loop_action,
        time_scale=time_scale,
        phase_offset_frames=phase_offset_frames,
        hold_action_frame=hold_action_frame,
    )
    return {
        "root": root,
        "armature": arm,
        "meshes": meshes,
        "nla_strip": strip,
        "ground_offset_z": location[2] - min_z,
    }


def spawn_crowd_variant(
    template_char,
    collection,
    *,
    name,
    location=(0.0, 0.0, 0.0),
    rotation_deg=0.0,
    scale_mult=1.0,
    phase_offset_frames=0.0,
    time_scale=1.0,
    start_frame=1,
    end_frame=1800,
):
    """Create a lightweight rigged crowd instance sharing mesh datablock with independent NLA phase & transform."""
    root = bpy.data.objects.new(name, None)
    collection.objects.link(root)
    src_arm = template_char["armature"]
    new_arm = src_arm.copy()
    new_arm.data = src_arm.data
    if src_arm.animation_data and src_arm.animation_data.nla_tracks:
        new_arm.animation_data_clear()
        new_arm.animation_data_create()
        for src_trk in src_arm.animation_data.nla_tracks:
            trk = new_arm.animation_data.nla_tracks.new()
            trk.name = src_trk.name
            for st in src_trk.strips:
                dur = max(1.0, (st.action.frame_range[1] - st.action.frame_range[0]) / max(0.1, float(time_scale)))
                ns = trk.strips.new(st.name, int(round(start_frame - phase_offset_frames)), st.action)
                ns.scale = 1.0 / max(0.1, float(time_scale))
                ns.repeat = max(1.0, (end_frame - start_frame + dur * 2.0) / dur)
    collection.objects.link(new_arm)
    new_arm.parent = root

    new_meshes = []
    for m in template_char["meshes"]:
        nm = m.copy()
        nm.data = m.data
        nm.parent = new_arm
        for mod in nm.modifiers:
            if mod.type == "ARMATURE":
                mod.object = new_arm
        collection.objects.link(nm)
        new_meshes.append(nm)

    base_sc = template_char["root"].scale[0] * scale_mult
    root.scale = (base_sc, base_sc, base_sc)
    root.rotation_euler.z = radians(rotation_deg)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new_meshes for c in o.bound_box]
    min_z = min((p.z for p in pts), default=0.0)
    cx = 0.5 * (min((p.x for p in pts), default=0.0) + max((p.x for p in pts), default=0.0))
    cy = 0.5 * (min((p.y for p in pts), default=0.0) + max((p.y for p in pts), default=0.0))
    root.location = (location[0] - cx, location[1] - cy, location[2] - min_z)
    return {"root": root, "armature": new_arm, "meshes": new_meshes, "ground_offset_z": float(root.location.z)}


def animate_path_displacement(
    root_obj,
    waypoints,
    start_frame,
    end_frame,
    *,
    facing_offset_deg=-90.0,
    keep_terrain_sampler=None,
    z_adjust=0.0,
    sample_step_frames=3,
    surface_resolver=None,
):
    """Animate character root smoothly across interpolated waypoints with dense terrain elevation sampling."""
    if len(waypoints) < 2:
        return
    dists = [0.0]
    for i in range(1, len(waypoints)):
        dx = waypoints[i][0] - waypoints[i - 1][0]
        dy = waypoints[i][1] - waypoints[i - 1][1]
        dists.append(dists[-1] + (dx * dx + dy * dy) ** 0.5)
    total = max(0.001, dists[-1])

    from math import atan2

    def _sample_wp(u):
        for i in range(len(dists) - 1):
            if u <= dists[i + 1] or i == len(dists) - 2:
                seg = max(1e-5, dists[i + 1] - dists[i])
                t = max(0.0, min(1.0, (u - dists[i]) / seg))
                wx = waypoints[i][0] + t * (waypoints[i + 1][0] - waypoints[i][0])
                wy = waypoints[i][1] + t * (waypoints[i + 1][1] - waypoints[i][1])
                wz = (waypoints[i][2] if len(waypoints[i]) > 2 else 0.0) + t * (
                    (waypoints[i + 1][2] if len(waypoints[i + 1]) > 2 else 0.0)
                    - (waypoints[i][2] if len(waypoints[i]) > 2 else 0.0)
                )
                return wx, wy, wz, waypoints[i + 1][0] - waypoints[i][0], waypoints[i + 1][1] - waypoints[i][1]
        return waypoints[-1][0], waypoints[-1][1], (waypoints[-1][2] if len(waypoints[-1]) > 2 else 0.0), 1.0, 0.0

    # Sample at dense frame intervals when a terrain sampler or resolver is supplied so characters never sink or float on crests
    if (keep_terrain_sampler is not None or surface_resolver is not None) and (end_frame - start_frame) > sample_step_frames:
        n_samples = max(len(waypoints), int((end_frame - start_frame) / max(1, sample_step_frames)))
        for s in range(n_samples + 1):
            frac = s / n_samples
            fr = int(round(start_frame + (end_frame - start_frame) * frac))
            wx, wy, wz, dx, dy = _sample_wp(frac * total)
            if surface_resolver is not None:
                wz = surface_resolver.query(wx, wy, ignore_objects=[root_obj])["z"] + z_adjust
            elif keep_terrain_sampler is not None:
                wz = keep_terrain_sampler(wx, wy) + z_adjust
            root_obj.location = (wx, wy, wz)
            root_obj.keyframe_insert("location", frame=fr)
            if abs(dx) + abs(dy) > 1e-4:
                root_obj.rotation_euler.z = atan2(dy, dx) + radians(facing_offset_deg)
                root_obj.keyframe_insert("rotation_euler", frame=fr)
        return

    for i, wp in enumerate(waypoints):
        fr = int(round(start_frame + (end_frame - start_frame) * (dists[i] / total)))
        wx, wy = wp[0], wp[1]
        wz = wp[2] if len(wp) > 2 else 0.0
        if keep_terrain_sampler is not None:
            wz = keep_terrain_sampler(wx, wy) + z_adjust
        root_obj.location = (wx, wy, wz)
        root_obj.keyframe_insert("location", frame=fr)
        nxt = waypoints[min(len(waypoints) - 1, i + 1)]
        prv = waypoints[max(0, i - 1)]
        dx = nxt[0] - prv[0]
        dy = nxt[1] - prv[1]
        if abs(dx) + abs(dy) > 1e-4:
            root_obj.rotation_euler.z = atan2(dy, dx) + radians(facing_offset_deg)
            root_obj.keyframe_insert("rotation_euler", frame=fr)


def add_dialogue_head_acting(
    char_dict,
    wav_path,
    start_s,
    *,
    fps=24,
    look_pitch_deg=0.0,
    look_yaw_deg=0.0,
    amplitude_deg=4.5,
):
    """Layer expressive conversational head emphasis driven by real speech audio energy via NLA overlay."""
    arm = char_dict.get("armature")
    if arm is None:
        return
    head_bone = None
    for cand in ("spine.006_end", "head_end", "spine.005", "spine.004", "Head", "head"):
        if cand in arm.pose.bones:
            head_bone = cand
            break
    if head_bone is None:
        return

    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(wav_path), "-ac", "1", "-ar", "400", "-f", "f32le", "-"],
        timeout=30,
    )
    arr = np.frombuffer(raw, dtype=np.float32)
    dur_s = len(arr) / 400.0
    n_frames = max(4, int(round(dur_s * fps)))
    f0 = int(round(start_s * fps))

    pb = arm.pose.bones[head_bone]
    pb.rotation_mode = "XYZ"

    act = bpy.data.actions.new(f"HeadAct_{arm.name}_{f0}")
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act

    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.keyframe_insert("rotation_euler", frame=f0 - 4)
    for k in range(0, n_frames + 1, 2):
        idx = min(len(arr) - 1, int((k / max(1, n_frames)) * len(arr)))
        w = float(np.mean(np.abs(arr[max(0, idx - 8) : min(len(arr), idx + 8)])))
        accent = min(1.0, w * 8.5)
        pitch = radians(look_pitch_deg - amplitude_deg * accent + 1.5 * sin(k * 0.35))
        yaw = radians(look_yaw_deg + 2.2 * sin(k * 0.21))
        pb.rotation_euler = (pitch, 0.0, yaw)
        pb.keyframe_insert("rotation_euler", frame=f0 + k)
    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.keyframe_insert("rotation_euler", frame=f0 + n_frames + 6)

    trk = arm.animation_data.nla_tracks.new()
    trk.name = f"HeadOverlay_{f0}"
    st = trk.strips.new(act.name, f0 - 4, act)
    st.blend_type = "ADD"
    arm.animation_data.action = None
