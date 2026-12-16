"""Wave 2: Combat Animation & Motion Sculpting (Stepped Cadence, Sakuga Timing & Smear Vectors).

Pure Python/NumPy implementation (zero bpy dependency at import time) designed to
complement animation.performance, studio.contact_motion, and director.genesis.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass
class CombatTimingSpec:
    """Parameters for an anime anticipation -> strike -> hitstop -> overshoot -> settle curve."""

    anticipation_end: float = 0.22
    anticipation_depth: float = 0.18
    impact_t: float = 0.42
    hitstop_duration: float = 0.14
    hitstop_jitter: float = 0.015
    overshoot_t: float = 0.72
    overshoot_amount: float = 0.16
    strike_power: float = 3.0


def evaluate_combat_timing_curve(t_norm, spec: CombatTimingSpec | None = None):
    """Evaluate a piecewise sakuga combat timing curve at normalized time t_norm in [0, 1].

    Phases:
      1. [0, anticipation_end]: smooth wind-up dip to -anticipation_depth
      2. [anticipation_end, impact_t]: explosive power-ease strike to 1.0
      3. [impact_t, impact_t + hitstop_duration]: zero-velocity hitstop freeze plateau at 1.0
      4. [hitstop_end, overshoot_t]: elastic overshoot peak at 1.0 + overshoot_amount
      5. [overshoot_t, 1.0]: critically damped settle back to 1.0
    """
    spec = spec or CombatTimingSpec()
    t = float(np.clip(t_norm, 0.0, 1.0))
    t_ant = float(spec.anticipation_end)
    t_imp = float(spec.impact_t)
    t_hit_end = min(float(spec.overshoot_t) - 1e-4, t_imp + float(spec.hitstop_duration))
    t_ovr = float(spec.overshoot_t)
    ant_d = float(spec.anticipation_depth)
    ovr_a = float(spec.overshoot_amount)

    if t <= t_ant:
        u = t / max(1e-6, t_ant)
        # Smooth wind-up dip
        s = math.sin(u * math.pi * 0.5)
        return -ant_d * (s * s)

    if t <= t_imp:
        u = (t - t_ant) / max(1e-6, t_imp - t_ant)
        # Explosive acceleration into impact
        p = u ** float(spec.strike_power)
        return -ant_d + (1.0 + ant_d) * p

    if t <= t_hit_end:
        # Exact hitstop freeze plateau (with optional micro-vibration if configured)
        if spec.hitstop_jitter > 0.0:
            u = (t - t_imp) / max(1e-6, t_hit_end - t_imp)
            return 1.0 + spec.hitstop_jitter * math.sin(u * math.pi * 6.0) * (1.0 - u)
        return 1.0

    if t <= t_ovr:
        u = (t - t_hit_end) / max(1e-6, t_ovr - t_hit_end)
        s = math.sin(u * math.pi * 0.5)
        return 1.0 + ovr_a * s

    u = (t - t_ovr) / max(1e-6, 1.0 - t_ovr)
    # Critically damped settle from 1.0 + ovr_a -> 1.0
    s = 1.0 - u
    return 1.0 + ovr_a * (s * s * (3.0 - 2.0 * s) if False else (s * s))


def quantize_to_stepped_cadence(
    frames,
    values,
    *,
    step_mode="twos",
    hold_frames=None,
    velocity_ones_threshold=None,
):
    """Quantize continuous animation values onto anime stepped-twos / stepped-threes cadence.

    Args:
        frames: 1D sequence of integer frame numbers (e.g. range(1, 25))
        values: array-like of shape (N,) or (N, D)
        step_mode: 'ones' (step=1), 'twos' (step=2), 'threes' (step=3), or 'adaptive'
        hold_frames: optional set/list of frame numbers that must preserve exact unquantized values
        velocity_ones_threshold: for 'adaptive' mode, per-frame delta above which cadence drops to ones
    """
    frames_arr = np.asarray(frames, dtype=np.int64)
    vals_arr = np.asarray(values, dtype=np.float64)
    if len(frames_arr) != len(vals_arr):
        raise ValueError("frames and values must have identical length")
    if len(frames_arr) == 0:
        return vals_arr.copy()

    holds = set(int(f) for f in (hold_frames or ()))
    mode = str(step_mode).lower()
    if mode not in ("ones", "twos", "threes", "adaptive"):
        raise ValueError(f"Unsupported step_mode '{step_mode}'")

    if mode == "ones":
        return vals_arr.copy()

    step = 2 if mode == "twos" else (3 if mode == "threes" else 2)
    out = vals_arr.copy()

    # Precompute frame-to-frame speed for adaptive cadence
    if mode == "adaptive":
        thresh = float(velocity_ones_threshold if velocity_ones_threshold is not None else 0.12)
        diffs = np.zeros(len(vals_arr), dtype=np.float64)
        if vals_arr.ndim == 1:
            diffs[1:] = np.abs(np.diff(vals_arr))
        else:
            diffs[1:] = np.linalg.norm(np.diff(vals_arr, axis=0), axis=-1)
    else:
        thresh = float("inf")
        diffs = np.zeros(len(vals_arr), dtype=np.float64)

    anchor_idx = 0
    for i in range(len(frames_arr)):
        f = int(frames_arr[i])
        if f in holds:
            anchor_idx = i
            out[i] = vals_arr[i]
            continue
        if mode == "adaptive" and diffs[i] >= thresh:
            anchor_idx = i
            out[i] = vals_arr[i]
            continue
        if (i - anchor_idx) % step == 0:
            anchor_idx = i
        out[i] = vals_arr[anchor_idx]

    return out


def sample_combat_curve(num_frames, spec: CombatTimingSpec | None = None, *, step_mode="twos", hold_frames=None):
    """Sample a full combat timing curve across num_frames with stepped cadence quantization."""
    n = max(2, int(num_frames))
    frames = np.arange(1, n + 1, dtype=np.int64)
    ts = np.linspace(0.0, 1.0, n, dtype=np.float64)
    raw = np.array([evaluate_combat_timing_curve(t, spec) for t in ts], dtype=np.float64)
    quantized = quantize_to_stepped_cadence(frames, raw, step_mode=step_mode, hold_frames=hold_frames)
    return {
        "frames": frames,
        "t_norm": ts,
        "raw_curve": raw,
        "stepped_curve": quantized,
        "step_mode": step_mode,
    }


def compute_smear_vectors(
    positions,
    dt,
    camera_eye,
    camera_aim,
    *,
    stretch_gain=0.35,
    max_stretch=2.5,
    smear_speed_threshold=2.5,
    trail_samples=4,
):
    """Compute camera-plane smear stretch vectors and arc-trail points for sakuga combat frames.

    Preserves approximate volume via perpendicular squash = 1 / sqrt(stretch_factor).
    """
    pts = np.asarray(positions, dtype=np.float64).reshape(-1, 3)
    dt = max(1e-6, float(dt))
    eye = np.asarray(camera_eye, dtype=np.float64)
    aim = np.asarray(camera_aim, dtype=np.float64)
    cam_fwd = aim - eye
    cam_fwd = cam_fwd / max(1e-8, float(np.linalg.norm(cam_fwd)))

    n = len(pts)
    velocities = np.zeros_like(pts)
    if n >= 2:
        velocities[0] = (pts[1] - pts[0]) / dt
        velocities[-1] = (pts[-1] - pts[-2]) / dt
        if n >= 3:
            velocities[1:-1] = (pts[2:] - pts[:-2]) / (2.0 * dt)

    results = []
    for i in range(n):
        v = velocities[i]
        speed = float(np.linalg.norm(v))
        # Project velocity onto camera image plane (orthogonal to cam_fwd)
        v_proj = v - float(np.dot(v, cam_fwd)) * cam_fwd
        proj_speed = float(np.linalg.norm(v_proj))
        smear_dir = v_proj / proj_speed if proj_speed > 1e-8 else np.array([1.0, 0.0, 0.0], dtype=np.float64)

        stretch = float(np.clip(1.0 + stretch_gain * max(0.0, proj_speed - smear_speed_threshold), 1.0, max_stretch))
        perp_squash = 1.0 / math.sqrt(stretch)
        is_smear = proj_speed >= smear_speed_threshold

        # Trail points behind current position along velocity vector
        trail_len = min(1.5, proj_speed * dt * 1.2) if is_smear else 0.0
        trail_pts = [
            (pts[i] - smear_dir * (trail_len * (k / max(1, trail_samples)))).tolist()
            for k in range(1, trail_samples + 1)
        ]

        results.append({
            "frame_index": i,
            "speed_mps": round(speed, 4),
            "camera_plane_speed_mps": round(proj_speed, 4),
            "smear_dir": [round(float(x), 5) for x in smear_dir],
            "stretch_factor": round(stretch, 4),
            "perp_squash": round(perp_squash, 4),
            "is_smear_frame": bool(is_smear),
            "trail_points": trail_pts,
        })

    return results
