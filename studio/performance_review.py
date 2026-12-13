"""Measured playback diagnostics. Never infer artistic acceptance from key counts."""

import math
from pathlib import Path

import numpy as np
from PIL import Image

from engine.spec import digest


def inspect_sequence(paths, size, cuts=(), hold_limit=12):
    """Detect missing, malformed, empty, frozen and abruptly changing editorial frames."""
    issues = []
    previous = None
    held = 0
    changes = []
    for f, path in enumerate(paths, 1):
        try:
            with Image.open(path) as im:
                if im.size != size:
                    issues.append((f, "wrong_dimensions"))
                thumb = np.asarray(im.convert("RGB").resize((96, 54)), dtype=np.float32)
        except (OSError, ValueError):
            issues.append((f, "unreadable_frame"))
            previous = None
            held = 0
            continue
        if thumb.std() < 2 or thumb.mean() < 4 or thumb.mean() > 251:
            issues.append((f, "blank_frame"))
        if previous is not None and f not in cuts:
            delta = float(np.abs(previous - thumb).mean())
            changes.append((f, round(delta, 4)))
            held = held + 1 if delta < 0.001 else 0
            if held == hold_limit:
                issues.append((f, "frozen_frame_run"))
            if delta > 48:
                issues.append((f, "unexpected_cut"))
        else:
            held = 0
        previous = thumb
    return {"issues": issues, "changes": changes}


def check_speech(track, values, tolerance=0.025):
    expected = track["timeline"]
    if not expected or not values or max(values.values()) < 0.08:
        return ["silent_face"]
    if any(
        r["frame"] not in values
        or not math.isclose(values[r["frame"]], r["jawOpen"], abs_tol=tolerance)
        for r in expected
    ):
        return ["jaw_timing"]
    return []


def check_sources(root, records):
    root = Path(root).resolve()
    faults = []
    for rec in records:
        path = (root / rec["file"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            faults.append((rec["file"], "missing_source"))
        elif digest(path) != rec["sha256"]:
            faults.append((rec["file"], "revision_changed"))
    return faults


def articulation(mesh, bones, require_face=True):
    rig = mesh.find_armature()
    if rig is None:
        return ["no_armature"]
    defects = []
    if not any(
        mod.type == "ARMATURE" and mod.show_render and mod.object == rig
        for mod in mesh.modifiers
    ):
        defects.append("render_skin_disabled")
    action = rig.animation_data.action if rig.animation_data else None
    for name in bones:
        bone = rig.pose.bones.get(name)
        if not bone or not action:
            defects.append("missing_control:" + name)
            continue
        prefix = bone.path_from_id() + ".rotation_"
        curves = [c for c in action.fcurves if c.data_path.startswith(prefix)]
        if not any(
            np.ptp([p.co.y for p in c.keyframe_points]) > 0.001
            for c in curves
            if len(c.keyframe_points) > 1
        ):
            defects.append("static_joint:" + name)
    if require_face:
        keys = mesh.data.shape_keys
        for key in ("jawOpen", "blink", "glance"):
            if not keys or key not in keys.key_blocks:
                defects.append("missing_shape:" + key)
    return defects


def prop_contact(scene, rig, hand, prop, start, release, stop, surface_z):
    """Check nearest paper edge in metres against animated wrist-tip and resting plane."""
    from mathutils import Vector

    previous = scene.frame_current
    gaps = []
    heights = []
    try:
        for f in range(start, stop + 1):
            scene.frame_set(f)
            if f <= release:
                tip = rig.matrix_world @ rig.pose.bones[hand].tail
                point = prop.matrix_world.inverted() @ tip
                corners = [Vector(v) for v in prop.bound_box]
                nearest = Vector(
                    [min(max(v), max(min(v), a)) for v, a in zip(zip(*corners), point)]
                )
                gaps.append(((prop.matrix_world @ nearest - tip).length, f))
            if f >= release:
                heights.append(
                    (
                        min((prop.matrix_world @ Vector(v)).z for v in prop.bound_box)
                        - surface_z,
                        f,
                    )
                )
    finally:
        scene.frame_set(previous)
    return {
        "max_tip_gap": max(gaps),
        "min_rest_height": min(heights),
        "max_rest_height": max(heights),
    }


def plant_drift(scene, rig, intervals):
    """Measure horizontal ankle motion over director-specified stance intervals."""
    previous = scene.frame_current
    result = []
    try:
        for bone, start, end in intervals:
            if start > end or start < scene.frame_start or end > scene.frame_end:
                raise ValueError("Stance outside timeline")
            xy = []
            for f in range(start, end + 1):
                scene.frame_set(f)
                p = rig.matrix_world @ rig.pose.bones[bone].head
                xy.append((p.x, p.y))
            result.append(
                {
                    "bone": bone,
                    "start": start,
                    "end": end,
                    "drift_m": round(
                        float(np.linalg.norm(np.asarray(xy) - xy[0], axis=1).max()), 5
                    ),
                }
            )
    finally:
        scene.frame_set(previous)
    return result
