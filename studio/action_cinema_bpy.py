"""Wave 2 & Wave 3 Blender (bpy) Adapter for studio.action_cinema -> studio.cinema."""
from math import radians
import bpy
from mathutils import Vector

from studio.action_cinema import (
    ACTION_CAMERA_MOVES,
    VerticalSafeZoneTracker,
    evaluate_action_camera,
)


def apply_action_camera_rig_bpy(
    stage,
    shot,
    offset,
    fps,
    *,
    beat=None,
    profile=None,
    safe_zone_points=None,
    delivery_format="vertical_social",
):
    """Build and keyframe a Blender camera rig driven by Wave 2/3 action camera grammar."""
    data = bpy.data.cameras.new(shot["id"])
    obj = bpy.data.objects.new(shot["id"], data)
    stage.collection.objects.link(obj)
    obj["shot_id"] = shot["id"]
    obj["revision"] = shot.get("revision", 1)
    obj["wave2_action_camera"] = True
    obj["wave3_camera_move"] = shot.get("movement", "static")

    data.type = shot.get("projection", "PERSP")
    data.clip_start = shot.get("near", 0.1)
    data.clip_end = shot.get("far", 1000.0)
    data.sensor_width = shot.get("sensor", 36.0)
    data.lens = float(shot.get("lens", 50.0))
    data.show_composition_thirds = True
    data.show_safe_areas = True
    data.dof.use_dof = "aperture" in shot
    data.dof.aperture_fstop = shot.get("aperture", 5.6)

    count = max(1, round(float(shot["seconds"]) * float(fps)))
    tracker = VerticalSafeZoneTracker(delivery_format, sensor_width_mm=data.sensor_width) if safe_zone_points else None

    rotation = None
    max_blur_hint = 0.0
    safe_adjustments = []

    for index in range(count):
        t = index / max(1, count - 1)
        frame = offset + index
        cam_eval = evaluate_action_camera(shot, t, beat=beat, profile=profile)
        eye = Vector(cam_eval["eye"])
        aim = Vector(cam_eval["aim"])
        lens_mm = float(cam_eval["lens_mm"])
        roll_deg = float(cam_eval["roll_deg"])

        if tracker is not None:
            sz = tracker.evaluate_points(safe_zone_points, tuple(eye), tuple(aim), lens_mm=lens_mm, roll_deg=roll_deg)
            if not sz["in_safe_zone"]:
                adj = sz["recommended_adjustment"]
                along = (aim - eye)
                if along.length > 1e-6:
                    eye = aim - along * float(adj["pullback_factor"])
                    aim.z += float(adj["aim_z_shift"])
                safe_adjustments.append({"frame": frame, "pullback": adj["pullback_factor"]})

        if (aim - eye).length < 1e-3:
            raise ValueError("Action camera intersects its target")

        obj.location = eye
        obj.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
        obj.rotation_euler.rotate_axis("Z", radians(roll_deg))
        if rotation is not None:
            obj.rotation_euler.make_compatible(rotation)
        rotation = obj.rotation_euler.copy()

        data.lens = lens_mm
        data.dof.focus_distance = max(0.05, float(shot.get("focus", (aim - eye).length)) + float(shot.get("focus_shift", 0.0)) * t)

        obj.keyframe_insert("location", frame=frame)
        obj.keyframe_insert("rotation_euler", frame=frame)
        data.keyframe_insert("lens", frame=frame)
        data.dof.keyframe_insert("focus_distance", frame=frame)
        max_blur_hint = max(max_blur_hint, float(cam_eval["motion_blur_hint"]))

    obj["wave2_motion_blur_hint"] = round(max_blur_hint, 4)
    obj["wave2_safe_zone_adjustments"] = len(safe_adjustments)
    marker = stage.timeline_markers.new(shot["id"], frame=offset)
    marker.camera = obj
    return {
        "camera": obj,
        "frames": count,
        "movement": shot.get("movement", "static"),
        "max_motion_blur_hint": max_blur_hint,
        "safe_adjustments": safe_adjustments,
    }
