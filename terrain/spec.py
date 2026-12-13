"""Terrain Core: versioned TerrainSpec, floating-origin coordinates, dependency graph, and history."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3

import numpy as np


HARDWARE_MODES = ("portable", "desktop", "cinematic", "auto")

DEFAULT_TERRAIN_SPEC = {
    "version": 1,
    "identity": {
        "id": "terrain-001",
        "name": "Unnamed Landscape",
        "production": "generic",
        "environment": "exterior",
        "seed": 404,
        "source_refs": [],
    },
    "geometry": {
        "width": 120.0,
        "length": 120.0,
        "resolution": 96,
        "tile_grid": [1, 1],
        "origin_global": [0.0, 0.0],
        "elevation_min": -5.0,
        "elevation_max": 35.0,
        "representation": "heightfield+3d_features",
    },
    "landforms": [
        {
            "id": "base_hills",
            "type": "rolling_hills",
            "enabled": True,
            "amplitude": 8.0,
            "frequency": 0.025,
            "octaves": 4,
            "blend_mode": "add",
            "mask": {"type": "full"},
        }
    ],
    "sculpt_layers": [
        {"id": "base_landform", "kind": "landform", "enabled": True, "strength": 1.0, "locked": False},
        {"id": "erosion", "kind": "erosion", "enabled": True, "strength": 1.0, "locked": False},
        {"id": "river_carving", "kind": "hydrology", "enabled": True, "strength": 1.0, "locked": False},
        {"id": "road_grading", "kind": "roads", "enabled": True, "strength": 1.0, "locked": False},
        {"id": "building_pads", "kind": "architecture", "enabled": True, "strength": 1.0, "locked": False},
        {"id": "manual_sculpt", "kind": "sculpt", "enabled": True, "strength": 1.0, "locked": False},
    ],
    "erosion": {
        "enabled": False,
        "hydraulic_iterations": 1200,
        "thermal_iterations": 12,
        "rainfall": 0.65,
        "sediment_capacity": 2.8,
        "erosion_rate": 0.3,
        "deposition_rate": 0.3,
        "talus_angle_deg": 38.0,
        "strength": 1.0,
    },
    "hydrology": {
        "rivers": [],
        "lakes": [],
        "waterfalls": [],
        "coastline": None,
        "physical_flow_check": True,
        "water_style": "stylized",
    },
    "biomes": {
        "presets": ["grassland", "temperate_forest", "alpine"],
        "moisture_bias": 0.55,
        "temperature_bias": 0.5,
        "locked_regions": [],
    },
    "vegetation": {
        "enabled": True,
        "density": 0.7,
        "clustering": 0.6,
        "wind_strength": 0.4,
        "road_clearance_m": 2.5,
        "building_clearance_m": 2.0,
        "exclusion_zones": [],
    },
    "geology": {
        "rocks_density": 0.35,
        "cliff_threshold_deg": 34.0,
        "caves": [],
        "overhangs": [],
    },
    "roads": [],
    "surfaces": {
        "primary_ground": None,
        "rock_surface": "rocky_terrain",
        "dirt_surface": "packed_dirt",
        "forest_floor_surface": "forest_floor",
        "moss_surface": "moss",
        "mud_surface": "mud",
        "moss_strength": 0.75,
        "height_blend_contrast": 0.42,
    },
    "surface_regions": [],
    "hero_zones": [],
    "decals": [],
    "scatter": {
        "enabled": True,
        "density": 1.0,
        "profiles": [],
    },
    "weather": {
        "preset": "clear",
        "wet": 0.0,
        "puddle": 0.0,
        "mud": 0.0,
        "snow": 0.0,
        "frost": 0.0,
        "dry_cracks": 0.0,
        "rain_ripples": 0.0,
        "wind_leaves": 0.0,
    },
    "production": {
        "art_direction": "stylized_fantasy",
        "hardware_mode": "auto",
        "terrain_quality": "production",
        "protected_regions": [],
        "manual_overrides": {},
        "lod_distance_m": 45.0,
    },
}


def deep_merge(base, overrides):
    merged = deepcopy(base)
    for k, v in (overrides or {}).items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = deepcopy(v)
    return merged


class TerrainCoordinates:
    """Coordinate conversion between global world space, floating-origin local Blender space, and grid cells."""

    def __init__(self, width, length, resolution, origin_global=(0.0, 0.0)):
        self.width = float(width)
        self.length = float(length)
        self.resolution = int(resolution)
        self.origin_global = (float(origin_global[0]), float(origin_global[1]))

    def local_to_global(self, lx, ly):
        return (lx + self.origin_global[0], ly + self.origin_global[1])

    def global_to_local(self, gx, gy):
        return (gx - self.origin_global[0], gy - self.origin_global[1])

    def local_to_grid(self, lx, ly):
        u = (lx / self.width + 0.5) * (self.resolution - 1)
        v = (ly / self.length + 0.5) * (self.resolution - 1)
        return float(np.clip(u, 0.0, self.resolution - 1)), float(np.clip(v, 0.0, self.resolution - 1))

    def grid_to_local(self, ix, iy):
        lx = (ix / max(1, self.resolution - 1) - 0.5) * self.width
        ly = (iy / max(1, self.resolution - 1) - 0.5) * self.length
        return (lx, ly)

    def tile_info(self, lx, ly, tile_grid=(1, 1)):
        tx_n, ty_n = max(1, int(tile_grid[0])), max(1, int(tile_grid[1]))
        fx = np.clip(lx / self.width + 0.5, 0.0, 0.999999)
        fy = np.clip(ly / self.length + 0.5, 0.0, 0.999999)
        tx = int(fx * tx_n)
        ty = int(fy * ty_n)
        return {"tile": (tx, ty), "u_local": float(fx * tx_n - tx), "v_local": float(fy * ty_n - ty)}

    def sample_height_and_normal(self, heightfield, lx, ly):
        """Bilinearly sample height and central-difference surface normal from a 2D heightfield array."""
        res_y, res_x = heightfield.shape
        u = np.clip((lx / self.width + 0.5) * (res_x - 1), 0.0, res_x - 1.0001)
        v = np.clip((ly / self.length + 0.5) * (res_y - 1), 0.0, res_y - 1.0001)
        x0, y0 = int(u), int(v)
        x1, y1 = min(res_x - 1, x0 + 1), min(res_y - 1, y0 + 1)
        fx, fy = u - x0, v - y0
        h = (
            heightfield[y0, x0] * (1 - fx) * (1 - fy)
            + heightfield[y0, x1] * fx * (1 - fy)
            + heightfield[y1, x0] * (1 - fx) * fy
            + heightfield[y1, x1] * fx * fy
        )
        dx = self.width / max(1, res_x - 1)
        dy = self.length / max(1, res_y - 1)
        xm, xp = max(0, x0 - 1), min(res_x - 1, x0 + 1)
        ym, yp = max(0, y0 - 1), min(res_y - 1, y0 + 1)
        dzdx = (heightfield[y0, xp] - heightfield[y0, xm]) / max(1e-5, (xp - xm) * dx)
        dzdy = (heightfield[yp, x0] - heightfield[ym, x0]) / max(1e-5, (yp - ym) * dy)
        nx, ny, nz = -dzdx, -dzdy, 1.0
        mag = (nx * nx + ny * ny + nz * nz) ** 0.5
        return float(h), (float(nx / mag), float(ny / mag), float(nz / mag))


class TerrainSpec:
    """Versioned, serializable, reproducible Terrain Specification."""

    def __init__(self, data=None):
        self.data = deep_merge(DEFAULT_TERRAIN_SPEC, data or {})
        self.validate()

    def validate(self):
        geo = self.data["geometry"]
        if geo["width"] <= 2.0 or geo["length"] <= 2.0:
            raise ValueError("Terrain width and length must exceed 2.0m")
        if geo["resolution"] < 8 or geo["resolution"] > 1025:
            raise ValueError("Terrain resolution must be between 8 and 1025")
        if self.data["production"]["hardware_mode"] not in HARDWARE_MODES:
            raise ValueError(f"Invalid hardware_mode: {self.data['production']['hardware_mode']}")
        return self

    def coordinates(self):
        geo = self.data["geometry"]
        return TerrainCoordinates(geo["width"], geo["length"], geo["resolution"], geo.get("origin_global", (0.0, 0.0)))

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()

    def heightfield_digest(self):
        """Hash only geometry, landforms, and erosion — excluding materials/vegetation/lighting."""
        payload = {
            "seed": self.data["identity"]["seed"],
            "geometry": self.data["geometry"],
            "landforms": self.data["landforms"],
            "erosion": self.data["erosion"],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    def clone(self, overrides=None):
        return TerrainSpec(deep_merge(self.data, overrides or {}))

    def to_json(self):
        return json.dumps(self.data, indent=2)

    @classmethod
    def from_file(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf-8-sig")))

    @classmethod
    def from_preset(cls, preset_name, overrides=None):
        from terrain.presets import get_terrain_preset_spec
        return get_terrain_preset_spec(preset_name, overrides=overrides)

    def save(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json() + "\n", encoding="utf-8")
        return target


class TerrainHistory:
    """Transactional SQLite revision & region rollback store."""

    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS revisions ("
                    "terrain_id TEXT, revision INTEGER, note TEXT, digest TEXT, spec_json TEXT, "
                    "PRIMARY KEY(terrain_id, revision))"
                )

    def commit(self, spec, note=""):
        tid = spec.data["identity"]["id"]
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                row = conn.execute(
                    "SELECT COALESCE(MAX(revision), 0) FROM revisions WHERE terrain_id=?", (tid,)
                ).fetchone()
                rev = row[0] + 1
                conn.execute(
                    "INSERT INTO revisions VALUES (?, ?, ?, ?, ?)",
                    (tid, rev, note, spec.digest(), spec.to_json()),
                )
        return rev

    def list_revisions(self, terrain_id):
        with closing(sqlite3.connect(self.db_path)) as conn:
            rows = conn.execute(
                "SELECT revision, note, digest FROM revisions WHERE terrain_id=? ORDER BY revision ASC",
                (terrain_id,),
            ).fetchall()
        return [{"revision": r, "note": n, "digest": d} for r, n, d in rows]

    def rollback(self, terrain_id, revision):
        with closing(sqlite3.connect(self.db_path)) as conn:
            row = conn.execute(
                "SELECT spec_json FROM revisions WHERE terrain_id=? AND revision=?",
                (terrain_id, revision),
            ).fetchone()
        if row is None:
            raise ValueError(f"Revision {revision} not found for terrain {terrain_id}")
        return TerrainSpec(json.loads(row[0]))
