"""MultiLayer OpenEXR Precision Profiles & AI Sakuga Video Conditioning Scheduler.

Separates lossy half-float beauty passes (DWAB/16-bit) from lossless full-float
utility/data passes (ZIP/32-bit) to prevent Cryptomatte ID hash corruption,
depth banding, and motion-vector errors caused by packing all passes into DWAA.
"""
from math import isfinite

BEAUTY_PASSES = ("Combined", "Albedo", "Emit")
UTILITY_DATA_PASSES = ("Depth", "Mist", "Normal", "Vector", "CryptoMaterial00", "CryptoObject00")
LOSSY_EXR_CODECS = frozenset({"DWAA", "DWAB", "B44", "B44A", "PXR24"})


def audit_exr_profile(color_depth: str, codec: str, passes: list[str] | tuple[str, ...]) -> dict:
    """Flag precision/compression mismatches when utility data passes share a lossy/16-bit EXR."""
    issues = []
    codec_u = str(codec).upper()
    depth_s = str(color_depth)
    data_present = [p for p in passes if p in UTILITY_DATA_PASSES]
    if data_present and codec_u in LOSSY_EXR_CODECS:
        issues.append(
            f"Lossy codec '{codec_u}' corrupts utility data passes: {', '.join(data_present)}"
        )
    if data_present and depth_s != "32":
        issues.append(
            f"Bit depth '{depth_s}' risks precision loss/banding on utility passes: {', '.join(data_present)}"
        )
    return {
        "passed": len(issues) == 0,
        "color_depth": depth_s,
        "codec": codec_u,
        "data_passes": data_present,
        "issues": issues,
    }


def plan_exr_output_profiles(
    base_dir: str,
    *,
    aces_metadata: bool = True,
    beauty_codec: str = "DWAB",
    data_codec: str = "ZIP",
) -> dict:
    """Return a split OpenEXR MultiLayer output plan preserving beauty size and data fidelity."""
    bc = str(beauty_codec).upper()
    dc = str(data_codec).upper()
    if dc in LOSSY_EXR_CODECS:
        raise ValueError(f"Utility data EXR codec must be lossless (got '{dc}')")
    return {
        "beauty": {
            "base_path": f"{base_dir}/beauty",
            "file_format": "OPEN_EXR_MULTILAYER",
            "color_depth": "16",
            "exr_codec": bc,
            "lossy": bc in LOSSY_EXR_CODECS,
            "passes": list(BEAUTY_PASSES),
            "aces_metadata": bool(aces_metadata),
        },
        "data": {
            "base_path": f"{base_dir}/data",
            "file_format": "OPEN_EXR_MULTILAYER",
            "color_depth": "32",
            "exr_codec": dc,
            "lossy": False,
            "passes": list(UTILITY_DATA_PASSES),
            "aces_metadata": bool(aces_metadata),
        },
    }


def schedule_ai_conditioning_weights(
    total_frames: int,
    impact_frames: set[int] | list[int] = (),
    *,
    base_depth: float = 0.70,
    base_normal: float = 0.55,
    base_pose: float = 0.90,
    base_canny: float = 0.50,
    base_flow: float = 0.65,
) -> list[dict]:
    """Generate per-frame ControlNet / AI video conditioning weights with impact-frame relief.

    On stark binary impact frames, depth/normal/optical-flow weights relax so the
    model preserves dramatic white flash & linework instead of smearing frozen shading.
    """
    impacts = set(int(f) for f in impact_frames)
    schedule = []
    for f in range(1, int(total_frames) + 1):
        is_impact = f in impacts
        is_neighbor = (not is_impact) and ((f - 1) in impacts or (f + 1) in impacts)
        if is_impact:
            w = {
                "depth": round(base_depth * 0.25, 3),
                "normal": round(base_normal * 0.15, 3),
                "pose": round(base_pose, 3),
                "canny": round(min(1.0, base_canny * 1.35), 3),
                "optical_flow": round(base_flow * 0.10, 3),
            }
        elif is_neighbor:
            w = {
                "depth": round(base_depth * 0.75, 3),
                "normal": round(base_normal * 0.70, 3),
                "pose": round(base_pose, 3),
                "canny": round(min(1.0, base_canny * 1.15), 3),
                "optical_flow": round(base_flow * 0.55, 3),
            }
        else:
            w = {
                "depth": round(base_depth, 3),
                "normal": round(base_normal, 3),
                "pose": round(base_pose, 3),
                "canny": round(base_canny, 3),
                "optical_flow": round(base_flow, 3),
            }
        schedule.append({
            "frame": f,
            "is_impact_frame": is_impact,
            "is_impact_transition": is_neighbor,
            "weights": w,
        })
    return schedule


def evaluate_temporal_flicker(
    mean_luminance_series: list[float],
    *,
    impact_frames: set[int] | list[int] = (),
    max_delta: float = 0.14,
) -> dict:
    """Detect unmotivated frame-to-frame luminance flicker outside declared impact frames."""
    impacts = set(int(f) for f in impact_frames)
    spikes = []
    deltas = []
    for i in range(1, len(mean_luminance_series)):
        prev_v = float(mean_luminance_series[i - 1])
        cur_v = float(mean_luminance_series[i])
        if not (isfinite(prev_v) and isfinite(cur_v)):
            raise ValueError(f"Non-finite luminance at frame {i + 1}")
        delta = abs(cur_v - prev_v)
        deltas.append(delta)
        frame_no = i + 1
        prev_no = i
        if delta > max_delta and frame_no not in impacts and prev_no not in impacts:
            spikes.append({
                "frame": frame_no,
                "delta": round(delta, 4),
                "prev": round(prev_v, 4),
                "curr": round(cur_v, 4),
            })
    mean_d = round(sum(deltas) / len(deltas), 5) if deltas else 0.0
    max_d = round(max(deltas), 5) if deltas else 0.0
    return {
        "passed": len(spikes) == 0,
        "mean_abs_delta": mean_d,
        "max_abs_delta": max_d,
        "unmotivated_spikes": spikes,
    }
