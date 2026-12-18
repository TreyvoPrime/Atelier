"""Pure-Python Render Bridge data-only manifest serializer and Atelier subsystem registry.

Provides AI workflows with a single, non-overlapping discovery map across all 5 core
pillars and USC/USS/Genesis/Virtosi subsystems, plus deterministic shot-packet checksums.
"""

from __future__ import annotations

import hashlib
import json
from typing import Mapping


ATELIER_SUBSYSTEM_REGISTRY: dict[str, dict[str, object]] = {
    "sakuga_vfx_budget": {
        "pillar": "sakuga_vfx",
        "module": "studio.sakuga_vfx_budget",
        "headless_ready": True,
        "capabilities": ("triangle_budget", "overdraw_check", "emission_soft_knee", "impact_contrast"),
    },
    "combat_timing": {
        "pillar": "combat_animation",
        "module": "studio.combat_timing",
        "headless_ready": True,
        "capabilities": ("hitstop_schedule", "smear_window", "koma_ochi_cadence", "cancel_window"),
    },
    "world_chunk_budget": {
        "pillar": "procedural_terrain",
        "module": "studio.world_chunk_budget",
        "headless_ready": True,
        "capabilities": ("lod_assignment", "instancing_budget", "seam_alignment"),
    },
    "camera_pacing": {
        "pillar": "dynamic_cinema",
        "module": "studio.camera_pacing",
        "headless_ready": True,
        "capabilities": ("damped_shake", "asl_pacing", "flip_180_detector"),
    },
    "camera_framing": {
        "pillar": "dynamic_cinema",
        "module": "studio.camera_framing",
        "headless_ready": True,
        "capabilities": ("vertical_safe_zone", "focal_length_guide", "eyeline_headroom", "crop_16x9_to_9x16"),
    },
    "exr_render_plan": {
        "pillar": "exr_ai_video",
        "module": "studio.exr_render_plan",
        "headless_ready": True,
        "capabilities": ("split_exr_codec", "cryptomatte_32f_guard", "temporal_flicker_score"),
    },
    "uss_virtosi_bridge": {
        "pillar": "core_subsystems",
        "module": "studio.uss_virtosi_bridge",
        "headless_ready": True,
        "capabilities": ("genesis_fingerprint", "uss_contract_check", "virtosi_bundle_gate", "overlap_detector"),
    },
    "usc_scheduler": {
        "pillar": "core_subsystems",
        "module": "studio.usc_scheduler",
        "headless_ready": True,
        "capabilities": ("dag_wave_sort", "cycle_detection", "cache_key_invalidation"),
    },
}


def discover_subsystems(*, pillar: str | None = None, headless_only: bool = False) -> dict[str, dict[str, object]]:
    """Query registered Atelier modules without duplicating subsystem logic."""
    result: dict[str, dict[str, object]] = {}
    for key, info in ATELIER_SUBSYSTEM_REGISTRY.items():
        if pillar is not None and info["pillar"] != pillar:
            continue
        if headless_only and not info["headless_ready"]:
            continue
        result[key] = dict(info)
    return result


def build_render_bridge_packet(
    shot_id: str,
    *,
    fps: int = 24,
    resolution: tuple[int, int] = (1080, 1920),
    color_codec: str = "DWAA",
    data_codec: str = "ZIP",
    subsystems_used: tuple[str, ...] = ("sakuga_vfx_budget", "combat_timing", "camera_framing", "exr_render_plan"),
    metadata: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Build a deterministic data-only Render Bridge manifest packet with SHA-256 checksum."""
    unknown = [s for s in subsystems_used if s not in ATELIER_SUBSYSTEM_REGISTRY]
    if unknown:
        raise ValueError(f"Unknown Atelier subsystems referenced: {unknown}")
    if fps <= 0:
        raise ValueError("fps must be positive")
    if resolution[0] <= 0 or resolution[1] <= 0:
        raise ValueError("resolution dimensions must be positive")

    payload: dict[str, object] = {
        "schema": "atelier-render-bridge-v1",
        "shot_id": shot_id,
        "fps": fps,
        "resolution": list(resolution),
        "color_exr_codec": color_codec.upper(),
        "data_exr_codec": data_codec.upper(),
        "subsystems_used": sorted(subsystems_used),
        "metadata": dict(metadata or {}),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    checksum = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    payload["checksum_sha256"] = checksum
    return payload


def verify_render_bridge_packet(packet: Mapping[str, object]) -> bool:
    """Verify integrity checksum on a serialized Render Bridge manifest packet."""
    expected = str(packet.get("checksum_sha256", ""))
    if not expected:
        return False
    body = {k: v for k, v in packet.items() if k != "checksum_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    actual = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return actual == expected
