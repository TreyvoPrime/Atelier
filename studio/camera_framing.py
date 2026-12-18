"""Pure-Python 9:16 vertical Reels safe-zone, focal-length, and anime framing validator."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NormalizedBox:
    """Normalized screen-space bounding box (0..1 from top-left origin)."""
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def center_x(self) -> float:
        return (self.x_min + self.x_max) * 0.5

    @property
    def height(self) -> float:
        return self.y_max - self.y_min


_REELS_SAFE_ZONE = (0.05, 0.10, 0.85, 0.70)  # x_min, y_min, x_max, y_max

_SHOT_LENS_MM: dict[str, tuple[int, int]] = {
    "establishing": (24, 35),
    "medium_single": (35, 50),
    "dialogue_single": (45, 65),
    "close_up": (50, 85),
    "impact_hero": (24, 40),
}


def recommend_focal_length_mm(shot_intent: str) -> tuple[int, int]:
    """Return recommended full-frame equivalent lens range (min, max mm) for vertical anime shots."""
    if shot_intent not in _SHOT_LENS_MM:
        raise ValueError(f"Unsupported shot_intent: {shot_intent}")
    return _SHOT_LENS_MM[shot_intent]


def validate_vertical_safe_zone(
    subject_box: NormalizedBox,
    *,
    safe_zone: tuple[float, float, float, float] = _REELS_SAFE_ZONE,
) -> dict[str, object]:
    """Verify key subject/face bounds avoid 9:16 platform UI overlays."""
    sx0, sy0, sx1, sy1 = safe_zone
    violations: list[str] = []
    if subject_box.x_min < sx0:
        violations.append("left_edge_clip")
    if subject_box.x_max > sx1:
        violations.append("right_ui_overlap")
    if subject_box.y_min < sy0:
        violations.append("top_header_overlap")
    if subject_box.y_max > sy1:
        violations.append("bottom_caption_ui_overlap")

    return {
        "passed": len(violations) == 0,
        "safe_zone": safe_zone,
        "violations": tuple(violations),
    }


def evaluate_headroom_and_eyeline(
    head_top_y: float,
    eye_line_y: float,
    *,
    ideal_headroom_range: tuple[float, float] = (0.10, 0.24),
    ideal_eyeline_range: tuple[float, float] = (0.28, 0.42),
) -> dict[str, object]:
    """Check upper-third eye placement and headroom in normalized 9:16 coordinates."""
    headroom_ok = ideal_headroom_range[0] <= head_top_y <= ideal_headroom_range[1]
    eyeline_ok = ideal_eyeline_range[0] <= eye_line_y <= ideal_eyeline_range[1]
    return {
        "passed": headroom_ok and eyeline_ok,
        "headroom_ok": headroom_ok,
        "eyeline_ok": eyeline_ok,
        "head_top_y": round(head_top_y, 4),
        "eye_line_y": round(eye_line_y, 4),
    }


def compute_16x9_to_9x16_center_crop(source_width: int, source_height: int) -> dict[str, object]:
    """Compute horizontal strip width retained when center-cropping a 16:9 frame to 9:16."""
    if source_width <= 0 or source_height <= 0:
        raise ValueError("Dimensions must be positive")
    crop_width = int(round(source_height * (9.0 / 16.0)))
    retained_fraction = crop_width / source_width
    return {
        "crop_width_px": crop_width,
        "crop_height_px": source_height,
        "retained_width_fraction": round(retained_fraction, 4),
        "meets_1080_vertical_native": crop_width >= 1080,
    }
