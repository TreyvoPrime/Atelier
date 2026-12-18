"""Pure-Python MultiLayer OpenEXR split-codec planner and AI temporal flicker scorer.

Enforces industry OpenEXR precision rules:
- Color / beauty / emission passes may use 16-bit HALF float with DWAA/DWAB.
- Utility / data passes (Depth, Z, Normal, Vector, Position, Cryptomatte) must use
  32-bit FLOAT with lossless compression (ZIP, ZIPS, PIZ, RLE, NONE) so ID hashes
  and depth values are never corrupted by lossy DCT quantization.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence


_LOSSY_CODECS = frozenset({"DWAA", "DWAB", "B44", "B44A", "PXR24", "LJ2K"})
_LOSSLESS_CODECS = frozenset({"ZIP", "ZIPS", "PIZ", "RLE", "NONE", "ZSTD", "HTJ2K32", "HTJ2K256"})

_DATA_PASS_TOKENS = (
    "depth",
    "z",
    "normal",
    "vector",
    "position",
    "crypto",
    "cryptomaterial",
    "cryptoobject",
    "cryptoasset",
    "object_id",
    "material_id",
)


def is_utility_data_pass(pass_name: str) -> bool:
    """Return True when a render pass requires lossless 32-bit FLOAT storage."""
    lower = pass_name.strip().lower()
    if lower == "z":
        return True
    return any(token in lower for token in _DATA_PASS_TOKENS if token != "z")


@dataclass(frozen=True)
class ExrOutputGroup:
    group_name: str
    bit_depth: int  # 16 or 32
    pixel_type: str  # "HALF" or "FLOAT"
    codec: str
    passes: tuple[str, ...]
    lossless: bool


def plan_exr_output_groups(
    pass_names: Sequence[str],
    *,
    color_codec: str = "DWAA",
    data_codec: str = "ZIP",
) -> dict[str, ExrOutputGroup]:
    """Split render passes into safe color (16-bit HALF) and utility-data (32-bit FLOAT) EXR groups."""
    if not pass_names:
        raise ValueError("pass_names must not be empty")
    data_codec_norm = data_codec.strip().upper()
    color_codec_norm = color_codec.strip().upper()
    if data_codec_norm not in _LOSSLESS_CODECS:
        raise ValueError(f"data_codec '{data_codec}' must be lossless ({sorted(_LOSSLESS_CODECS)})")

    color_passes: list[str] = []
    data_passes: list[str] = []
    for name in pass_names:
        cleaned = name.strip()
        if not cleaned:
            continue
        if is_utility_data_pass(cleaned):
            data_passes.append(cleaned)
        else:
            color_passes.append(cleaned)

    groups: dict[str, ExrOutputGroup] = {}
    if color_passes:
        groups["color"] = ExrOutputGroup(
            group_name="color",
            bit_depth=16,
            pixel_type="HALF",
            codec=color_codec_norm,
            passes=tuple(color_passes),
            lossless=color_codec_norm in _LOSSLESS_CODECS,
        )
    if data_passes:
        groups["data"] = ExrOutputGroup(
            group_name="data",
            bit_depth=32,
            pixel_type="FLOAT",
            codec=data_codec_norm,
            passes=tuple(data_passes),
            lossless=True,
        )
    return groups


def validate_exr_pass_safety(
    pass_names: Sequence[str],
    *,
    bit_depth: int,
    codec: str,
) -> dict[str, object]:
    """Audit a single-file EXR configuration for Cryptomatte/Depth/Vector precision hazards."""
    codec_norm = codec.strip().upper()
    data_passes = [p for p in pass_names if is_utility_data_pass(p)]
    hazards: list[str] = []

    if data_passes and bit_depth < 32:
        hazards.append(
            f"Utility/data passes {data_passes} stored at {bit_depth}-bit; requires 32-bit FLOAT."
        )
    if data_passes and codec_norm in _LOSSY_CODECS:
        hazards.append(
            f"Utility/data passes {data_passes} use lossy codec '{codec_norm}'; requires lossless ZIP/PIZ."
        )

    return {
        "safe": len(hazards) == 0,
        "codec": codec_norm,
        "bit_depth": bit_depth,
        "data_passes": tuple(data_passes),
        "hazards": tuple(hazards),
    }


def score_temporal_flicker(
    frame_luminances: Sequence[float],
    *,
    max_step_delta: float = 0.08,
    max_flicker_ratio: float = 0.15,
) -> dict[str, object]:
    """Score frame-to-frame luminance stability for AI-conditioned video output."""
    if len(frame_luminances) < 2:
        raise ValueError("Need at least 2 frames to measure temporal flicker")
    if max_step_delta <= 0.0:
        raise ValueError("max_step_delta must be positive")

    deltas = [
        abs(float(curr) - float(prev))
        for prev, curr in zip(frame_luminances, frame_luminances[1:])
    ]
    spikes = [i + 1 for i, d in enumerate(deltas) if d > max_step_delta]
    flicker_ratio = len(spikes) / len(deltas)
    mean_delta = sum(deltas) / len(deltas)
    max_delta = max(deltas)

    return {
        "passed": flicker_ratio <= max_flicker_ratio,
        "mean_abs_delta": round(mean_delta, 5),
        "max_abs_delta": round(max_delta, 5),
        "flicker_frame_indices": tuple(spikes),
        "flicker_ratio": round(flicker_ratio, 4),
    }
