"""Production-defined Biome Engine, distribution rules, smooth transitions, and biome painting."""
from copy import deepcopy
import numpy as np


BUILTIN_BIOMES = {
    "temperate_forest": {
        "id": "temperate_forest",
        "elev_range": (-2.0, 22.0),
        "max_slope": 30.0,
        "moisture_range": (0.42, 0.90),
        "temp_range": (0.30, 0.78),
        "surface": "grass",
        "tree_density": 0.85,
        "shrub_density": 0.75,
        "grass_density": 0.90,
        "species_palette": ["deciduous", "conifer", "bush", "grass", "flower"],
    },
    "tropical_forest": {
        "id": "tropical_forest",
        "elev_range": (-2.0, 18.0),
        "max_slope": 32.0,
        "moisture_range": (0.65, 1.0),
        "temp_range": (0.65, 1.0),
        "surface": "moss",
        "tree_density": 1.0,
        "shrub_density": 0.95,
        "grass_density": 0.85,
        "species_palette": ["deciduous", "bush", "fern", "flower"],
    },
    "grassland": {
        "id": "grassland",
        "elev_range": (-2.0, 16.0),
        "max_slope": 25.0,
        "moisture_range": (0.28, 0.65),
        "temp_range": (0.35, 0.75),
        "surface": "grass",
        "tree_density": 0.22,
        "shrub_density": 0.45,
        "grass_density": 1.0,
        "species_palette": ["deciduous", "grass", "flower", "bush"],
    },
    "savanna": {
        "id": "savanna",
        "elev_range": (-1.0, 15.0),
        "max_slope": 24.0,
        "moisture_range": (0.18, 0.42),
        "temp_range": (0.62, 0.95),
        "surface": "dirt",
        "tree_density": 0.16,
        "shrub_density": 0.35,
        "grass_density": 0.65,
        "species_palette": ["twisted", "grass", "bush"],
    },
    "desert": {
        "id": "desert",
        "elev_range": (-5.0, 28.0),
        "max_slope": 42.0,
        "moisture_range": (0.0, 0.22),
        "temp_range": (0.60, 1.0),
        "surface": "sand",
        "tree_density": 0.02,
        "shrub_density": 0.08,
        "grass_density": 0.05,
        "species_palette": ["dead_tree"],
    },
    "tundra": {
        "id": "tundra",
        "elev_range": (6.0, 35.0),
        "max_slope": 32.0,
        "moisture_range": (0.20, 0.70),
        "temp_range": (0.0, 0.28),
        "surface": "snow",
        "tree_density": 0.15,
        "shrub_density": 0.20,
        "grass_density": 0.25,
        "species_palette": ["conifer"],
    },
    "alpine": {
        "id": "alpine",
        "elev_range": (14.0, 200.0),
        "max_slope": 55.0,
        "moisture_range": (0.15, 0.85),
        "temp_range": (0.0, 0.40),
        "surface": "rock",
        "tree_density": 0.25,
        "shrub_density": 0.15,
        "grass_density": 0.20,
        "species_palette": ["conifer"],
    },
    "wetland": {
        "id": "wetland",
        "elev_range": (-5.0, 6.0),
        "max_slope": 12.0,
        "moisture_range": (0.72, 1.0),
        "temp_range": (0.28, 0.85),
        "surface": "mud",
        "tree_density": 0.45,
        "shrub_density": 0.80,
        "grass_density": 0.95,
        "species_palette": ["twisted", "bush", "grass", "mushroom"],
    },
    "coastal": {
        "id": "coastal",
        "elev_range": (-3.0, 5.0),
        "max_slope": 22.0,
        "moisture_range": (0.50, 1.0),
        "temp_range": (0.25, 0.90),
        "surface": "sand",
        "tree_density": 0.18,
        "shrub_density": 0.30,
        "grass_density": 0.40,
        "species_palette": ["twisted", "grass"],
    },
    "volcanic": {
        "id": "volcanic",
        "elev_range": (0.0, 200.0),
        "max_slope": 65.0,
        "moisture_range": (0.0, 0.40),
        "temp_range": (0.50, 1.0),
        "surface": "rock",
        "tree_density": 0.0,
        "shrub_density": 0.04,
        "grass_density": 0.02,
        "species_palette": ["dead_tree"],
    },
}


def _range_fit(value, low, high, softness=0.15):
    span = max(1e-4, high - low)
    pad = span * softness
    in_low = np.clip((value - (low - pad)) / max(1e-4, 2 * pad), 0.0, 1.0)
    in_high = np.clip(((high + pad) - value) / max(1e-4, 2 * pad), 0.0, 1.0)
    return in_low * in_high


def evaluate_biomes(heightfield, slope_deg, water_mask, shore_mask, spec, custom_biomes=None, painted_masks=None):
    """Compute smooth ecotone biome weights from authored environmental rules (not verified climate physics)."""
    b_cfg = spec.data.get("biomes", {})
    active_ids = b_cfg.get("presets", ["grassland", "temperate_forest", "alpine"])
    registry = {**BUILTIN_BIOMES, **(custom_biomes or {})}

    # Authored synthetic moisture & temperature fields
    m_bias = float(b_cfg.get("moisture_bias", 0.55))
    t_bias = float(b_cfg.get("temperature_bias", 0.50))
    h_min = float(heightfield.min())
    h_span = max(1.0, float(heightfield.max() - h_min))
    norm_h = (heightfield - h_min) / h_span

    moisture = np.clip(m_bias + shore_mask * 0.35 + water_mask * 0.45 - norm_h * 0.22, 0.0, 1.0)
    temperature = np.clip(t_bias - norm_h * 0.48, 0.0, 1.0)

    weights = {}
    for bid in active_ids:
        if bid not in registry:
            raise ValueError(f"Unknown biome profile: {bid}")
        rule = registry[bid]
        e_lo, e_hi = rule["elev_range"]
        m_lo, m_hi = rule["moisture_range"]
        t_lo, t_hi = rule["temp_range"]
        w_e = _range_fit(heightfield, e_lo, e_hi, softness=0.25)
        w_s = np.clip(1.0 - np.maximum(0.0, slope_deg - rule["max_slope"]) / 15.0, 0.0, 1.0)
        w_m = _range_fit(moisture, m_lo, m_hi, softness=0.25)
        w_t = _range_fit(temperature, t_lo, t_hi, softness=0.25)
        weights[bid] = np.maximum(0.01, w_e * w_s * w_m * w_t)

    # Apply painted biome overrides while respecting locked regions
    if painted_masks:
        for bid, p_mask in painted_masks.items():
            if bid in weights:
                p_arr = np.clip(np.asarray(p_mask, dtype=np.float64), 0.0, 1.0)
                weights[bid] = weights[bid] * (1.0 - p_arr) + p_arr * 2.5

    # Normalize weights cleanly
    total = np.zeros_like(heightfield, dtype=np.float64)
    for w in weights.values():
        total += w
    total = np.maximum(1e-6, total)
    for bid in weights:
        weights[bid] = weights[bid] / total

    # Compute combined vegetation density maps
    tree_dens = np.zeros_like(heightfield, dtype=np.float64)
    shrub_dens = np.zeros_like(heightfield, dtype=np.float64)
    grass_dens = np.zeros_like(heightfield, dtype=np.float64)
    for bid, w in weights.items():
        rule = registry[bid]
        tree_dens += w * rule["tree_density"]
        shrub_dens += w * rule["shrub_density"]
        grass_dens += w * rule["grass_density"]

    # Steep cliffs exclude heavy tree growth naturally
    slope_mask = np.clip(1.0 - np.maximum(0.0, slope_deg - 24.0) / 14.0, 0.0, 1.0)
    dry_land = np.clip(1.0 - water_mask * 1.5, 0.0, 1.0)
    return {
        "model_classification": "authored_environmental_distribution_masks",
        "biome_ids": list(weights.keys()),
        "weights": weights,
        "moisture": moisture,
        "temperature": temperature,
        "tree_density_map": tree_dens * slope_mask * dry_land,
        "shrub_density_map": shrub_dens * slope_mask * dry_land,
        "grass_density_map": grass_dens * slope_mask * dry_land,
    }


def paint_biome_brush(painted_mask, width, length, center=(0.0, 0.0), radius=10.0, strength=1.0, locked_regions=()):
    """Paint an interactive biome mask without overwriting locked regions."""
    res_y, res_x = painted_mask.shape
    xs = np.linspace(-width * 0.5, width * 0.5, res_x)
    ys = np.linspace(-length * 0.5, length * 0.5, res_y)
    gx, gy = np.meshgrid(xs, ys)
    dist = np.sqrt((gx - center[0]) ** 2 + (gy - center[1]) ** 2)
    t = np.clip(1.0 - dist / max(0.5, float(radius)), 0.0, 1.0)
    brush = t * t * (3.0 - 2.0 * t) * strength

    for reg in locked_regions or ():
        r_dist = np.sqrt((gx - reg.get("center_x", 0.0)) ** 2 + (gy - reg.get("center_y", 0.0)) ** 2)
        brush[r_dist <= reg.get("radius", 5.0)] = 0.0
    return np.clip(painted_mask + brush, 0.0, 1.0)
