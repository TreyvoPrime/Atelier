"""Combat Animation & Temporal/Motion Sculpting (pure math + Blender-ready).

Provides hit-stop & stepped-twos temporal remapping, analytical underdamped
recoil trajectories, and velocity-aligned sakuga smear elongation factors.
Zero hard dependency on bpy so mathematical verification runs headlessly.
"""
from math import exp, sin, sqrt


def compute_hit_stop_time_map(
    total_frames: int,
    impact_frame: int,
    hit_stop_frames: int = 4,
    stepped_cadence: int = 2,
) -> dict[int, float]:
    """Map playback frames [1..total_frames] to monotonic source frames with an impact freeze.

    - Frames in [impact_frame, impact_frame + hit_stop_frames] hold at float(impact_frame).
    - Pre- and post-impact segments quantize to stepped_cadence (e.g. 2s) and
      converge cleanly to float(total_frames) at the final frame.
    """
    total = int(total_frames)
    impact = int(impact_frame)
    hold = max(0, int(hit_stop_frames))
    cadence = max(1, int(stepped_cadence))

    if total < 2:
        raise ValueError("total_frames must be >= 2")
    if not 1 <= impact <= total:
        raise ValueError(f"impact_frame ({impact}) must be in [1, {total}]")

    hold_end = min(total, impact + hold)
    time_map: dict[int, float] = {}

    # Pre-impact: [1, impact - 1]
    for f in range(1, impact):
        stepped = 1 + ((f - 1) // cadence) * cadence
        time_map[f] = float(min(impact - 1, stepped))

    # Impact freeze plateau: [impact, hold_end]
    for f in range(impact, hold_end + 1):
        time_map[f] = float(impact)

    # Post-impact catch-up: [hold_end + 1, total] -> [impact, total]
    rem_frames = total - hold_end
    if rem_frames > 0:
        span_src = float(total - impact)
        for f in range(hold_end + 1, total + 1):
            progress = (f - hold_end) / rem_frames
            raw_src = impact + progress * span_src
            # Quantize to stepped_cadence while preserving exact final frame
            if f == total:
                time_map[f] = float(total)
            else:
                q = impact + int(((raw_src - impact) // cadence) * cadence)
                time_map[f] = float(max(time_map[f - 1], min(total, q)))

    return time_map


def compute_damped_recoil_curve(
    frames: list[int] | range,
    impact_frame: int,
    impulse_vec: tuple[float, float, float],
    *,
    stiffness: float = 24.0,
    damping: float = 7.0,
    fps: float = 24.0,
) -> list[dict]:
    """Compute analytical underdamped harmonic recoil displacement & speed per frame."""
    if fps <= 0.0:
        raise ValueError("fps must be > 0")
    if stiffness <= 0.0 or damping < 0.0:
        raise ValueError("stiffness must be > 0 and damping >= 0")

    ix, iy, iz = [float(v) for v in impulse_vec]
    omega_n = sqrt(stiffness)
    zeta = min(0.95, damping / (2.0 * omega_n))
    omega_d = omega_n * sqrt(max(1e-6, 1.0 - zeta * zeta))

    results = []
    for f in frames:
        if f <= impact_frame:
            results.append({
                "frame": int(f),
                "displacement": (0.0, 0.0, 0.0),
                "envelope": 0.0,
                "speed": 0.0,
            })
            continue
        t = (f - impact_frame) / float(fps)
        env = exp(-zeta * omega_n * t)
        osc = env * sin(omega_d * t) / omega_d
        # Analytical derivative d/dt [exp(-a t) sin(w t) / w]
        a = zeta * omega_n
        d_osc = env * ((-a * sin(omega_d * t) / omega_d) + (1.0 - 0.0) * (1.0 if omega_d * t == 0 else __import__("math").cos(omega_d * t)))
        disp = (round(ix * osc, 6), round(iy * osc, 6), round(iz * osc, 6))
        vel_mag = sqrt((ix * d_osc) ** 2 + (iy * d_osc) ** 2 + (iz * d_osc) ** 2)
        results.append({
            "frame": int(f),
            "displacement": disp,
            "envelope": round(env, 6),
            "speed": round(vel_mag, 6),
        })
    return results


def compute_smear_stretch_factor(
    velocity_vec: tuple[float, float, float],
    *,
    max_stretch: float = 2.2,
    threshold_speed: float = 4.0,
) -> dict:
    """Compute bounded sakuga smear-frame elongation along the motion vector."""
    vx, vy, vz = [float(v) for v in velocity_vec]
    speed = sqrt(vx * vx + vy * vy + vz * vz)
    if speed <= threshold_speed or speed < 1e-8:
        return {
            "active": False,
            "speed": round(speed, 4),
            "stretch": 1.0,
            "axis": (0.0, 0.0, 0.0),
        }
    excess = (speed - threshold_speed) / max(1.0, threshold_speed)
    stretch = min(float(max_stretch), 1.0 + 0.35 * excess)
    axis = (round(vx / speed, 6), round(vy / speed, 6), round(vz / speed, 6))
    return {
        "active": True,
        "speed": round(speed, 4),
        "stretch": round(stretch, 4),
        "axis": axis,
    }
