"""Versioned Terrain, Interior Protocol, and Settlement integration contracts."""
import json
from math import atan, degrees, sin, cos
from pathlib import Path


TERRAIN_CONTRACT_VERSION = 1
INTERIOR_PROTOCOL_VERSION = 1
SETTLEMENT_CONTRACT_VERSION = 1


class TerrainFixture:
    """Explicit test/analytical terrain heightfield (validates terrain contracts without pretending full Terrain Engine)."""

    def __init__(self, terrain_id="flat", base_z=0.0, slope_x=0.0, slope_y=0.0, wave_amp=0.0, wave_freq=0.35):
        self.terrain_id = terrain_id
        self.base_z = float(base_z)
        self.slope_x = float(slope_x)
        self.slope_y = float(slope_y)
        self.wave_amp = float(wave_amp)
        self.wave_freq = float(wave_freq)

    def sample(self, x, y):
        z = self.base_z + self.slope_x * x + self.slope_y * y
        if self.wave_amp:
            z += self.wave_amp * sin(x * self.wave_freq) * cos(y * self.wave_freq)
        return float(z)

    def normal(self, x, y):
        eps = 0.1
        dzdx = (self.sample(x + eps, y) - self.sample(x - eps, y)) / (2 * eps)
        dzdy = (self.sample(x, y + eps) - self.sample(x, y - eps)) / (2 * eps)
        nx, ny, nz = -dzdx, -dzdy, 1.0
        mag = (nx * nx + ny * ny + nz * nz) ** 0.5
        return (round(nx / mag, 4), round(ny / mag, 4), round(nz / mag, 4))


def evaluate_terrain_contract(terrain_source, footprint, origin=(0.0, 0.0), max_slope_deg=26.0):
    """Sample terrain elevations across a building footprint and return a versioned TerrainContract."""
    if terrain_source is None:
        terrain_source = TerrainFixture("flat_default")
    elif isinstance(terrain_source, dict):
        if "samples" not in terrain_source and "slope_x" not in terrain_source and "base_z" not in terrain_source:
            raise ValueError("Incompatible terrain data: expected TerrainFixture or terrain dict with samples/elevation parameters")
        terrain_source = TerrainFixture(**{k: v for k, v in terrain_source.items() if k in ("terrain_id", "base_z", "slope_x", "slope_y", "wave_amp", "wave_freq")})

    ox, oy = origin
    pts = [(ox + x, oy + y) for x, y in footprint["points"]]
    # Include center and edge midpoints for accurate span sampling
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    sample_pts = list(pts) + [(cx, cy)]

    samples = []
    for px, py in sample_pts:
        z = terrain_source.sample(px, py)
        n = terrain_source.normal(px, py)
        samples.append({"x": round(px, 3), "y": round(py, 3), "z": round(z, 3), "normal": list(n)})

    zs = [s["z"] for s in samples]
    min_z, max_z = min(zs), max(zs)
    span = max(footprint["bounds"]["width"], footprint["bounds"]["length"], 1.0)
    delta_z = max_z - min_z
    slope_deg = round(degrees(atan(delta_z / span)), 2)

    recommended_foundation = "stone_base"
    if slope_deg > 12.0:
        recommended_foundation = "pillar_supported"
    elif slope_deg > 4.0:
        recommended_foundation = "terraced"

    requested_edits = []
    if delta_z > 0.25:
        requested_edits.append({
            "action": "retaining_pad_or_step",
            "reversible": True,
            "target_elevation": round(max_z, 3),
            "delta_z": round(delta_z, 3),
        })

    return {
        "schema_version": TERRAIN_CONTRACT_VERSION,
        "terrain_id": getattr(terrain_source, "terrain_id", "custom"),
        "origin": [round(ox, 3), round(oy, 3)],
        "samples": samples,
        "min_z": round(min_z, 3),
        "max_z": round(max_z, 3),
        "mean_z": round(sum(zs) / len(zs), 3),
        "slope_deg": slope_deg,
        "slope_valid": slope_deg <= max_slope_deg,
        "recommended_foundation": recommended_foundation,
        "requested_terrain_edits": requested_edits,
    }


def export_interior_contract(spec, footprint, floor_metadata, openings_metadata, stair_meta):
    """Export versioned InteriorProtocol metadata for the future Interior Generation Engine."""
    dims = spec.data["dimensions"]
    thick = float(dims["wall_thickness"])
    bounds = footprint["bounds"]
    rooms = []
    for fl in floor_metadata:
        f_idx = fl["floor_index"]
        rooms.append({
            "room_id": f"{spec.data['identity']['id']}_room_f{f_idx:02d}",
            "floor_index": f_idx,
            "floor_z": fl["elevation_z"],
            "ceiling_z": fl["ceiling_z"],
            "clear_height": round(fl["height"] - 0.16, 3),
            "interior_bounds": {
                "min_x": round(bounds["min_x"] + thick, 3),
                "max_x": round(bounds["max_x"] - thick, 3),
                "min_y": round(bounds["min_y"] + thick, 3),
                "max_y": round(bounds["max_y"] - thick, 3),
            },
            "openings": [op for op in openings_metadata if op["floor"] == f_idx],
        })

    accessible_entrances = [op for op in openings_metadata if op["kind"] == "door" and op["floor"] == 0]
    return {
        "schema_version": INTERIOR_PROTOCOL_VERSION,
        "building_id": spec.data["identity"]["id"],
        "building_name": spec.data["identity"]["name"],
        "dimensions": {
            "width": dims["width"],
            "length": dims["length"],
            "wall_thickness": thick,
            "floor_count": dims["floor_count"],
        },
        "floors": floor_metadata,
        "room_candidates": rooms,
        "openings": openings_metadata,
        "stairs": stair_meta,
        "accessible_entrances": accessible_entrances,
        "material_boundaries": {
            "wall": spec.data["visual"]["materials"]["wall"]["name"],
            "floor": spec.data["visual"]["materials"]["frame"]["name"],
        },
        "constraints": {
            "preserve_manual_interiors": True,
            "clearance_around_doors_m": 1.2,
        },
    }


def diff_interior_impact(old_contract, new_contract):
    """Identify potentially affected interior spaces/connections after exterior edits without destroying interiors."""
    if old_contract is None:
        return {"has_conflicts": False, "affected_floors": [], "details": []}
    affected = []
    details = []
    old_floors = {f["floor_index"]: f for f in old_contract["floors"]}
    new_floors = {f["floor_index"]: f for f in new_contract["floors"]}
    for idx, nf in new_floors.items():
        of = old_floors.get(idx)
        if of is None:
            affected.append(idx)
            details.append(f"New floor {idx} added; interior space unpopulated.")
        elif of["height"] != nf["height"] or of["elevation_z"] != nf["elevation_z"]:
            affected.append(idx)
            details.append(f"Floor {idx} elevation/height changed ({of['height']}m -> {nf['height']}m); ceiling & furniture clearance affected.")
    for idx in set(old_floors) - set(new_floors):
        affected.append(idx)
        details.append(f"Floor {idx} removed; existing interior data would be orphaned.")

    if old_contract["dimensions"] != new_contract["dimensions"]:
        details.append("Building envelope dimensions changed; room boundary walls moved.")
    if len(old_contract["openings"]) != len(new_contract["openings"]):
        details.append(f"Opening count changed ({len(old_contract['openings'])} -> {len(new_contract['openings'])}); window/door clearances need resync.")
    if old_contract["stairs"] != new_contract["stairs"]:
        details.append("Stair configuration changed; vertical navigation shafts require update.")

    return {
        "has_conflicts": len(details) > 0,
        "affected_floors": sorted(set(affected)),
        "details": details,
        "action_required": "Review affected interior zones before overwriting manually decorated rooms." if details else "No interior conflicts detected.",
    }


def export_settlement_metadata(spec, footprint, openings_metadata, terrain_contract=None):
    """Export settlement-ready footprint, entrance approach, road setback, and placement clearance."""
    bounds = footprint["bounds"]
    doors = [op for op in openings_metadata if op["kind"] == "door" and op["floor"] == 0]
    primary_door = doors[0] if doors else {
        "world_center": [0.0, bounds["min_y"], 1.0],
        "outward_normal": [0.0, -1.0, 0.0],
    }
    clearance = round(max(bounds["width"], bounds["length"]) * 0.5 + 1.5, 2)
    return {
        "schema_version": SETTLEMENT_CONTRACT_VERSION,
        "building_id": spec.data["identity"]["id"],
        "category": spec.data["identity"]["category"],
        "style_profile": spec.data["identity"]["style_profile"],
        "footprint_polygon": footprint["points"],
        "dimensions": {"width": bounds["width"], "length": bounds["length"]},
        "primary_entrance": {
            "position": primary_door["world_center"],
            "approach_vector": primary_door["outward_normal"],
        },
        "road_setback_m": 2.0,
        "placement_clearance_radius_m": clearance,
        "terrain_slope_max_deg": terrain_contract["slope_deg"] if terrain_contract else 0.0,
    }


def save_contract(contract, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    return target
