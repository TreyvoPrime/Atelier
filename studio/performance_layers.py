"""Non-destructive layers on a calibrated rig. All distances in metres."""

import numpy as np
from mathutils import Vector

from studio.contact_motion import ease
from studio.table_performance import pulse


def expressions(mesh, actor, cues, styles):
    xyz = np.empty(len(mesh.data.vertices) * 3, np.float32)
    mesh.data.vertices.foreach_get("co", xyz)
    x, y, z = xyz.reshape(-1, 3).T
    eye, sep, depth = actor["landmarks"]
    front = np.clip((depth - y) / 0.024, 0, 1)
    for side, sign in [("L", 1), ("R", -1)]:
        offset = sign * x - sep
        region = front * np.exp(
            -((offset / 0.026) ** 4) - (((z - eye - 0.023) / 0.012) ** 2)
        )
        if region.sum() < 1:
            raise ValueError(f"No brow region on {mesh.name} {side}")
        for label, shape in (
            ("inner", region * np.clip(0.5 - offset / 0.035, 0, 1)),
            ("outer", region * np.clip(0.5 + offset / 0.035, 0, 1)),
        ):
            key = mesh.shape_key_add(name=f"Brow.{side}.{label}", from_mix=False)
            key.slider_min = -1
            coords = xyz.copy()
            coords[2::3] += 0.009 * shape
            key.data.foreach_set("co", coords)
            for cue in cues:
                if cue.action != "express":
                    continue
                value = styles[cue.target][int(label == "outer")] / 0.009
                for f in range(cue.start, cue.end + 1, 2):
                    key.value = value * pulse(cue, f) * (1 if sign == 1 else 0.8)
                    key.keyframe_insert("value", frame=f)
                key.value = 0
                key.keyframe_insert("value", frame=cue.end)


def take(mesh, record, start, end):
    timeline = record["timeline"]
    if [r["frame"] for r in timeline] != list(range(start, end + 1)):
        raise ValueError("Take alignment differs from score")
    keys = mesh.data.shape_keys.key_blocks
    for k in ("jawOpen", "mouthFunnel", "mouthFrown"):
        for row in timeline:
            keys[k].value = row[k]
            keys[k].keyframe_insert("value", frame=row["frame"])


def attach(scene, rig, obj, hand, profile, grasp, place):
    """Bake world transforms about a local grip, then leave the rigid prop at rest."""
    if obj.parent or obj.constraints or obj.scale != Vector((1, 1, 1)):
        raise ValueError("Expected independent unit-scale prop")
    if grasp.start != scene.frame_start:
        raise ValueError("This binding supports an initially held object only")
    corners = [Vector(v) for v in obj.bound_box]
    previous = scene.frame_current
    obj.animation_data_clear()
    try:
        for f in range(grasp.start, place.end + 1):
            scene.frame_set(f)
            anchor = rig.matrix_world @ rig.pose.bones[hand].tail
            t = (f - place.start) / (place.end - place.start)
            obj.rotation_euler = (
                0,
                profile["pitch"] * (1 - ease(t * 2)),
                profile["yaw"],
            )
            rot = obj.rotation_euler.to_matrix()
            obj.location = anchor - rot @ Vector(profile["offset"])
            if obj.location.x > profile["near_edge"]:
                floor = profile["surface"] + 0.001 - min((rot @ p).z for p in corners)
                obj.location.z = max(floor, obj.location.z)
                obj.location.z += (floor - obj.location.z) * ease((t - 0.8) * 5)
            for k in ("location", "rotation_euler"):
                obj.keyframe_insert(k, frame=f)
    finally:
        scene.frame_set(previous)
