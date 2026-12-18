"""Pure-Python procedural terrain chunk streaming, instancing budget, and LOD seam validator."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class TerrainChunkSpec:
    chunk_id: str
    center_xy: tuple[float, float]
    base_triangles: int
    instance_count: int
    instance_triangles: int
    realized_instances: bool = False


def assign_chunk_lod(
    distance_m: float,
    *,
    lod0_max_m: float = 40.0,
    lod1_max_m: float = 120.0,
    lod2_max_m: float = 280.0,
) -> str:
    """Assign LOD band from camera distance in meters."""
    if distance_m < 0.0:
        raise ValueError("distance_m must be non-negative")
    if distance_m <= lod0_max_m:
        return "lod0"
    if distance_m <= lod1_max_m:
        return "lod1"
    if distance_m <= lod2_max_m:
        return "lod2"
    return "culled"


def evaluate_chunk_budget(
    chunk: TerrainChunkSpec,
    camera_xy: tuple[float, float],
    *,
    max_effective_triangles: int = 80_000,
    max_instances: int = 2_500,
) -> dict[str, object]:
    """Compute LOD band, effective triangle footprint, and instancing policy compliance."""
    if chunk.base_triangles < 0 or chunk.instance_count < 0 or chunk.instance_triangles < 0:
        raise ValueError("Triangle and instance counts must be non-negative")

    dx = chunk.center_xy[0] - camera_xy[0]
    dy = chunk.center_xy[1] - camera_xy[1]
    dist = math.hypot(dx, dy)
    lod = assign_chunk_lod(dist)

    lod_scale = {"lod0": 1.0, "lod1": 0.45, "lod2": 0.15, "culled": 0.0}[lod]
    visible_base = int(round(chunk.base_triangles * lod_scale))
    visible_instances = int(round(chunk.instance_count * lod_scale))

    if chunk.realized_instances:
        effective_tris = visible_base + visible_instances * chunk.instance_triangles
    else:
        # Instanced geometry pays base mesh + unique prototype cost once per chunk
        effective_tris = visible_base + (chunk.instance_triangles if visible_instances > 0 else 0)

    instancing_ok = (not chunk.realized_instances) or (visible_instances <= 100)
    tri_ok = effective_tris <= max_effective_triangles
    instance_ok = visible_instances <= max_instances

    return {
        "chunk_id": chunk.chunk_id,
        "distance_m": round(dist, 2),
        "lod": lod,
        "visible_instances": visible_instances,
        "effective_triangles": effective_tris,
        "instancing_ok": instancing_ok,
        "within_tri_budget": tri_ok,
        "within_instance_budget": instance_ok,
        "passed": instancing_ok and tri_ok and instance_ok,
    }


def check_lod_seam_alignment(
    border_a_heights: Sequence[float],
    border_b_heights: Sequence[float],
    *,
    max_height_delta_m: float = 0.05,
) -> dict[str, object]:
    """Detect vertical cracks along shared chunk borders before welding or raycast snapping."""
    if len(border_a_heights) != len(border_b_heights):
        raise ValueError("Border height arrays must have equal length")
    if not border_a_heights:
        raise ValueError("Border height arrays must not be empty")
    if max_height_delta_m < 0.0:
        raise ValueError("max_height_delta_m must be non-negative")

    deltas = [abs(float(a) - float(b)) for a, b in zip(border_a_heights, border_b_heights)]
    max_delta = max(deltas)
    crack_indices = tuple(i for i, d in enumerate(deltas) if d > max_height_delta_m)
    return {
        "sealed": len(crack_indices) == 0,
        "max_delta_m": round(max_delta, 5),
        "crack_count": len(crack_indices),
        "crack_indices": crack_indices,
    }
