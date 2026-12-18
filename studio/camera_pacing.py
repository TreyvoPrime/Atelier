"""Pure-Python dynamic cinema, impact camera shake, ASL pacing, and 180-degree rule validator."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class ShotSpec:
    shot_id: str
    duration_sec: float
    intensity: str  # "quiet" | "drama" | "action" | "climax"
    camera_azimuth_deg: float  # yaw angle relative to subject axis (0..360 or -180..180)
    subject_side: str  # "left" | "right" | "neutral"
    is_intentional_flip: bool = False


def compute_damped_shake_amplitude(
    t_sec: float,
    *,
    peak_amplitude: float,
    decay_rate: float = 10.0,
    frequency_hz: float = 18.0,
    restraint_cap: float = 0.35,
    is_quiet_scene: bool = False,
) -> float:
    """Compute exponentially damped impact camera shake envelope.

    Quiet scenes are strictly locked to 0.0 to preserve cinematic restraint.
    """
    if is_quiet_scene or t_sec < 0.0:
        return 0.0
    if peak_amplitude < 0.0 or restraint_cap < 0.0:
        raise ValueError("peak_amplitude and restraint_cap must be non-negative")
    if decay_rate < 0.0:
        raise ValueError("decay_rate must be non-negative")

    capped_peak = min(peak_amplitude, restraint_cap)
    envelope = capped_peak * math.exp(-decay_rate * t_sec)
    oscillation = math.cos(2.0 * math.pi * frequency_hz * t_sec)
    return round(envelope * oscillation, 6)


def generate_shake_curve(
    duration_sec: float,
    fps: int = 24,
    *,
    peak_amplitude: float = 0.25,
    decay_rate: float = 10.0,
    frequency_hz: float = 18.0,
    restraint_cap: float = 0.35,
    is_quiet_scene: bool = False,
) -> list[float]:
    """Sample a frame-accurate damped camera shake curve."""
    if duration_sec < 0.0:
        raise ValueError("duration_sec must be non-negative")
    if fps <= 0:
        raise ValueError("fps must be positive")
    frame_count = max(1, int(round(duration_sec * fps)))
    return [
        compute_damped_shake_amplitude(
            i / fps,
            peak_amplitude=peak_amplitude,
            decay_rate=decay_rate,
            frequency_hz=frequency_hz,
            restraint_cap=restraint_cap,
            is_quiet_scene=is_quiet_scene,
        )
        for i in range(frame_count)
    ]


_ASL_BANDS: dict[str, tuple[float, float]] = {
    "action": (0.45, 1.80),
    "climax": (0.35, 1.40),
    "drama": (1.80, 5.50),
    "quiet": (2.50, 7.50),
}


def analyze_shot_pacing(shots: Sequence[ShotSpec], *, mode: str = "action") -> dict[str, object]:
    """Analyze Average Shot Length (ASL) and pacing variance against target Reels bands."""
    if not shots:
        raise ValueError("shots must not be empty")
    if mode not in _ASL_BANDS:
        raise ValueError(f"Unsupported mode: {mode}")

    durations = [float(s.duration_sec) for s in shots]
    if any(d <= 0.0 for d in durations):
        raise ValueError("All shot durations must be positive")

    asl = sum(durations) / len(durations)
    variance = sum((d - asl) ** 2 for d in durations) / len(durations)
    std_dev = math.sqrt(variance)
    low, high = _ASL_BANDS[mode]
    in_band = low <= asl <= high

    return {
        "mode": mode,
        "shot_count": len(shots),
        "total_duration_sec": round(sum(durations), 4),
        "asl_sec": round(asl, 4),
        "std_dev_sec": round(std_dev, 4),
        "target_band_sec": (low, high),
        "in_band": in_band,
        "min_shot_sec": round(min(durations), 4),
        "max_shot_sec": round(max(durations), 4),
    }


def _normalize_signed_angle(angle_deg: float) -> float:
    return ((angle_deg + 180.0) % 360.0) - 180.0


def detect_180_degree_flips(shots: Sequence[ShotSpec]) -> list[dict[str, object]]:
    """Detect unintentional crossings of the 180-degree line of action across consecutive shots."""
    violations: list[dict[str, object]] = []
    for prev, curr in zip(shots, shots[1:]):
        if curr.is_intentional_flip:
            continue
        prev_side = prev.subject_side.lower()
        curr_side = curr.subject_side.lower()
        side_flipped = (
            prev_side in {"left", "right"}
            and curr_side in {"left", "right"}
            and prev_side != curr_side
        )
        delta_az = abs(_normalize_signed_angle(curr.camera_azimuth_deg - prev.camera_azimuth_deg))
        if side_flipped and delta_az > 120.0:
            violations.append(
                {
                    "from_shot": prev.shot_id,
                    "to_shot": curr.shot_id,
                    "prev_side": prev_side,
                    "curr_side": curr_side,
                    "azimuth_delta_deg": round(delta_az, 2),
                }
            )
    return violations
