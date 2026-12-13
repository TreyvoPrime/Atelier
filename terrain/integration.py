"""Terrain Forge integration with Architecture Forge, Character Grounding, Settlements, and Lighting."""
import numpy as np

from forge.engine import ArchitectureForge
from forge.footprints import generate_footprint


class TerrainFieldSource:
    """Adapter exposing a live Terrain Forge heightfield to Architecture Forge's TerrainContract."""

    def __init__(self, terrain_id, heightfield, coords):
        self.terrain_id = terrain_id
        self.heightfield = heightfield
        self.coords = coords

    def sample(self, x, y):
        h, _ = self.coords.sample_height_and_normal(self.heightfield, x, y)
        return h

    def normal(self, x, y):
        _, n = self.coords.sample_height_and_normal(self.heightfield, x, y)
        return n


def grade_building_pads(heightfield, placements, coords):
    """Apply reversible terrain leveling pads under placed building footprints and return exclusion zones."""
    out = heightfield.copy()
    res_y, res_x = out.shape
    xs = np.linspace(-coords.width * 0.5, coords.width * 0.5, res_x)
    ys = np.linspace(-coords.length * 0.5, coords.length * 0.5, res_y)
    gx, gy = np.meshgrid(xs, ys)

    exclusion_zones = []
    pad_reports = []
    for item in placements or ():
        ox, oy = item.get("origin", (0.0, 0.0))
        bw = float(item.get("width", 8.0))
        bl = float(item.get("length", 6.0))
        pad_margin = float(item.get("margin", 2.2))
        target_z = item.get("pad_elevation")
        if target_z is None:
            target_z, _ = coords.sample_height_and_normal(out, ox, oy)

        dx = np.maximum(0.0, np.abs(gx - ox) - bw * 0.5)
        dy = np.maximum(0.0, np.abs(gy - oy) - bl * 0.5)
        dist = np.sqrt(dx * dx + dy * dy)
        if item.get("level_pad", True):
            t = np.clip(1.0 - dist / pad_margin, 0.0, 1.0)
            t = t * t * (3.0 - 2.0 * t)
            out = out * (1.0 - t) + float(target_z) * t

        rad = 0.5 * (bw * bw + bl * bl) ** 0.5 + float(item.get("veg_clearance", 2.2))
        exclusion_zones.append({"center_x": ox, "center_y": oy, "radius": rad})
        pad_reports.append({"building_id": item.get("id", "building"), "origin": [ox, oy], "pad_z": round(float(target_z), 3)})

    return {"heightfield": out, "exclusion_zones": exclusion_zones, "pads": pad_reports}


def place_architecture_on_terrain(scene, building_spec, origin_xy, terrain_field, quality="production", level_pad=False):
    """Build an Architecture Forge structure adapted directly onto a Terrain Forge heightfield."""
    forge = ArchitectureForge(scene)
    gen = forge.generate(building_spec, terrain=terrain_field, origin=origin_xy, quality=quality)
    return {
        "forge": forge,
        "result": gen,
        "terrain_contract": gen["terrain_contract"],
        "settlement_contract": gen["settlement_contract"],
    }


def propagate_terrain_update(prev_heightfield, next_heightfield, coords, placed_buildings):
    """Detect affected building footprints when terrain changes without destructively mutating buildings."""
    conflicts = []
    for b in placed_buildings or ():
        ox, oy = b.get("origin", (0.0, 0.0))
        bw = float(b.get("width", 8.0)) * 0.5
        bl = float(b.get("length", 6.0)) * 0.5
        sample_pts = [(ox, oy), (ox - bw, oy - bl), (ox + bw, oy - bl), (ox + bw, oy + bl), (ox - bw, oy + bl)]
        max_delta = 0.0
        for px, py in sample_pts:
            h0, _ = coords.sample_height_and_normal(prev_heightfield, px, py)
            h1, _ = coords.sample_height_and_normal(next_heightfield, px, py)
            max_delta = max(max_delta, abs(h1 - h0))
        if max_delta > 0.12:
            conflicts.append({
                "building_id": b.get("id", "unknown"),
                "origin": [ox, oy],
                "max_elevation_delta_m": round(max_delta, 3),
                "recommended_action": "Regenerate building foundation or re-apply terrain pad after approval.",
            })
    return {"has_conflicts": len(conflicts) > 0, "conflicts": conflicts}


def query_ground(heightfield, water_mask, slope_deg, coords, x, y):
    """Query surface height, ground normal, walkability, and water presence for character animation."""
    h, normal = coords.sample_height_and_normal(heightfield, x, y)
    u, v = coords.local_to_grid(x, y)
    iu, iv = int(round(u)), int(round(v))
    slp = float(slope_deg[iv, iu])
    water = float(water_mask[iv, iu])
    walkable = slp <= 32.0 and water < 0.25
    return {
        "position": [round(x, 3), round(y, 3), round(h, 3)],
        "normal": [round(c, 4) for c in normal],
        "slope_deg": round(slp, 2),
        "walkable": walkable,
        "in_water": water >= 0.25,
    }


def export_settlement_suitability(heightfield, slope_deg, water_mask, road_mask, coords):
    """Export suitability masks and buildable zones for future Settlement Generators."""
    suitable = (slope_deg <= 16.0) & (water_mask < 0.05) & (road_mask < 0.05)
    buildable_ratio = float(np.mean(suitable))
    return {
        "width": coords.width,
        "length": coords.length,
        "resolution": list(heightfield.shape),
        "buildable_area_fraction": round(buildable_ratio, 4),
        "max_recommended_slope_deg": 16.0,
    }


def export_lighting_metadata(heightfield, hydro_res, veg_stats, spec):
    """Expose terrain bounds, elevation range, water bodies, and vegetation summary for LightingDirector."""
    return {
        "terrain_id": spec.data["identity"]["id"],
        "bounds": [spec.data["geometry"]["width"], spec.data["geometry"]["length"]],
        "elevation_min": round(float(heightfield.min()), 3),
        "elevation_max": round(float(heightfield.max()), 3),
        "water_bodies": len(hydro_res.get("rivers", [])) + len(hydro_res.get("lakes", [])),
        "vegetation_count": veg_stats.get("placed", 0),
    }
