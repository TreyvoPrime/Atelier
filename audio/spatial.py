"""True 3D Spatial Audio Engine: distance attenuation, ITD/ILD binaural panning, moving emitters, and portal occlusion."""
from math import acos, atan2, cos, degrees, radians, sin, sqrt
from pathlib import Path
import subprocess

import numpy as np

from audio.core import biquad_filter, db_to_linear, ensure_stereo, save_audio


def listener_from_blender_camera(cam_obj):
    """Extract listener world position, forward (-Z), and up (+Y) from an active Blender camera."""
    from mathutils import Vector
    mat = cam_obj.matrix_world
    pos = mat.translation
    fwd = (mat.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    up = (mat.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
    return {
        "position": [round(float(pos.x), 4), round(float(pos.y), 4), round(float(pos.z), 4)],
        "forward": [round(float(fwd.x), 4), round(float(fwd.y), 4), round(float(fwd.z), 4)],
        "up": [round(float(up.x), 4), round(float(up.y), 4), round(float(up.z), 4)],
    }


def _norm(v):
    mag = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if mag < 1e-8:
        return (0.0, 1.0, 0.0), 0.0
    return (v[0] / mag, v[1] / mag, v[2] / mag), mag


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _interp_position(pos_or_keyframes, t_s):
    if isinstance(pos_or_keyframes, (list, tuple)) and pos_or_keyframes and isinstance(pos_or_keyframes[0], (int, float)):
        return [float(pos_or_keyframes[0]), float(pos_or_keyframes[1]), float(pos_or_keyframes[2])]
    kfs = sorted(pos_or_keyframes, key=lambda k: k["time_s"])
    if t_s <= kfs[0]["time_s"]:
        return list(kfs[0]["position"])
    if t_s >= kfs[-1]["time_s"]:
        return list(kfs[-1]["position"])
    for a, b in zip(kfs, kfs[1:]):
        if a["time_s"] <= t_s <= b["time_s"]:
            u = (t_s - a["time_s"]) / max(1e-6, b["time_s"] - a["time_s"])
            return [a["position"][i] + (b["position"][i] - a["position"][i]) * u for i in range(3)]
    return [0.0, 0.0, 0.0]


def compute_spatial_parameters(emitter_pos, listener, *, ref_dist=2.0, max_dist=50.0, rolloff=1.0, emitter_forward=None, cone_inner_deg=60.0, cone_outer_deg=140.0, occlusion=0.0):
    """Compute distance attenuation, lateral azimuth [-1, 1], ITD samples at 48k, air absorption Hz, and occlusion gain."""
    lpos = listener.get("position", [0.0, 0.0, 0.0])
    lfwd, _ = _norm(listener.get("forward", [0.0, 1.0, 0.0]))
    lup, _ = _norm(listener.get("up", [0.0, 0.0, 1.0]))
    lright, _ = _norm(_cross(lfwd, lup))

    delta = (emitter_pos[0] - lpos[0], emitter_pos[1] - lpos[1], emitter_pos[2] - lpos[2])
    dir_vec, dist_m = _norm(delta)

    # Inverse-distance clamp rolloff smoothed cleanly to 0 at max_dist
    eff_d = max(ref_dist, dist_m)
    att = (ref_dist / eff_d) ** max(0.1, float(rolloff))
    if dist_m >= max_dist:
        att = 0.0
    elif dist_m > max_dist * 0.75:
        att *= max(0.0, 1.0 - (dist_m - max_dist * 0.75) / (max_dist * 0.25))

    # Directional cone check if source is oriented
    if emitter_forward is not None and dist_m > 1e-4:
        ef, _ = _norm(emitter_forward)
        to_listener = (-dir_vec[0], -dir_vec[1], -dir_vec[2])
        ang = degrees(acos(max(-1.0, min(1.0, _dot(ef, to_listener)))))
        if ang > cone_inner_deg:
            t_cone = min(1.0, (ang - cone_inner_deg) / max(1.0, cone_outer_deg - cone_inner_deg))
            att *= 1.0 - 0.65 * t_cone

    # Occlusion attenuation & lowpass cutoff darkening
    occ = max(0.0, min(1.0, float(occlusion)))
    att *= (1.0 - 0.78 * occ)

    pan = max(-1.0, min(1.0, _dot(dir_vec, lright)))
    front_dot = _dot(dir_vec, lfwd)
    air_lp_hz = max(1200.0, min(18000.0, 18000.0 - dist_m * 210.0 - occ * 11500.0 - max(0.0, -front_dot) * 2800.0))

    return {
        "distance_m": round(dist_m, 3),
        "pan": round(pan, 4),
        "attenuation": round(att, 4),
        "itd_ms": round(pan * 0.62, 4),
        "air_lowpass_hz": round(air_lp_hz, 1),
        "occlusion": occ,
    }


def compute_portal_occlusion(source_pos, listener_pos, room_openings=(), source_room_id=None, listener_room_id=None):
    """Estimate acoustic occlusion (0..1) between rooms using Interior Forge doorway open_ratio connectivity."""
    if not source_room_id or not listener_room_id or source_room_id == listener_room_id:
        return 0.0
    # Look for connecting doorway between source_room_id and listener_room_id
    connecting = [
        op for op in room_openings
        if source_room_id in op.get("rooms", op.get("connected_rooms", []))
        and listener_room_id in op.get("rooms", op.get("connected_rooms", []))
    ]
    if not connecting:
        # Separated by closed partitions -> strong approximate wall occlusion
        return 0.72
    best_open = max(float(op.get("open_ratio", 0.5)) for op in connecting)
    # Closed door (open_ratio=0) occludes 0.65; wide open door (1.0) occludes 0.12 for off-axis path
    return round(0.65 - 0.53 * best_open, 3)


class SpatialAudioEngine:
    """Renders 3D static and moving emitters via ITD/ILD binaural panning, air absorption, and occlusion."""

    def __init__(self, sample_rate=48000):
        self.sample_rate = int(sample_rate)

    def render_emitter(self, pcm, position, listener, *, clip_start_s=0.0, ref_dist=2.0, max_dist=50.0, rolloff=1.0, emitter_forward=None, occlusion=0.0, block_ms=40.0):
        """Render a static or keyframed-trajectory 3D source relative to listener position/orientation."""
        arr = ensure_stereo(pcm)
        mono = 0.5 * (arr[:, 0] + arr[:, 1])
        n = len(mono)
        sr = self.sample_rate
        block = max(64, int(round(block_ms * 0.001 * sr)))
        out = np.zeros((n, 2), dtype=np.float32)

        is_moving = isinstance(position, list) and position and isinstance(position[0], dict)
        # Apply global occlusion/distance HF darkening on static sources once for crisp efficiency
        static_params = None
        if not is_moving:
            static_params = compute_spatial_parameters(
                position, listener, ref_dist=ref_dist, max_dist=max_dist, rolloff=rolloff,
                emitter_forward=emitter_forward, occlusion=occlusion,
            )
            if static_params["air_lowpass_hz"] < 16500.0:
                mono = biquad_filter(mono, sr, "lowpass", cutoff_hz=static_params["air_lowpass_hz"])[:, 0]

        itd_max_samples = int(round(0.00065 * sr))
        for i0 in range(0, n, block):
            i1 = min(n, i0 + block)
            t_mid = clip_start_s + (0.5 * (i0 + i1)) / sr
            if is_moving:
                pos = _interp_position(position, t_mid)
                sp = compute_spatial_parameters(pos, listener, ref_dist=ref_dist, max_dist=max_dist, rolloff=rolloff, emitter_forward=emitter_forward, occlusion=occlusion)
            else:
                sp = static_params

            att = sp["attenuation"]
            pan = sp["pan"]
            # Equal-power pan + head-shadow ILD attenuation on far ear
            ang = (pan + 1.0) * (np.pi * 0.25)
            g_l = cos(ang) * 1.414 * att * (1.0 - 0.18 * max(0.0, pan))
            g_r = sin(ang) * 1.414 * att * (1.0 - 0.18 * max(0.0, -pan))
            delay_samps = int(round((sp["itd_ms"] * 0.001) * sr))

            seg = mono[i0:i1]
            # Delay the contralateral ear cleanly by ITD samples
            if delay_samps > 0:
                src_l0 = max(0, i0 - min(itd_max_samples, delay_samps))
                seg_l = mono[src_l0:src_l0 + len(seg)]
                if len(seg_l) < len(seg):
                    seg_l = np.pad(seg_l, (len(seg) - len(seg_l), 0))
                seg_r = seg
            elif delay_samps < 0:
                src_r0 = max(0, i0 - min(itd_max_samples, -delay_samps))
                seg_r = mono[src_r0:src_r0 + len(seg)]
                if len(seg_r) < len(seg):
                    seg_r = np.pad(seg_r, (len(seg) - len(seg_r), 0))
                seg_l = seg
            else:
                seg_l = seg
                seg_r = seg

            out[i0:i1, 0] = seg_l * g_l
            out[i0:i1, 1] = seg_r * g_r

        return out, {
            "method": "binaural_itd_ild_approximate",
            "distance_m": static_params["distance_m"] if static_params else "animated",
            "final_pan": static_params["pan"] if static_params else "animated",
        }


def render_sofa_hrtf(in_wav, sofa_path, out_wav):
    """Apply measured SOFA HRTF binaural spatialization via FFmpeg libmysofa when a SOFA file is supplied."""
    sofa = Path(sofa_path).resolve()
    if not sofa.is_file():
        raise FileNotFoundError(f"SOFA HRTF file not found: {sofa}")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(in_wav), "-af", f"sofalizer=sofa='{sofa.as_posix()}':type=freq", str(out_wav)]
    subprocess.run(cmd, check=True, timeout=60)
    return Path(out_wav).resolve()
