"""Wave 2 Blender (bpy) Adapter for animation.combat_motion -> production.performance."""
from math import radians
import numpy as np
from mathutils import Quaternion, Vector

from animation.combat_motion import (
    CombatTimingSpec,
    compute_smear_vectors,
    quantize_to_stepped_cadence,
    sample_combat_curve,
)


def _set_constant_interpolation(rig, data_path_prefix="pose.bones"):
    """Set CONSTANT interpolation on bone F-curves for authentic stepped-twos/threes playback."""
    anim = getattr(rig, "animation_data", None)
    action = getattr(anim, "action", None) if anim else None
    if action is None:
        return 0
    updated = 0
    for fcu in getattr(action, "fcurves", []):
        if data_path_prefix in getattr(fcu, "data_path", ""):
            for kp in getattr(fcu, "keyframe_points", []):
                kp.interpolation = "CONSTANT"
                updated += 1
    return updated


def apply_stepped_combat_curve_bpy(
    scene,
    rig,
    bone_name,
    axis,
    angle_deg,
    start_frame,
    end_frame,
    *,
    spec: CombatTimingSpec | None = None,
    step_mode="twos",
    hold_frames=None,
):
    """Sample a sakuga combat timing curve and keyframe bone rotation with CONSTANT stepping."""
    pose = getattr(rig, "pose", None)
    if pose is None or bone_name not in getattr(pose, "bones", {}):
        raise ValueError(f"Pose bone {bone_name!r} unavailable on rig {getattr(rig, 'name', rig)!r}")
    bone = pose.bones[bone_name]
    bone.rotation_mode = "QUATERNION"
    rest = bone.rotation_quaternion.copy()
    axis_v = Vector(axis).normalized()
    num_frames = max(2, int(end_frame) - int(start_frame) + 1)

    sampled = sample_combat_curve(num_frames, spec=spec, step_mode=step_mode, hold_frames=hold_frames)
    curve_vals = sampled["stepped_curve"]

    for i, val in enumerate(curve_vals):
        frame = int(start_frame) + i
        scene.frame_set(frame)
        rot = rest @ Quaternion(axis_v, radians(float(angle_deg) * float(val)))
        bone.rotation_quaternion = rot
        bone.keyframe_insert("rotation_quaternion", frame=frame)

    constant_keys = _set_constant_interpolation(rig, f'pose.bones["{bone_name}"]')
    return {
        "bone": bone_name,
        "frames": num_frames,
        "step_mode": step_mode,
        "constant_keyframes": constant_keys,
        "curve": curve_vals,
    }


def apply_hitstop_plateau_bpy(scene, rig, bone_names, start_frame, hold_frames):
    """Lock target pose bones at identical quaternions across a hitstop freeze window."""
    hold_frames = max(1, int(hold_frames))
    scene.frame_set(int(start_frame))
    frozen_quats = {}
    pose = getattr(rig, "pose", None)
    if pose is None:
        raise ValueError(f"rig.pose is None on rig {getattr(rig, 'name', rig)!r}")
    for bname in bone_names:
        if bname not in getattr(pose, "bones", {}):
            raise ValueError(f"Pose bone {bname!r} unavailable on rig {getattr(rig, 'name', rig)!r}")
        bone = pose.bones[bname]
        bone.rotation_mode = "QUATERNION"
        frozen_quats[bname] = bone.rotation_quaternion.copy()

    for offset in range(hold_frames):
        frame = int(start_frame) + offset
        scene.frame_set(frame)
        for bname, q in frozen_quats.items():
            bone = rig.pose.bones[bname]
            bone.rotation_quaternion = q.copy()
            bone.keyframe_insert("rotation_quaternion", frame=frame)

    return {"start_frame": int(start_frame), "hold_frames": hold_frames, "bones": list(bone_names)}


def apply_smear_vectors_bpy(
    obj,
    positions,
    dt,
    camera_eye,
    camera_aim,
    start_frame=1,
    *,
    base_scale=(1.0, 1.0, 1.0),
    stretch_gain=0.35,
    max_stretch=2.5,
):
    """Apply volume-preserving camera-plane smear stretch & trail metadata to a Blender object."""
    smears = compute_smear_vectors(
        positions,
        dt,
        camera_eye,
        camera_aim,
        stretch_gain=stretch_gain,
        max_stretch=max_stretch,
    )
    bx, by, bz = [float(v) for v in base_scale]
    for sm in smears:
        frame = int(start_frame) + sm["frame_index"]
        sx = bx * (sm["stretch_factor"] if sm["is_smear_frame"] else 1.0)
        syz = (sm["perp_squash"] if sm["is_smear_frame"] else 1.0)
        obj.scale = (sx, by * syz, bz * syz)
        obj.keyframe_insert("scale", frame=frame)

    obj["wave2_smear_frames"] = [sm["frame_index"] for sm in smears if sm["is_smear_frame"]]
    return smears
