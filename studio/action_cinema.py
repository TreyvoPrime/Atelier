"""Wave 2 & Wave 3: Dynamic Anime Action Camera Grammar, Beat-Synced Rapid Cuts,
180-Axis & Match-Cut Framing, and 9:16 Safe-Zone Tracking.

Pure Python/NumPy implementation (zero bpy dependency at import time) designed to
complement studio.cinema, director.core, director.orchestrator, and storyforge.hierarchy.
"""
from copy import deepcopy
from dataclasses import dataclass, field
import math
import numpy as np

from storyforge.hierarchy import DELIVERY_FORMATS


ACTION_CAMERA_MOVES = (
    "whip_pan",
    "crash_zoom",
    "dutch_tilt",
    "impact_shake",
    "snap_orbit",
    "match_cut_push",
    "aerial_dive",
    "lateral_parallax_track",
)

RAPID_CUT_MIN_SEC = 0.4
RAPID_CUT_MAX_SEC = 1.5

WAVE3_TRANSITIONS = (
    "cut",
    "dissolve",
    "fade",
    "whip_blur",
    "crimson_flash",
    "match_cut",
)


def _normalize(v):
    arr = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(arr))
    return arr / n if n > 1e-8 else np.array([0.0, 1.0, 0.0], dtype=np.float64)


def _rotate_around_axis(vec, axis, angle_rad):
    """Rodrigues rotation formula."""
    k = _normalize(axis)
    v = np.asarray(vec, dtype=np.float64)
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return v * c + np.cross(k, v) * s + k * float(np.dot(k, v)) * (1.0 - c)


def _whip_ease(t):
    """High-kurtosis S-curve for anime whip-pans (peaks angular velocity at t=0.5)."""
    t = float(np.clip(t, 0.0, 1.0))
    t4 = t ** 4
    omt4 = (1.0 - t) ** 4
    return t4 / max(1e-12, t4 + omt4)


def compute_beat_dutch_tilt(beat, profile=None, *, max_roll_deg=18.0):
    """Compute motivated Dutch tilt angle (degrees) from EmotionalBeat & ProductionDirectionProfile."""
    if beat is None:
        return 0.0
    purpose = str(getattr(beat, "purpose", "")).lower()
    cam_emph = str(getattr(beat, "camera_emphasis", "")).lower()
    s_emo = str(getattr(beat, "start_emotion", "neutral")).lower()
    e_emo = str(getattr(beat, "end_emotion", "neutral")).lower()

    peak_keywords = ("climax", "impact", "reveal", "combat", "shock", "clash", "strike", "betrayal")
    is_peak = any(k in purpose for k in peak_keywords) or cam_emph in ("climax", "impact", "dutch")
    emo_shift = s_emo != e_emo

    if not is_peak and not emo_shift:
        return 0.0

    intensity = 0.85 if is_peak else 0.45
    if profile is not None:
        cam_style = str(getattr(profile, "camera_style", "deliberate_classic"))
        if cam_style == "deliberate_classic":
            intensity *= 0.45
        elif cam_style == "dynamic_tracking":
            intensity *= 1.0
        if getattr(profile, "allow_stillness", True) and getattr(beat, "silence_after_sec", 0.0) >= 0.4:
            intensity *= 0.5

    sign = 1.0 if (hash(getattr(beat, "beat_id", "b0")) % 2 == 0) else -1.0
    return round(sign * min(float(max_roll_deg), float(max_roll_deg) * intensity), 3)


def evaluate_action_camera(shot_spec, t_norm, *, beat=None, profile=None):
    """Evaluate dynamic anime action camera pose at normalized time t_norm in [0, 1]."""
    t = float(np.clip(t_norm, 0.0, 1.0))
    eye = np.asarray(shot_spec.get("eye", [0.0, -3.5, 1.5]), dtype=np.float64).copy()
    aim = np.asarray(shot_spec.get("aim", [0.0, 0.0, 1.4]), dtype=np.float64).copy()
    lens_mm = float(shot_spec.get("lens", shot_spec.get("lens_mm", 50.0)))
    sensor_w = float(shot_spec.get("sensor", 36.0))
    move = str(shot_spec.get("movement", "static"))
    roll_deg = float(shot_spec.get("roll", 0.0))
    motion_blur_hint = 0.0

    if abs(roll_deg) < 1e-6 and beat is not None:
        roll_deg = compute_beat_dutch_tilt(beat, profile=profile)

    up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    along = _normalize(aim - eye)
    right = _normalize(np.cross(along, up))

    if move == "whip_pan":
        sweep_deg = float(shot_spec.get("sweep_deg", 68.0))
        w = _whip_ease(t)
        offset = aim - eye
        rotated = _rotate_around_axis(offset, up, math.radians(sweep_deg * w))
        aim = eye + rotated
        eps = 0.01
        dw = (_whip_ease(min(1.0, t + eps)) - _whip_ease(max(0.0, t - eps))) / (2.0 * eps)
        motion_blur_hint = float(np.clip(dw / 4.0, 0.0, 1.0))
    elif move == "crash_zoom":
        zoom_mult = float(shot_spec.get("zoom_multiplier", 2.1))
        k = 1.0 - math.exp(-6.5 * t)
        k /= (1.0 - math.exp(-6.5))
        lens_mm = lens_mm * (1.0 + (zoom_mult - 1.0) * k)
        dolly_comp = float(shot_spec.get("dolly_comp_m", 0.35))
        eye = eye - along * (dolly_comp * k)
        motion_blur_hint = float(np.clip(math.exp(-6.5 * t), 0.0, 1.0))
    elif move == "dutch_tilt":
        target_roll = float(shot_spec.get("target_roll_deg", roll_deg or 14.0))
        s = t * t * (3.0 - 2.0 * t)
        roll_deg = target_roll * s
    elif move == "impact_shake":
        req_amp = float(shot_spec.get("shake_amp", 0.25))
        max_shake = float(getattr(profile, "max_camera_shake", 0.55)) if profile is not None else 0.55
        amp = min(req_amp, max_shake)
        freq = float(shot_spec.get("shake_freq", 38.0))
        decay = float(shot_spec.get("shake_decay", 6.0))
        env = math.exp(-decay * t)
        dx = amp * env * math.sin(freq * t)
        dz = amp * 0.7 * env * math.cos(freq * 1.3 * t)
        eye = eye + right * dx + up * dz
        aim = aim + right * (dx * 0.65) + up * (dz * 0.65)
        motion_blur_hint = float(np.clip(env * amp * 2.0, 0.0, 1.0))
    elif move == "snap_orbit":
        orbit_deg = float(shot_spec.get("orbit_deg", 75.0))
        w = _whip_ease(t)
        offset = eye - aim
        eye = aim + _rotate_around_axis(offset, up, math.radians(orbit_deg * w))
        motion_blur_hint = float(np.clip(math.sin(t * math.pi), 0.0, 1.0))
    elif move == "match_cut_push":
        dist = float(shot_spec.get("distance", 0.65))
        eye = eye + along * (dist * (t ** 2))
        motion_blur_hint = float(np.clip(t * 0.6, 0.0, 1.0))
    elif move == "aerial_dive":
        start_alt = float(shot_spec.get("start_altitude_m", 28.0))
        start_back = float(shot_spec.get("start_back_m", 18.0))
        lat_sweep = float(shot_spec.get("lateral_sweep_m", 8.0))
        bank_deg = float(shot_spec.get("bank_deg", 10.0))
        rem = (1.0 - t) ** 2.2
        along_xy = _normalize(np.array([along[0], along[1], 0.0], dtype=np.float64))
        eye = eye + up * (start_alt * rem) - along_xy * (start_back * rem) + right * (lat_sweep * rem)
        roll_deg = roll_deg + bank_deg * math.sin(math.pi * t)
        motion_blur_hint = float(np.clip(0.35 + 0.55 * math.sin(math.pi * (1.0 - rem)), 0.0, 1.0))
    elif move == "lateral_parallax_track":
        track_dist = float(shot_spec.get("track_distance_m", 4.5))
        direction = str(shot_spec.get("direction", "right")).lower()
        sign = -1.0 if direction == "left" else 1.0
        follow_ratio = float(np.clip(shot_spec.get("aim_follow_ratio", 0.75), 0.0, 1.0))
        bob_amp = float(shot_spec.get("bob_amp_m", 0.06))
        bob_freq = float(shot_spec.get("bob_freq", 16.0))
        s = t * t * (3.0 - 2.0 * t)
        lat_offset = right * (sign * track_dist * (s - 0.5))
        bob_z = up * (bob_amp * math.sin(bob_freq * t))
        eye = eye + lat_offset + bob_z
        aim = aim + lat_offset * follow_ratio + bob_z * 0.4
        motion_blur_hint = float(np.clip(abs(track_dist) * 0.12 * math.sin(math.pi * t) + 0.15, 0.0, 1.0))

    fov_deg = 2.0 * math.degrees(math.atan(sensor_w / (2.0 * max(1.0, lens_mm))))
    return {
        "eye": [round(float(x), 5) for x in eye],
        "aim": [round(float(x), 5) for x in aim],
        "lens_mm": round(lens_mm, 3),
        "roll_deg": round(roll_deg, 3),
        "fov_deg": round(fov_deg, 3),
        "motion_blur_hint": round(motion_blur_hint, 4),
    }


def build_transition_descriptor(
    kind,
    *,
    duration_frames=2,
    direction="left",
    color=(0.88, 0.08, 0.18, 1.0),
    blur_px=48.0,
    flash_peak=0.85,
):
    """Build a Wave 3 1-2 frame transition descriptor for edit/compositor pipelines."""
    k = str(kind).lower()
    if k not in WAVE3_TRANSITIONS:
        raise ValueError(f"Unsupported Wave 3 transition: {kind}")

    frames = max(1, min(2, int(duration_frames))) if k in ("whip_blur", "crimson_flash") else max(1, int(duration_frames))
    dir_norm = "right" if str(direction).lower() == "right" else "left"

    if k == "whip_blur":
        return {
            "kind": "whip_blur",
            "duration_frames": frames,
            "direction": dir_norm,
            "blur_px": float(max(8.0, blur_px)),
            "vertical_blur_px": 0.0,
            "blend_mode": "ALPHA_OVER",
        }
    if k == "crimson_flash":
        rgba = tuple(float(c) for c in color[:4]) if len(color) >= 4 else (*color[:3], 1.0)
        return {
            "kind": "crimson_flash",
            "duration_frames": frames,
            "color": rgba,
            "peak_alpha": float(np.clip(flash_peak, 0.1, 1.0)),
            "blend_mode": "ADD",
        }
    return {
        "kind": k,
        "duration_frames": frames if k in ("dissolve", "fade") else 0,
        "blend_mode": "ALPHA_OVER",
    }


def evaluate_loop_seam(first_shot, last_shot):
    """Evaluate seamless loop-out (last_shot) -> loop-in (first_shot) continuity."""
    mc = compute_match_cut_frame(last_shot, first_shot)
    last_tx = last_shot.get("transition", "cut")
    seam_tx = last_tx if last_tx in ("whip_blur", "crimson_flash", "match_cut") else "crimson_flash"
    return {
        "continuity_score": mc["continuity_score"],
        "recommended_roll_deg": mc["recommended_roll_deg"],
        "aim_lead_offset": mc["aim_lead_offset"],
        "seam_transition": build_transition_descriptor(seam_tx, duration_frames=2),
        "loop_aligned": mc["continuity_score"] >= 0.75,
    }


def sequence_beat_cuts(
    shots,
    *,
    bpm=128.0,
    min_sec=RAPID_CUT_MIN_SEC,
    max_sec=RAPID_CUT_MAX_SEC,
    fps=24,
    loop_match=True,
    alternate_grades=True,
):
    """Snap a shot sequence to beat-locked rapid cuts (0.4s-1.5s) with Wave 3 transitions & loop matching."""
    if not shots:
        return {"shots": [], "bpm": float(bpm), "beat_sec": 60.0 / max(1.0, float(bpm)), "total_seconds": 0.0, "loop_seam": None}

    beat_sec = 60.0 / max(1.0, float(bpm))
    fps_i = max(12, int(fps))
    min_s = max(0.25, float(min_sec))
    max_s = max(min_s, float(max_sec))

    sequenced = []
    cursor_frame = 0
    for idx, raw in enumerate(shots):
        sh = deepcopy(raw)
        raw_sec = float(sh.get("seconds", beat_sec * 2.0))
        best_beats = max(1, round(raw_sec / beat_sec))
        snapped_sec = best_beats * beat_sec
        while snapped_sec < min_s and (best_beats + 1) * beat_sec <= max_s:
            best_beats += 1
            snapped_sec = best_beats * beat_sec
        while snapped_sec > max_s and best_beats > 1:
            best_beats -= 1
            snapped_sec = best_beats * beat_sec
        snapped_sec = float(np.clip(snapped_sec, min_s, max_s))
        frame_count = max(1, round(snapped_sec * fps_i))
        quantized_sec = round(frame_count / float(fps_i), 4)

        sh["seconds"] = quantized_sec
        sh["beat_count"] = best_beats
        sh["start_frame"] = cursor_frame + 1
        sh["end_frame"] = cursor_frame + frame_count
        cursor_frame += frame_count

        if alternate_grades and "visual_mode" not in sh:
            if idx == 0:
                sh["visual_mode"] = "aerial_establish"
            elif idx % 2 == 1:
                sh["visual_mode"] = "cool_tactical_hud"
            else:
                sh["visual_mode"] = "warm_lateral_track"

        tx = sh.get("transition", "cut")
        if tx in ("whip_blur", "crimson_flash"):
            sh["transition_descriptor"] = build_transition_descriptor(
                tx,
                duration_frames=sh.get("transition_frames", 2),
                direction="right" if idx % 2 else "left",
            )
        elif idx > 0 and idx % 4 == 0 and tx == "cut":
            sh["transition"] = "whip_blur"
            sh["transition_descriptor"] = build_transition_descriptor("whip_blur", duration_frames=2, direction="left")

        sequenced.append(sh)

    loop_seam = None
    if loop_match and len(sequenced) >= 2:
        loop_seam = evaluate_loop_seam(sequenced[0], sequenced[-1])
        if not loop_seam["loop_aligned"]:
            sequenced[-1]["aim"] = list(sequenced[0].get("aim", sequenced[-1].get("aim", [0.0, 0.0, 1.4])))
            sequenced[-1]["roll"] = loop_seam["recommended_roll_deg"]
            loop_seam = evaluate_loop_seam(sequenced[0], sequenced[-1])
        sequenced[-1]["loop_seam_transition"] = loop_seam["seam_transition"]

    return {
        "shots": sequenced,
        "bpm": float(bpm),
        "beat_sec": round(beat_sec, 4),
        "fps": fps_i,
        "total_frames": cursor_frame,
        "total_seconds": round(cursor_frame / float(fps_i), 4),
        "loop_seam": loop_seam,
    }


def validate_180_axis(shots, line_of_action=None):
    """Check 3D 180-degree staging axis across a shot sequence."""
    if not shots:
        return {"passed": True, "violations": []}

    if line_of_action is not None:
        p1 = np.asarray(line_of_action[0], dtype=np.float64)[:2]
        p2 = np.asarray(line_of_action[1], dtype=np.float64)[:2]
        axis = p2 - p1
        origin = p1
    else:
        first_aim = np.asarray(shots[0].get("aim", [0.0, 0.0, 1.4]), dtype=np.float64)[:2]
        first_eye = np.asarray(shots[0].get("eye", [0.0, -3.5, 1.5]), dtype=np.float64)[:2]
        fwd = first_aim - first_eye
        axis = np.array([-fwd[1], fwd[0]], dtype=np.float64)
        origin = first_aim

    if float(np.linalg.norm(axis)) < 1e-8:
        axis = np.array([1.0, 0.0], dtype=np.float64)

    violations = []
    ref_side = None
    for idx, sh in enumerate(shots):
        eye_2d = np.asarray(sh.get("eye", [0.0, -3.5, 1.5]), dtype=np.float64)[:2]
        rel = eye_2d - origin
        cross_z = float(axis[0] * rel[1] - axis[1] * rel[0])
        side = 1 if cross_z >= 0.0 else -1
        if ref_side is None:
            ref_side = side
        elif side != ref_side and not sh.get("intentional_axis_break", False):
            violations.append({
                "shot_index": idx,
                "shot_id": sh.get("id", f"shot_{idx}"),
                "issue": "180_degree_axis_crossing",
                "cross_z": round(cross_z, 4),
            })

    return {"passed": len(violations) == 0, "violations": violations}


def suggest_axis_safe_eye(prev_eye, aim, desired_eye, line_of_action=None):
    """Reflect desired_eye across the line-of-action if it crosses the 180-degree boundary."""
    p_eye = np.asarray(prev_eye, dtype=np.float64)
    p_aim = np.asarray(aim, dtype=np.float64)
    d_eye = np.asarray(desired_eye, dtype=np.float64)

    if line_of_action is not None:
        origin = np.asarray(line_of_action[0], dtype=np.float64)[:2]
        axis = np.asarray(line_of_action[1], dtype=np.float64)[:2] - origin
    else:
        origin = p_aim[:2]
        fwd = p_aim[:2] - p_eye[:2]
        axis = np.array([-fwd[1], fwd[0]], dtype=np.float64)

    axis_u = axis / max(1e-8, float(np.linalg.norm(axis)))
    rel_prev = p_eye[:2] - origin
    rel_des = d_eye[:2] - origin
    c_prev = axis_u[0] * rel_prev[1] - axis_u[1] * rel_prev[0]
    c_des = axis_u[0] * rel_des[1] - axis_u[1] * rel_des[0]

    if c_prev * c_des >= 0.0:
        return [round(float(x), 4) for x in d_eye]

    proj = float(np.dot(rel_des, axis_u)) * axis_u
    reflected_2d = origin + (2.0 * proj - rel_des)
    return [round(float(reflected_2d[0]), 4), round(float(reflected_2d[1]), 4), round(float(d_eye[2]), 4)]


def compute_match_cut_frame(outgoing_shot, incoming_shot, subject_velocity=(0.0, 0.0, 0.0)):
    """Compute match-cut continuity metrics and aim alignment across a cut."""
    out_fwd = _normalize(np.asarray(outgoing_shot["aim"], dtype=np.float64) - np.asarray(outgoing_shot["eye"], dtype=np.float64))
    in_fwd = _normalize(np.asarray(incoming_shot["aim"], dtype=np.float64) - np.asarray(incoming_shot["eye"], dtype=np.float64))
    dir_align = float(np.clip(np.dot(out_fwd, in_fwd), -1.0, 1.0))

    vel = np.asarray(subject_velocity, dtype=np.float64)
    speed = float(np.linalg.norm(vel))
    aim_lead = (vel / speed * min(0.45, speed * 0.05)) if speed > 1e-6 else np.zeros(3)

    roll_out = float(outgoing_shot.get("roll", 0.0))
    roll_in = float(incoming_shot.get("roll", 0.0))
    roll_delta = abs(roll_in - roll_out)
    continuity_score = round(float(np.clip(0.5 * (dir_align + 1.0) * (1.0 - min(0.5, roll_delta / 60.0)), 0.0, 1.0)), 4)

    return {
        "continuity_score": continuity_score,
        "recommended_roll_deg": round(roll_out * 0.85, 3),
        "aim_lead_offset": [round(float(x), 4) for x in aim_lead],
    }


class VerticalSafeZoneTracker:
    """Projects 3D subject points into 9:16 vertical social framing and enforces safe-zone margins."""

    def __init__(self, delivery_format="vertical_social", sensor_width_mm=36.0):
        fmt = DELIVERY_FORMATS.get(delivery_format, DELIVERY_FORMATS["vertical_social"])
        self.aspect = float(fmt["aspect"])
        self.safe_margin = float(fmt["safe_margin"])
        self.sensor_width_mm = float(sensor_width_mm)
        self.top_margin = max(self.safe_margin, 0.14 if self.aspect < 1.0 else 0.06)
        self.bottom_margin = max(self.safe_margin, 0.22 if self.aspect < 1.0 else 0.10)
        self.side_margin = 0.08 if self.aspect < 1.0 else 0.06

    def project_point(self, point_xyz, eye, aim, lens_mm=50.0, roll_deg=0.0):
        """Project 3D world point to normalized screen (u, v) in [0, 1]^2 and depth."""
        p = np.asarray(point_xyz, dtype=np.float64)
        e = np.asarray(eye, dtype=np.float64)
        a = np.asarray(aim, dtype=np.float64)

        fwd = _normalize(a - e)
        world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        if abs(float(np.dot(fwd, world_up))) > 0.999:
            world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        right = _normalize(np.cross(fwd, world_up))
        up = _normalize(np.cross(right, fwd))

        if abs(roll_deg) > 1e-6:
            r_rad = math.radians(roll_deg)
            right = _rotate_around_axis(right, fwd, r_rad)
            up = _rotate_around_axis(up, fwd, r_rad)

        rel = p - e
        z_cam = float(np.dot(rel, fwd))
        if z_cam <= 1e-4:
            return {"u": -1.0, "v": -1.0, "depth_m": z_cam, "in_front": False}

        x_cam = float(np.dot(rel, right))
        y_cam = float(np.dot(rel, up))

        tan_half_x = (self.sensor_width_mm * 0.5) / max(1.0, float(lens_mm))
        tan_half_y = tan_half_x / self.aspect

        ndc_x = (x_cam / z_cam) / tan_half_x
        ndc_y = (y_cam / z_cam) / tan_half_y

        u = 0.5 + 0.5 * ndc_x
        v = 0.5 - 0.5 * ndc_y
        return {"u": round(u, 4), "v": round(v, 4), "depth_m": round(z_cam, 4), "in_front": True}

    def evaluate_points(self, named_points, eye, aim, lens_mm=50.0, roll_deg=0.0):
        """Check whether all named 3D points fall inside the 9:16 safe zone."""
        projections = {}
        out_of_bounds = []
        for name, pt in named_points.items():
            proj = self.project_point(pt, eye, aim, lens_mm=lens_mm, roll_deg=roll_deg)
            projections[name] = proj
            in_u = self.side_margin <= proj["u"] <= (1.0 - self.side_margin)
            in_v = self.top_margin <= proj["v"] <= (1.0 - self.bottom_margin)
            if not (proj["in_front"] and in_u and in_v):
                out_of_bounds.append(name)

        head_proj = projections.get("head")
        headroom_ok = True
        if head_proj is not None:
            headroom_ok = head_proj["in_front"] and (head_proj["v"] >= self.top_margin)

        pullback_factor = 1.0
        aim_z_shift = 0.0
        if out_of_bounds:
            max_excursion = max(
                max(abs(projections[n]["u"] - 0.5) / max(0.05, 0.5 - self.side_margin),
                    abs(projections[n]["v"] - 0.5) / max(0.05, 0.5 - self.bottom_margin))
                for n in out_of_bounds
                if projections[n]["in_front"]
            ) if any(projections[n]["in_front"] for n in out_of_bounds) else 1.35
            pullback_factor = round(max(1.12, min(2.2, max_excursion * 1.08)), 3)
            if not headroom_ok:
                aim_z_shift = 0.12

        return {
            "in_safe_zone": len(out_of_bounds) == 0,
            "headroom_ok": headroom_ok,
            "out_of_bounds_points": out_of_bounds,
            "projections": projections,
            "recommended_adjustment": {
                "pullback_factor": pullback_factor,
                "aim_z_shift": aim_z_shift,
            },
        }
