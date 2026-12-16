"""Wave 2: Stylized Anime Battle Terrain, Impact Crater Decal Hooks & Depth-Fog Layering.

Pure Python/NumPy implementation (zero bpy dependency at import time) designed to
integrate with TerrainForge (terrain.engine), terrain.decals, and studio.atmosphere.
"""
from dataclasses import dataclass, field
import math
import numpy as np


@dataclass
class AnimeBattleTerrainSpec:
    """Configuration for stylized low-to-mid poly anime battle terrain."""

    width: float = 120.0
    length: float = 120.0
    grid_x: int = 48
    grid_y: int = 48
    arena_radius: float = 18.0
    arena_blend_width: float = 8.0
    cliff_height: float = 14.0
    terrace_levels: int = 5
    terrace_sharpness: float = 0.72
    ridge_frequency: float = 0.045
    seed: int = 42


@dataclass
class ImpactCraterResult:
    """Result of carving an impact crater and generating decal placement hooks."""

    heightfield: np.ndarray
    crater_mask: np.ndarray
    rim_mask: np.ndarray
    fracture_mask: np.ndarray
    decal_hooks: list = field(default_factory=list)
    center_xy: tuple = (0.0, 0.0)
    radius: float = 4.0
    depth: float = 1.2


@dataclass
class AnimeDepthFogProfile:
    """Multi-band stylized anime atmospheric depth-fog profile."""

    near_clear_m: float = 12.0
    mid_start_m: float = 18.0
    far_haze_m: float = 85.0
    ground_mist_height_m: float = 4.5
    ground_mist_density: float = 0.35
    mid_fog_rgb: tuple = (0.58, 0.68, 0.86)
    horizon_fog_rgb: tuple = (0.76, 0.80, 0.94)
    max_opacity: float = 0.88


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(1e-8, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _value_noise_2d(gx, gy, freq, seed):
    """Deterministic vectorized 2D value noise."""
    rng = np.random.default_rng(int(seed))
    px = gx * freq
    py = gy * freq
    ix = np.floor(px).astype(np.int64)
    iy = np.floor(py).astype(np.int64)
    fx = px - ix
    fy = py - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)

    # Hash grid corners deterministically
    def _hash(x_arr, y_arr):
        h = (x_arr * 374761393 + y_arr * 668265263 + int(seed) * 1442695041) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    v00 = _hash(ix, iy)
    v10 = _hash(ix + 1, iy)
    v01 = _hash(ix, iy + 1)
    v11 = _hash(ix + 1, iy + 1)
    nx0 = v00 * (1.0 - ux) + v10 * ux
    nx1 = v01 * (1.0 - ux) + v11 * ux
    _ = rng
    return nx0 * (1.0 - uy) + nx1 * uy


def _terrace_quantize(height, levels, sharpness):
    """Quantize continuous height into cel-friendly anime cliff terraces."""
    if levels <= 1:
        return height
    h_min = float(np.min(height))
    h_max = float(np.max(height))
    span = max(1e-6, h_max - h_min)
    norm = (height - h_min) / span
    scaled = norm * levels
    base = np.floor(scaled)
    frac = scaled - base
    # Sharp S-curve pushes slopes into crisp cliff risers and flat plateaus
    k = 1.0 + float(np.clip(sharpness, 0.0, 0.99)) * 9.0
    step_frac = 0.5 + 0.5 * np.tanh(k * (frac - 0.5)) / math.tanh(0.5 * k)
    terraced_norm = (base + step_frac) / levels
    return h_min + terraced_norm * span


def generate_battle_terrain(spec: AnimeBattleTerrainSpec | None = None):
    """Generate stylized low-to-mid poly anime battle terrain and procedural masks.

    Returns a dict with:
      - heightfield: (grid_y, grid_x) float64 array
      - xs, ys: 1D coordinate axes
      - masks: arena_mask, cliff_mask, erosion_wear_mask, scorch_eligibility_mask, slope_deg
    """
    spec = spec or AnimeBattleTerrainSpec()
    xs = np.linspace(-spec.width * 0.5, spec.width * 0.5, spec.grid_x, dtype=np.float64)
    ys = np.linspace(-spec.length * 0.5, spec.length * 0.5, spec.grid_y, dtype=np.float64)
    gx, gy = np.meshgrid(xs, ys)

    # Multi-octave ridged noise for dramatic anime cliff silhouettes
    n1 = 1.0 - np.abs(2.0 * _value_noise_2d(gx, gy, spec.ridge_frequency, spec.seed) - 1.0)
    n2 = 1.0 - np.abs(2.0 * _value_noise_2d(gx, gy, spec.ridge_frequency * 2.1, spec.seed + 17) - 1.0)
    n3 = _value_noise_2d(gx, gy, spec.ridge_frequency * 4.3, spec.seed + 53)
    raw_h = (0.62 * n1 + 0.28 * n2 + 0.10 * n3) * spec.cliff_height

    # Terraced cliff quantization
    terraced = _terrace_quantize(raw_h, spec.terrace_levels, spec.terrace_sharpness)

    # Radial combat arena flattening with smooth rim transition
    dist = np.hypot(gx, gy)
    arena_mask = 1.0 - _smoothstep(spec.arena_radius, spec.arena_radius + spec.arena_blend_width, dist)
    arena_floor = 0.15 * _value_noise_2d(gx, gy, 0.08, spec.seed + 99)
    heightfield = terraced * (1.0 - arena_mask) + arena_floor * arena_mask

    # Procedural derivatives & masks
    dx = spec.width / max(1, spec.grid_x - 1)
    dy = spec.length / max(1, spec.grid_y - 1)
    grad_y, grad_x = np.gradient(heightfield, dy, dx)
    slope_rad = np.arctan(np.hypot(grad_x, grad_y))
    slope_deg = np.degrees(slope_rad)

    cliff_mask = _smoothstep(22.0, 48.0, slope_deg)
    # Erosion wear peaks on mid-steepness transition slopes and ridge shoulders
    erosion_wear_mask = np.clip(np.sin(np.clip(slope_deg / 60.0, 0.0, 1.0) * math.pi), 0.0, 1.0)
    # Scorch/decal eligibility favors flatter playable ground & low-slope terraces
    scorch_eligibility_mask = (1.0 - _smoothstep(18.0, 35.0, slope_deg)) * np.clip(0.35 + 0.65 * arena_mask, 0.0, 1.0)

    return {
        "heightfield": heightfield,
        "xs": xs,
        "ys": ys,
        "width": spec.width,
        "length": spec.length,
        "masks": {
            "arena_mask": arena_mask,
            "cliff_mask": cliff_mask,
            "erosion_wear_mask": erosion_wear_mask,
            "scorch_eligibility_mask": scorch_eligibility_mask,
            "slope_deg": slope_deg,
        },
    }


def decimate_to_stylized_grid(heightfield, width, length, step=1):
    """Build low-to-mid poly triangle mesh data with flat per-face normals for cel shading."""
    step = max(1, int(step))
    sub = heightfield[::step, ::step]
    ny, nx = sub.shape
    xs = np.linspace(-width * 0.5, width * 0.5, nx, dtype=np.float64)
    ys = np.linspace(-length * 0.5, length * 0.5, ny, dtype=np.float64)
    gx, gy = np.meshgrid(xs, ys)
    vertices = np.stack([gx.ravel(), gy.ravel(), sub.ravel()], axis=-1)

    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            v00 = j * nx + i
            v10 = j * nx + (i + 1)
            v01 = (j + 1) * nx + i
            v11 = (j + 1) * nx + (i + 1)
            faces.append((v00, v10, v11))
            faces.append((v00, v11, v01))
    faces_arr = np.asarray(faces, dtype=np.int32)

    p0 = vertices[faces_arr[:, 0]]
    p1 = vertices[faces_arr[:, 1]]
    p2 = vertices[faces_arr[:, 2]]
    raw_n = np.cross(p1 - p0, p2 - p0)
    norms = np.linalg.norm(raw_n, axis=-1, keepdims=True)
    face_normals = raw_n / np.maximum(norms, 1e-8)

    return {
        "vertices": vertices,
        "faces": faces_arr,
        "face_normals": face_normals,
        "poly_count": int(len(faces_arr)),
    }


def apply_impact_crater(
    heightfield,
    width,
    length,
    center_xy,
    radius=4.0,
    depth=1.2,
    rim_height=0.45,
    fracture_rays=6,
    seed=7,
):
    """Carve a battle impact crater with ejecta rim and emit terrain.decals hooks."""
    ny, nx = heightfield.shape
    xs = np.linspace(-width * 0.5, width * 0.5, nx, dtype=np.float64)
    ys = np.linspace(-length * 0.5, length * 0.5, ny, dtype=np.float64)
    gx, gy = np.meshgrid(xs, ys)
    cx, cy = float(center_xy[0]), float(center_xy[1])
    radius = max(0.5, float(radius))

    dx = gx - cx
    dy = gy - cy
    r = np.hypot(dx, dy) / radius
    theta = np.arctan2(dy, dx)

    # Inner bowl depression (r <= 0.85) + uplifted ejecta rim (0.75 <= r <= 1.35)
    bowl = np.clip(1.0 - (r / 0.85) ** 2, 0.0, 1.0)
    bowl = bowl * bowl * float(depth)

    rim = np.exp(-((r - 1.0) / 0.22) ** 2) * float(rim_height)

    # Deterministic anisotropic fracture rays radiating from impact center
    rng = np.random.default_rng(int(seed))
    ray_angles = np.linspace(0.0, 2.0 * math.pi, max(1, int(fracture_rays)), endpoint=False)
    ray_angles += rng.uniform(-0.22, 0.22, size=len(ray_angles))
    fracture_mask = np.zeros_like(r)
    radial_env = np.exp(-((r - 0.9) / 0.55) ** 2) * _smoothstep(0.15, 0.45, r) * (1.0 - _smoothstep(1.3, 1.9, r))
    for ang in ray_angles:
        ang_diff = np.abs(np.arctan2(np.sin(theta - ang), np.cos(theta - ang)))
        fracture_mask = np.maximum(fracture_mask, np.exp(-(ang_diff / 0.10) ** 2) * radial_env)

    updated = heightfield - bowl + rim - 0.12 * float(depth) * fracture_mask
    crater_mask = np.clip(bowl / max(1e-6, float(depth)), 0.0, 1.0)
    rim_mask = np.clip(rim / max(1e-6, float(rim_height)), 0.0, 1.0)

    # Hooks formatted for terrain.decals.place_ground_decals
    decal_hooks = [
        {
            "type": "surface_discoloration",
            "x": cx,
            "y": cy,
            "radius": round(radius * 1.15, 3),
            "strength": 0.92,
            "rotation_deg": 0.0,
            "seed": int(seed),
            "metadata": {"role": "impact_scorch_core", "impact_depth": float(depth)},
        },
        {
            "type": "cracks",
            "x": cx,
            "y": cy,
            "radius": round(radius * 1.55, 3),
            "strength": 0.88,
            "rotation_deg": round(float(math.degrees(ray_angles[0])) % 360.0, 2),
            "seed": int(seed) + 1,
            "metadata": {"role": "impact_radial_fractures", "fracture_rays": int(fracture_rays)},
        },
        {
            "type": "dirt_stain",
            "x": cx,
            "y": cy,
            "radius": round(radius * 1.35, 3),
            "strength": 0.65,
            "rotation_deg": 18.0,
            "seed": int(seed) + 2,
            "metadata": {"role": "ejecta_scatter", "rim_height": float(rim_height)},
        },
    ]

    return ImpactCraterResult(
        heightfield=updated,
        crater_mask=crater_mask,
        rim_mask=rim_mask,
        fracture_mask=fracture_mask,
        decal_hooks=decal_hooks,
        center_xy=(cx, cy),
        radius=radius,
        depth=float(depth),
    )


def compute_depth_fog_layers(camera_eye, points_xyz, profile: AnimeDepthFogProfile | None = None):
    """Compute stylized multi-band anime depth-fog factors and RGB blends for 3D points."""
    profile = profile or AnimeDepthFogProfile()
    eye = np.asarray(camera_eye, dtype=np.float64).reshape(1, 3)
    pts = np.asarray(points_xyz, dtype=np.float64).reshape(-1, 3)
    dists = np.linalg.norm(pts - eye, axis=-1)

    mid_band = _smoothstep(profile.near_clear_m, profile.mid_start_m, dists) * (
        1.0 - _smoothstep(profile.mid_start_m, profile.far_haze_m, dists)
    )
    far_band = _smoothstep(profile.mid_start_m, profile.far_haze_m, dists)
    ground_mist = np.exp(-np.maximum(0.0, pts[:, 2]) / max(0.25, profile.ground_mist_height_m)) * profile.ground_mist_density
    # Keep immediate foreground clear even in ground mist
    ground_mist *= _smoothstep(profile.near_clear_m * 0.4, profile.near_clear_m, dists)

    fog_factor = np.clip(0.45 * mid_band + 0.85 * far_band + ground_mist * (1.0 - far_band), 0.0, profile.max_opacity)

    mid_rgb = np.asarray(profile.mid_fog_rgb, dtype=np.float64)
    far_rgb = np.asarray(profile.horizon_fog_rgb, dtype=np.float64)
    denom = np.maximum(mid_band + far_band, 1e-6)
    w_far = far_band / denom
    fog_rgb = (1.0 - w_far[:, None]) * mid_rgb + w_far[:, None] * far_rgb

    return {
        "distances_m": dists,
        "fog_factor": fog_factor,
        "fog_rgb": fog_rgb,
        "band_weights": {
            "foreground_clear": np.clip(1.0 - fog_factor, 0.0, 1.0),
            "mid_aerial": mid_band,
            "horizon_haze": far_band,
            "ground_mist": ground_mist,
        },
        "atmosphere_recipe": {
            "preset": "mist",
            "fog": round(float(min(0.15, 0.02 + 0.08 * profile.ground_mist_density)), 4),
            "layered_fog": True,
        },
    }
