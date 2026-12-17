"""Procedural Terrain & World Generation LOD, Frustum Culling & Budget Allocator.

Pure-Python, zero-bpy module for evaluating camera frustum visibility, assigning
distance-band LOD tiers, and enforcing triangle/vertex budgets for EEVEE Next.
"""
from dataclasses import dataclass
from math import cos, radians, sqrt


@dataclass(frozen=True)
class TerrainChunk:
    chunk_id: str
    center: tuple[float, float, float]
    radius_m: float
    base_triangles: int


def _normalize(v: tuple[float, float, float]) -> tuple[float, float, float]:
    mag = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if mag < 1e-9:
        return (0.0, 1.0, 0.0)
    return (v[0] / mag, v[1] / mag, v[2] / mag)


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def is_sphere_in_camera_cone(
    camera_pos: tuple[float, float, float],
    camera_forward: tuple[float, float, float],
    center: tuple[float, float, float],
    radius_m: float,
    *,
    fov_deg: float = 55.0,
    aspect: float = 9.0 / 16.0,
    near_m: float = 0.1,
    far_m: float = 250.0,
) -> tuple[bool, float]:
    """Conservative bounding-sphere vs camera-cone visibility check.

    Returns (visible, distance_m). Uses the diagonal half-angle derived from
    horizontal/vertical FOV and aspect ratio so edge chunks are never popped early.
    """
    fwd = _normalize(camera_forward)
    dx = float(center[0]) - float(camera_pos[0])
    dy = float(center[1]) - float(camera_pos[1])
    dz = float(center[2]) - float(camera_pos[2])
    dist = sqrt(dx * dx + dy * dy + dz * dz)

    if dist + radius_m < near_m or dist - radius_m > far_m:
        return False, round(dist, 4)

    # Inside the camera's immediate neighborhood sphere
    if dist <= radius_m:
        return True, round(dist, 4)

    to_chunk = (dx / dist, dy / dist, dz / dist)
    # Conservative diagonal half-FOV covering both axes
    half_v = radians(max(10.0, min(150.0, fov_deg)) * 0.5)
    half_h = half_v * max(1.0, aspect)
    half_diag = min(radians(85.0), sqrt(half_h * half_h + half_v * half_v))
    # Angular slack for bounding sphere radius
    cos_threshold = cos(half_diag)
    sin_slack = min(1.0, radius_m / dist)
    proj = _dot(fwd, to_chunk)
    visible = proj >= (cos_threshold - sin_slack)
    return visible, round(dist, 4)


def assign_terrain_lod_tiers(
    chunks: list[TerrainChunk],
    camera_pos: tuple[float, float, float],
    camera_forward: tuple[float, float, float],
    *,
    hero_dist_m: float = 24.0,
    mid_dist_m: float = 72.0,
    far_dist_m: float = 200.0,
    fov_deg: float = 55.0,
    aspect: float = 9.0 / 16.0,
    triangle_budget: int = 250_000,
) -> dict:
    """Cull off-screen terrain chunks, assign LOD tiers, and enforce triangle budget."""
    tier_scales = {"hero": 1.0, "mid": 0.45, "far": 0.16, "culled": 0.0}
    entries = []
    visible_candidates = []

    for ch in chunks:
        vis, dist = is_sphere_in_camera_cone(
            camera_pos,
            camera_forward,
            ch.center,
            ch.radius_m,
            fov_deg=fov_deg,
            aspect=aspect,
            far_m=far_dist_m,
        )
        if not vis:
            tier = "culled"
        elif dist <= hero_dist_m:
            tier = "hero"
        elif dist <= mid_dist_m:
            tier = "mid"
        else:
            tier = "far"
        tris = int(round(ch.base_triangles * tier_scales[tier]))
        row = {
            "chunk_id": ch.chunk_id,
            "distance_m": dist,
            "visible": vis,
            "lod_tier": tier,
            "triangles": tris,
            "base_triangles": int(ch.base_triangles),
        }
        entries.append(row)
        if vis:
            visible_candidates.append(row)

    # Demote farthest visible chunks if total triangle count exceeds budget
    total_tris = sum(r["triangles"] for r in entries)
    demotions = 0
    if total_tris > triangle_budget:
        for row in sorted(visible_candidates, key=lambda r: r["distance_m"], reverse=True):
            if total_tris <= triangle_budget:
                break
            if row["lod_tier"] == "hero":
                new_tier = "mid"
            elif row["lod_tier"] == "mid":
                new_tier = "far"
            else:
                new_tier = "culled"
                row["visible"] = False
            new_tris = int(round(row["base_triangles"] * tier_scales[new_tier]))
            total_tris -= row["triangles"] - new_tris
            row["lod_tier"] = new_tier
            row["triangles"] = new_tris
            demotions += 1

    tier_counts = {"hero": 0, "mid": 0, "far": 0, "culled": 0}
    for row in entries:
        tier_counts[row["lod_tier"]] += 1

    raw_tris = sum(int(ch.base_triangles) for ch in chunks)
    savings = round(1.0 - (total_tris / max(1, raw_tris)), 4)
    return {
        "chunks": entries,
        "tier_counts": tier_counts,
        "raw_triangles": raw_tris,
        "final_triangles": total_tris,
        "budget": int(triangle_budget),
        "within_budget": total_tris <= triangle_budget,
        "budget_demotions": demotions,
        "triangle_savings_ratio": savings,
    }
