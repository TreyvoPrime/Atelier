"""Multi-method landform generator, heightmap IO, region blending, and landscape reference intake."""
from math import cos, pi, sin, radians
from pathlib import Path

import bpy
from mathutils import Vector, noise
import numpy as np
from PIL import Image


LANDFORM_TYPES = (
    "rolling_hills",
    "mountain_range",
    "sharp_peaks",
    "plateau",
    "valley",
    "basin",
    "canyon",
    "cliff",
    "ravine",
    "dunes",
    "coastal_plain",
    "beach",
    "island",
    "river_valley",
    "terraces",
    "crater",
    "depression",
    "sloped_street",
    "raised_sidewalk",
    "terraced_landscape",
    "riverbank",
    "agricultural_land",
    "coastal_settlement",
    "custom",
)


def _make_grid_coords(width, length, res, origin_global=(0.0, 0.0)):
    xs = np.linspace(-width * 0.5, width * 0.5, res, dtype=np.float64) + origin_global[0]
    ys = np.linspace(-length * 0.5, length * 0.5, res, dtype=np.float64) + origin_global[1]
    return np.meshgrid(xs, ys)


def _sample_noise_field(gx, gy, freq, kind="fractal", octaves=4, warp=0.0, seed=404, ridge_angle_deg=0.0):
    """Evaluate Blender mathutils.noise over a 2D grid with optional domain warping & directional anisotropy."""
    noise.seed_set(int(seed))
    res_y, res_x = gx.shape
    out = np.zeros((res_y, res_x), dtype=np.float64)
    ca, sa = cos(radians(ridge_angle_deg)), sin(radians(ridge_angle_deg))

    for iy in range(res_y):
        for ix in range(res_x):
            x = gx[iy, ix] * freq
            y = gy[iy, ix] * freq
            if ridge_angle_deg:
                rx = x * ca - y * sa
                ry = (x * sa + y * ca) * 0.45
                x, y = rx, ry
            pt = Vector((x, y, 0.37))
            if warp > 0.0:
                nv = noise.noise_vector(pt * 0.6)
                pt = pt + nv * warp

            if kind == "ridged":
                val = noise.ridged_multi_fractal(pt, 1.0, 2.0, octaves, 1.0, 2.0) * 0.45
            elif kind == "hybrid":
                val = noise.hybrid_multi_fractal(pt, 0.9, 2.0, octaves, 0.25, 1.0) * 0.5
            elif kind == "multi":
                val = noise.multi_fractal(pt, 0.95, 2.0, octaves) * 0.55
            elif kind == "voronoi":
                dists, _ = noise.voronoi(pt, distance_metric="DISTANCE")
                val = 1.0 - min(1.0, dists[0])
            else:
                val = noise.fractal(pt, 0.85, 2.0, octaves) * 0.5 + 0.5
            out[iy, ix] = val
    return out


def compute_region_mask(gx, gy, width, length, mask_cfg):
    """Build a smooth [0..1] spatial blend mask for region-composed landforms."""
    if not mask_cfg or mask_cfg.get("type", "full") == "full":
        return np.ones_like(gx, dtype=np.float64)

    cx = float(mask_cfg.get("center_x", 0.0))
    cy = float(mask_cfg.get("center_y", 0.0))
    mtype = mask_cfg.get("type", "radial")
    radius = max(1.0, float(mask_cfg.get("radius", min(width, length) * 0.4)))
    falloff = max(0.5, float(mask_cfg.get("falloff", radius * 0.35)))

    if mtype == "radial":
        dist = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
        t = np.clip((dist - (radius - falloff)) / falloff, 0.0, 1.0)
        return 1.0 - (t * t * (3.0 - 2.0 * t))
    if mtype == "directional":
        ang = radians(float(mask_cfg.get("angle_deg", 0.0)))
        proj = (gx - cx) * cos(ang) + (gy - cy) * sin(ang)
        start = float(mask_cfg.get("start", -radius * 0.5))
        end = float(mask_cfg.get("end", radius * 0.5))
        t = np.clip((proj - start) / max(1e-4, end - start), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    if mtype == "band":
        ang = radians(float(mask_cfg.get("angle_deg", 0.0)))
        dist = np.abs(-(gx - cx) * sin(ang) + (gy - cy) * cos(ang))
        t = np.clip((dist - radius * 0.4) / falloff, 0.0, 1.0)
        return 1.0 - (t * t * (3.0 - 2.0 * t))
    return np.ones_like(gx, dtype=np.float64)


def generate_landform_field(cfg, gx, gy, width, length, seed=404):
    """Evaluate a single landform component from LANDFORM_TYPES onto (gx, gy)."""
    kind = cfg.get("type", "rolling_hills")
    amp = float(cfg.get("amplitude", 8.0))
    freq = float(cfg.get("frequency", 0.025))
    octaves = int(cfg.get("octaves", 4))
    cx = float(cfg.get("center_x", 0.0))
    cy = float(cfg.get("center_y", 0.0))
    rx, ry = gx - cx, gy - cy
    span = max(width, length)

    if kind == "rolling_hills":
        h = _sample_noise_field(gx, gy, freq, "fractal", octaves, warp=0.35, seed=seed) * amp
    elif kind == "mountain_range":
        angle = float(cfg.get("ridge_angle_deg", 25.0))
        ridge = _sample_noise_field(gx, gy, freq * 0.9, "ridged", octaves, warp=0.55, seed=seed, ridge_angle_deg=angle)
        detail = _sample_noise_field(gx, gy, freq * 2.2, "hybrid", max(2, octaves - 1), seed=seed + 7)
        h = (ridge * 0.78 + detail * 0.22) * amp
    elif kind == "sharp_peaks":
        ridge = _sample_noise_field(gx, gy, freq, "ridged", octaves, warp=0.45, seed=seed)
        vor = _sample_noise_field(gx, gy, freq * 1.4, "voronoi", 2, seed=seed + 13)
        h = (np.power(np.clip(ridge, 0.0, 2.0), 1.45) * 0.7 + vor * 0.3) * amp
    elif kind == "plateau":
        base = _sample_noise_field(gx, gy, freq, "fractal", octaves, warp=0.25, seed=seed)
        h = np.tanh((base - 0.42) * 5.0) * 0.5 + 0.5
        h = h * amp
    elif kind in ("valley", "river_valley"):
        angle = radians(float(cfg.get("angle_deg", 0.0)))
        perp = np.abs(-rx * sin(angle) + ry * cos(angle))
        valley_w = max(4.0, float(cfg.get("valley_width", span * 0.22)))
        profile = 1.0 - np.exp(-((perp / valley_w) ** 2))
        noise_mod = _sample_noise_field(gx, gy, freq * 1.6, "fractal", 3, seed=seed) * 0.18
        h = (profile - 1.0 + noise_mod) * amp
    elif kind in ("basin", "crater"):
        rad = max(4.0, float(cfg.get("radius", span * 0.28)))
        dist = np.sqrt(rx * rx + ry * ry) / rad
        if kind == "crater":
            rim = np.exp(-((dist - 0.85) ** 2) / 0.06) * 0.45
            bowl = -np.exp(-(dist ** 2) / 0.32)
            h = (bowl + rim) * amp
        else:
            h = (np.clip(dist, 0.0, 1.3) ** 2 - 1.0) * amp * 0.7
    elif kind in ("canyon", "ravine"):
        angle = radians(float(cfg.get("angle_deg", 12.0)))
        meander = np.sin((rx * cos(angle) + ry * sin(angle)) * freq * 1.8) * (span * 0.08)
        perp = np.abs(-rx * sin(angle) + ry * cos(angle) + meander)
        cw = max(2.5, float(cfg.get("canyon_width", 7.0)))
        step = np.clip((perp - cw) / (cw * 0.55), 0.0, 1.0)
        h = (step * step * (3.0 - 2.0 * step) - 1.0) * amp
    elif kind == "cliff":
        angle = radians(float(cfg.get("angle_deg", 0.0)))
        proj = rx * cos(angle) + ry * sin(angle)
        rough = (_sample_noise_field(gx, gy, freq * 2.5, "ridged", 3, seed=seed) - 0.5) * 4.0
        h = np.clip((proj + rough) / 4.5, -0.5, 0.5) * amp + amp * 0.5
    elif kind == "dunes":
        angle = radians(float(cfg.get("wind_angle_deg", 30.0)))
        u = (rx * cos(angle) + ry * sin(angle)) * freq * 3.5
        warp = _sample_noise_field(gx, gy, freq, "fractal", 3, seed=seed) * 2.2
        h = (1.0 - np.abs(np.sin(u + warp))) * amp * 0.65
    elif kind in ("coastal_plain", "beach"):
        slope = np.clip((gx + width * 0.4) / width, 0.0, 1.0)
        ripples = _sample_noise_field(gx, gy, freq * 1.4, "fractal", 3, seed=seed) * 0.15
        h = (slope * slope + ripples - 0.25) * amp
    elif kind == "island":
        rad = max(6.0, float(cfg.get("radius", min(width, length) * 0.42)))
        dist = np.sqrt(rx * rx + ry * ry) / rad
        falloff = np.clip(1.0 - dist * dist, -0.45, 1.0)
        detail = _sample_noise_field(gx, gy, freq, "hybrid", octaves, warp=0.35, seed=seed)
        h = (falloff * (0.45 + 0.55 * detail)) * amp
    elif kind in ("terraces", "terraced_landscape"):
        levels = max(3, int(cfg.get("levels", 6)))
        base = _sample_noise_field(gx, gy, freq, "fractal", octaves, seed=seed)
        h = (np.floor(base * levels) / levels + (base * levels % 1.0) ** 3 / levels) * amp
    elif kind == "depression":
        rad = max(3.0, float(cfg.get("radius", span * 0.25)))
        dist = np.sqrt(rx * rx + ry * ry) / rad
        bowl = -np.exp(-(dist ** 2) * 1.4)
        rim = np.exp(-((dist - 1.15) ** 2) / 0.14) * 0.12
        h = (bowl + rim) * amp
    elif kind == "sloped_street":
        angle = radians(float(cfg.get("angle_deg", 0.0)))
        proj = (rx * cos(angle) + ry * sin(angle)) / max(4.0, span * 0.5)
        perp = np.abs(-rx * sin(angle) + ry * cos(angle))
        street_w = max(2.0, float(cfg.get("street_width", 8.0)) * 0.5)
        crown = (1.0 - np.clip(perp / street_w, 0.0, 1.0) ** 2) * 0.05
        h = np.clip(proj, -1.0, 1.0) * amp + crown
    elif kind == "raised_sidewalk":
        curb = float(cfg.get("curb_height", max(0.14, abs(amp))))
        micro = (_sample_noise_field(gx, gy, freq * 2.0, "fractal", 2, seed=seed) - 0.5) * 0.03
        h = np.full_like(gx, curb) + micro
    elif kind == "riverbank":
        angle = radians(float(cfg.get("angle_deg", 0.0)))
        perp = np.abs(-rx * sin(angle) + ry * cos(angle))
        bank_w = max(3.0, float(cfg.get("bank_width", span * 0.16)))
        terrace = np.tanh((perp - bank_w * 0.6) / max(1.5, bank_w * 0.22)) * 0.5 + 0.5
        ripple = _sample_noise_field(gx, gy, freq * 2.2, "fractal", 3, seed=seed) * 0.12
        h = (terrace - 0.35 + ripple) * amp
    elif kind == "agricultural_land":
        angle = radians(float(cfg.get("angle_deg", 12.0)))
        across = -rx * sin(angle) + ry * cos(angle)
        furrow_f = float(cfg.get("furrow_freq", 1.8))
        furrows = (np.sin(across * furrow_f) * 0.5 + 0.5) * 0.08
        swell = _sample_noise_field(gx, gy, freq * 0.85, "fractal", 3, seed=seed) * amp
        h = swell + furrows
    elif kind == "coastal_settlement":
        shore = np.clip((gx + width * 0.15) / (width * 0.45), -1.0, 1.0)
        shelf = np.tanh(shore * 2.6) * 0.5 + 0.35
        micro = _sample_noise_field(gx, gy, freq * 1.4, "fractal", 3, seed=seed) * 0.14
        h = (shelf + micro) * amp
    else:
        # Custom mathematical heightmap or fractal
        h = _sample_noise_field(gx, gy, freq, "fractal", octaves, seed=seed) * amp

    mask = compute_region_mask(gx, gy, width, length, cfg.get("mask"))
    return h * mask


def compose_landforms(spec):
    """Build the base heightfield by combining all enabled landform layers in TerrainSpec."""
    geo = spec.data["geometry"]
    width, length, res = float(geo["width"]), float(geo["length"]), int(geo["resolution"])
    origin = tuple(geo.get("origin_global", (0.0, 0.0)))
    seed = int(spec.data["identity"]["seed"])
    gx, gy = _make_grid_coords(width, length, res, origin_global=origin)
    heightfield = np.zeros((res, res), dtype=np.float64)

    for idx, lf in enumerate(spec.data["landforms"]):
        if not lf.get("enabled", True):
            continue
        field = generate_landform_field(lf, gx, gy, width, length, seed=seed + idx * 31)
        blend = lf.get("blend_mode", "add")
        if blend == "max":
            heightfield = np.maximum(heightfield, field)
        elif blend == "min":
            heightfield = np.minimum(heightfield, field)
        elif blend == "replace":
            mask = compute_region_mask(gx, gy, width, length, lf.get("mask"))
            heightfield = heightfield * (1.0 - mask) + field
        else:
            heightfield = heightfield + field

    emin, emax = float(geo.get("elevation_min", -50.0)), float(geo.get("elevation_max", 250.0))
    return np.clip(heightfield, emin, emax)


def compute_terrain_derivatives(heightfield, width, length):
    """Compute vectorized slope (degrees), surface normals, and profile curvature."""
    res_y, res_x = heightfield.shape
    dx = width / max(1, res_x - 1)
    dy = length / max(1, res_y - 1)
    dzdy, dzdx = np.gradient(heightfield, dy, dx)
    slope_rad = np.arctan(np.sqrt(dzdx * dzdx + dzdy * dzdy))
    slope_deg = np.degrees(slope_rad)

    nx, ny, nz = -dzdx, -dzdy, np.ones_like(dzdx)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz)
    normals = np.stack([nx / mag, ny / mag, nz / mag], axis=-1)

    d2x = np.gradient(dzdx, dx, axis=1)
    d2y = np.gradient(dzdy, dy, axis=0)
    curvature = d2x + d2y
    return {"slope_deg": slope_deg, "normals": normals, "curvature": curvature}


def smooth_heightfield(heightfield, iterations=1):
    h = heightfield.copy()
    for _ in range(max(1, int(iterations))):
        padded = np.pad(h, 1, mode="edge")
        h = (
            padded[1:-1, 1:-1] * 4.0
            + padded[:-2, 1:-1]
            + padded[2:, 1:-1]
            + padded[1:-1, :-2]
            + padded[1:-1, 2:]
        ) / 8.0
    return h


def resample_heightfield(heightfield, new_res):
    res_y, res_x = heightfield.shape
    if res_x == new_res and res_y == new_res:
        return heightfield.copy()
    img = Image.fromarray(heightfield.astype(np.float32), mode="F")
    resized = img.resize((new_res, new_res), Image.Resampling.BILINEAR)
    return np.array(resized, dtype=np.float64)


def load_heightmap(image_path, min_elev=0.0, max_elev=30.0, target_res=None):
    """Load an 8-bit or 16-bit grayscale heightmap PNG into a float64 elevation field."""
    path = Path(image_path).resolve()
    if not path.is_file():
        raise ValueError(f"Heightmap file not found: {image_path}")
    with Image.open(path) as im:
        arr = np.array(im)
    if arr.ndim == 3:
        arr = arr[..., :3].mean(axis=2)
    arr = arr.astype(np.float64)
    lo, hi = float(arr.min()), float(arr.max())
    norm = (arr - lo) / max(1e-6, hi - lo)
    field = min_elev + norm * (max_elev - min_elev)
    if target_res:
        field = resample_heightfield(field, int(target_res))
    return field


def save_heightmap(heightfield, image_path):
    """Export heightfield as a lossless 16-bit grayscale PNG plus JSON elevation bounds."""
    path = Path(image_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    lo, hi = float(heightfield.min()), float(heightfield.max())
    norm = np.clip((heightfield - lo) / max(1e-6, hi - lo), 0.0, 1.0)
    u16 = (norm * 65535.0).round().astype(np.uint16)
    Image.fromarray(u16, mode="I;16").save(path)
    return {"path": str(path), "min_elev": round(lo, 4), "max_elev": round(hi, 4), "shape": list(heightfield.shape)}


def analyze_landscape_reference(image_path):
    """Extract observable silhouette/horizon bands & dominant surface palette from a landscape image."""
    path = Path(image_path).resolve()
    if not path.is_file():
        raise ValueError(f"Landscape reference not found: {image_path}")
    with Image.open(path) as im:
        rgb = im.convert("RGB").resize((160, 100))
    arr = np.array(rgb, dtype=np.float64) / 255.0
    # Estimate sky vs terrain boundary using brightness & blue-channel gradient per column
    luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    horizon_rows = []
    for col in range(arr.shape[1]):
        grad = np.abs(np.diff(luma[:, col]))
        horizon_rows.append(int(np.argmax(grad)))
    horizon_profile = [round(1.0 - r / arr.shape[0], 3) for r in horizon_rows[::8]]
    relief_span = max(horizon_profile) - min(horizon_profile)

    lower = (arr[55:, :, :] * 255).astype(np.uint8)
    quant = Image.fromarray(lower).quantize(4).convert("RGB")
    palette = ["#%02x%02x%02x" % c for _, c in sorted(quant.getcolors(), reverse=True)]

    inferred_type = "mountain_range" if relief_span > 0.22 else ("rolling_hills" if relief_span > 0.08 else "coastal_plain")
    return {
        "source_image": str(path),
        "observed": {
            "horizon_profile": horizon_profile,
            "relief_variation": round(relief_span, 3),
            "lower_ground_palette": palette,
        },
        "inferred": {
            "primary_landform": inferred_type,
            "amplitude": round(max(4.0, relief_span * 48.0), 1),
        },
        "limitations": [
            "Single-angle landscape image cannot measure true 3D depth, hidden valleys, or occluded rear terrain.",
            "Suggested amplitude and landform type are artistic starting parameters requiring manual confirmation.",
        ],
    }
