"""Pure-Python 24fps sakuga combat hit-stop, smear-frame (obake), and cadence timing tools.

Designed without bpy imports so CI and pytest can verify combat pacing math
independently of native Blender 4.5+ renders.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class HitStopSpec:
    impact_frame: int
    hold_frames: int
    impact_tier: str  # "light" | "heavy" | "climax"
    cadence_before: int = 2  # 1s, 2s, or 3s
    cadence_after: int = 1


_HITSTOP_BOUNDS: dict[str, tuple[int, int]] = {
    "light": (1, 2),
    "heavy": (2, 5),
    "climax": (4, 8),
}


def build_hitstop_schedule(
    spec: HitStopSpec,
    *,
    fps: int = 24,
) -> dict[str, object]:
    """Generate a frame-accurate hit-stop freeze schedule with koma-ochi cadence checks."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if spec.impact_frame < 0:
        raise ValueError("impact_frame must be non-negative")
    if spec.hold_frames < 0:
        raise ValueError("hold_frames must be non-negative")
    if spec.impact_tier not in _HITSTOP_BOUNDS:
        raise ValueError(f"Unsupported impact_tier: {spec.impact_tier}")
    if spec.cadence_before not in (1, 2, 3) or spec.cadence_after not in (1, 2, 3):
        raise ValueError("cadence_before and cadence_after must be 1, 2, or 3")

    low, high = _HITSTOP_BOUNDS[spec.impact_tier]
    in_recommended_range = low <= spec.hold_frames <= high
    held_frames = tuple(
        spec.impact_frame + offset for offset in range(spec.hold_frames)
    )
    resume_frame = spec.impact_frame + spec.hold_frames
    hold_duration_ms = round((spec.hold_frames / fps) * 1000.0, 2)

    return {
        "impact_frame": spec.impact_frame,
        "hold_frames": spec.hold_frames,
        "held_frame_indices": held_frames,
        "resume_frame": resume_frame,
        "hold_duration_ms": hold_duration_ms,
        "impact_tier": spec.impact_tier,
        "recommended_range": (low, high),
        "in_recommended_range": in_recommended_range,
        "cadence_shift": (spec.cadence_before, spec.cadence_after),
    }


def estimate_smear_window(
    angular_velocity_deg_per_sec: float,
    *,
    fps: int = 24,
    smear_threshold_deg_per_frame: float = 28.0,
    max_stretch_factor: float = 2.6,
) -> dict[str, object]:
    """Compute whether an attack arc warrants a 1-to-2 frame sakuga smear (obake)."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if angular_velocity_deg_per_sec < 0.0:
        raise ValueError("angular_velocity_deg_per_sec must be non-negative")
    if smear_threshold_deg_per_frame <= 0.0:
        raise ValueError("smear_threshold_deg_per_frame must be positive")

    deg_per_frame = angular_velocity_deg_per_sec / fps
    needs_smear = deg_per_frame >= smear_threshold_deg_per_frame
    if not needs_smear:
        return {
            "needs_smear": False,
            "deg_per_frame": round(deg_per_frame, 3),
            "recommended_smear_frames": 0,
            "stretch_factor": 1.0,
        }

    ratio = deg_per_frame / smear_threshold_deg_per_frame
    stretch = min(max_stretch_factor, 1.0 + 0.55 * math.log1p(ratio))
    smear_frames = 2 if ratio >= 2.2 else 1
    return {
        "needs_smear": True,
        "deg_per_frame": round(deg_per_frame, 3),
        "recommended_smear_frames": smear_frames,
        "stretch_factor": round(stretch, 3),
    }


def validate_combat_action_windows(
    *,
    anticipation_frames: int,
    active_frames: int,
    recovery_frames: int,
    cancel_window_start: int | None = None,
) -> dict[str, object]:
    """Validate anticipation -> active -> recovery rhythm and optional cancel window."""
    if min(anticipation_frames, active_frames, recovery_frames) < 0:
        raise ValueError("Frame counts must be non-negative")
    total = anticipation_frames + active_frames + recovery_frames
    if total == 0:
        raise ValueError("Action must contain at least one frame")

    warnings: list[str] = []
    if anticipation_frames == 0:
        warnings.append("Zero anticipation frames weakens silhouette readability.")
    if active_frames == 0:
        warnings.append("Zero active frames means no contact window.")
    cancel_valid = True
    if cancel_window_start is not None:
        active_end = anticipation_frames + active_frames
        if not (active_end <= cancel_window_start <= total):
            cancel_valid = False
            warnings.append(
                f"cancel_window_start ({cancel_window_start}) must lie within recovery [{active_end}, {total}]."
            )

    return {
        "valid": (active_frames > 0 and cancel_valid),
        "total_frames": total,
        "anticipation_ratio": round(anticipation_frames / total, 4),
        "active_ratio": round(active_frames / total, 4),
        "recovery_ratio": round(recovery_frames / total, 4),
        "cancel_valid": cancel_valid,
        "warnings": tuple(warnings),
    }


def compute_effective_drawings_per_sec(cadences: Sequence[int], fps: int = 24) -> float:
    """Compute average unique drawings/sec across a sequence of 1s/2s/3s hold cadences."""
    if not cadences:
        raise ValueError("cadences must not be empty")
    if any(c not in (1, 2, 3) for c in cadences):
        raise ValueError("All cadences must be 1, 2, or 3")
    if fps <= 0:
        raise ValueError("fps must be positive")
    avg_hold = sum(cadences) / len(cadences)
    return round(fps / avg_hold, 3)
