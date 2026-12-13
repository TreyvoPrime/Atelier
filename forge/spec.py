"""Building Specification, hierarchical component dependency graph, locks, and rollback history."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3


CATEGORIES = {
    "residential",
    "commercial",
    "civic",
    "monumental",
    "industrial",
    "contemporary",
    "agricultural",
    "infrastructure",
    "religious",
    "military",
    "interior",
}

LOCKABLE_ASPECTS = {
    "footprint",
    "dimensions",
    "roof",
    "walls",
    "openings",
    "materials",
    "details",
    "silhouette",
    "style",
}

QUALITY_LEVELS = ("blockout", "preview", "production", "cinematic")

DEFAULT_SPEC = {
    "version": 1,
    "identity": {
        "id": "building-001",
        "name": "Unnamed Structure",
        "category": "residential",
        "subcategory": "cottage",
        "production": "generic",
        "art_direction": "stylized_fantasy",
        "style_profile": "rural_timber",
        "dependencies": [],
    },
    "dimensions": {
        "width": 8.0,
        "length": 6.0,
        "floor_count": 2,
        "floor_heights": [3.0, 2.8],
        "wall_thickness": 0.28,
        "roof_height": 2.6,
        "roof_pitch_deg": 34.0,
        "foundation_depth": 0.55,
        "orientation_deg": 0.0,
    },
    "architecture": {
        "footprint": "rectangular",
        "wing_width": 4.2,
        "wing_length": 4.0,
        "custom_polygon": [],
        "roof_type": "gable",
        "roof_overhang": 0.45,
        "eave_thickness": 0.14,
        "foundation_type": "stone_base",
        "windows": {
            "width": 1.15,
            "height": 1.35,
            "spacing": 2.6,
            "sill_height": 0.9,
            "frame_style": "mullion",
            "shutters": True,
            "arched": False,
        },
        "doors": [
            {
                "wall": 0,
                "offset": 0.0,
                "width": 1.25,
                "height": 2.25,
                "style": "paneled",
                "steps": True,
                "porch": True,
            }
        ],
        "stairs": {
            "enabled": True,
            "type": "straight",
            "exterior": False,
        },
        "balconies": [],
        "columns": False,
        "tower": None,
        "details": {
            "beams": True,
            "cornices": True,
            "braces": True,
            "chimney": True,
            "roof_trim": True,
            "railings": True,
            "density": 0.75,
        },
        "modular_kit": None,
    },
    "visual": {
        "materials": {
            "wall": {"class": "stone", "color": [0.76, 0.68, 0.56, 1.0], "name": "WallPlaster"},
            "frame": {"class": "wood", "color": [0.24, 0.15, 0.10, 1.0], "name": "TimberFrame"},
            "roof": {"class": "stone", "color": [0.48, 0.19, 0.13, 1.0], "name": "RoofTiles"},
            "foundation": {"class": "stone", "color": [0.36, 0.34, 0.31, 1.0], "name": "FoundationStone"},
            "trim": {"class": "wood", "color": [0.32, 0.21, 0.14, 1.0], "name": "TrimWood"},
            "glass": {"class": "glass", "color": [0.18, 0.28, 0.38, 1.0], "name": "WindowGlass"},
            "door": {"class": "wood", "color": [0.28, 0.16, 0.09, 1.0], "name": "DoorWood"},
            "metal": {"class": "metal", "color": [0.24, 0.25, 0.28, 1.0], "name": "HardwareMetal"},
            "accent": {"class": "stone", "color": [0.72, 0.55, 0.28, 1.0], "name": "AccentOrnament"},
        },
        "weathering": 0.2,
        "quality_tier": "production",
    },
    "metadata": {
        "seed": 101,
        "backend": "bmesh_procedural",
        "asset_versions": {},
        "locks": [],
        "protected_components": [],
        "manual_overrides": {},
        "validation_status": "unvalidated",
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


class BuildingSpec:
    """Versioned, serializable, lock-aware architectural specification."""

    def __init__(self, data=None):
        self.data = deep_merge(DEFAULT_SPEC, data or {})
        self.validate()

    def validate(self):
        cat = self.data["identity"]["category"]
        if cat not in CATEGORIES:
            raise ValueError(f"Unknown architectural category: {cat}")
        dims = self.data["dimensions"]
        if dims["width"] <= 1.2 or dims["length"] <= 1.2:
            raise ValueError("Building width and length must exceed 1.2m")
        if dims["floor_count"] < 1 or dims["floor_count"] > 40:
            raise ValueError("floor_count must be between 1 and 40")
        if dims["wall_thickness"] < 0.08 or dims["wall_thickness"] > 1.5:
            raise ValueError("wall_thickness must be between 0.08m and 1.5m")
        locks = set(self.data["metadata"].get("locks", []))
        bad_locks = locks - LOCKABLE_ASPECTS
        if bad_locks:
            raise ValueError(f"Unsupported lock aspect(s): {sorted(bad_locks)}")
        tier = self.data["visual"].get("quality_tier", "production")
        if tier not in QUALITY_LEVELS:
            raise ValueError(f"Invalid quality_tier: {tier}")
        # Normalize floor_heights list length to floor_count
        fh = dims["floor_heights"]
        if isinstance(fh, (int, float)):
            dims["floor_heights"] = [float(fh)] * dims["floor_count"]
        else:
            heights = [float(h) for h in fh]
            while len(heights) < dims["floor_count"]:
                heights.append(heights[-1] if heights else 2.8)
            dims["floor_heights"] = heights[: dims["floor_count"]]
        return self

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()

    def aspect_digest(self, aspect):
        if aspect == "footprint":
            val = {
                "footprint": self.data["architecture"]["footprint"],
                "wing_width": self.data["architecture"].get("wing_width"),
                "wing_length": self.data["architecture"].get("wing_length"),
                "custom_polygon": self.data["architecture"].get("custom_polygon"),
            }
        elif aspect == "dimensions":
            val = self.data["dimensions"]
        elif aspect == "roof":
            val = {
                "roof_type": self.data["architecture"]["roof_type"],
                "roof_overhang": self.data["architecture"]["roof_overhang"],
                "eave_thickness": self.data["architecture"]["eave_thickness"],
                "roof_height": self.data["dimensions"]["roof_height"],
                "roof_pitch_deg": self.data["dimensions"]["roof_pitch_deg"],
                "tower": self.data["architecture"].get("tower"),
            }
        elif aspect == "walls":
            val = {
                "wall_thickness": self.data["dimensions"]["wall_thickness"],
                "floor_count": self.data["dimensions"]["floor_count"],
                "floor_heights": self.data["dimensions"]["floor_heights"],
            }
        elif aspect == "openings":
            val = {
                "windows": self.data["architecture"]["windows"],
                "doors": self.data["architecture"]["doors"],
            }
        elif aspect == "materials":
            val = self.data["visual"]["materials"]
        elif aspect == "details":
            val = {
                "details": self.data["architecture"]["details"],
                "balconies": self.data["architecture"]["balconies"],
                "columns": self.data["architecture"]["columns"],
            }
        elif aspect == "style":
            val = {
                "style_profile": self.data["identity"]["style_profile"],
                "art_direction": self.data["identity"]["art_direction"],
            }
        elif aspect == "silhouette":
            val = {
                "dimensions": self.data["dimensions"],
                "footprint": self.data["architecture"]["footprint"],
                "roof_type": self.data["architecture"]["roof_type"],
            }
        else:
            val = {}
        return hashlib.sha256(json.dumps(val, sort_keys=True).encode("utf-8")).hexdigest()

    def check_locks_against(self, new_spec, unlock=()):
        """Raise ValueError if a locked architectural aspect would change."""
        locked = set(self.data["metadata"].get("locks", [])) - set(unlock)
        violations = []
        for aspect in sorted(locked):
            if self.aspect_digest(aspect) != new_spec.aspect_digest(aspect):
                violations.append(aspect)
        if violations:
            raise ValueError(f"Locked architectural aspect(s) cannot be modified: {violations}")

    def lock(self, *aspects):
        for a in aspects:
            if a not in LOCKABLE_ASPECTS:
                raise ValueError(f"Unknown lock aspect: {a}")
            if a not in self.data["metadata"]["locks"]:
                self.data["metadata"]["locks"].append(a)
        return self

    def unlock(self, *aspects):
        self.data["metadata"]["locks"] = [a for a in self.data["metadata"]["locks"] if a not in aspects]
        return self

    def clone(self, overrides=None):
        merged = deep_merge(self.data, overrides or {})
        return BuildingSpec(merged)

    def to_json(self):
        return json.dumps(self.data, indent=2)

    @classmethod
    def from_file(cls, path):
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        return cls(raw)

    def save(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json() + "\n", encoding="utf-8")
        return target


class DependencyGraph:
    """Hierarchical architectural dependency graph tracking component relationships & selective rebuilds."""

    NODES = (
        "terrain_interface",
        "foundation",
        "floors",
        "walls",
        "openings",
        "stairs",
        "balconies",
        "roof",
        "details",
        "materials",
        "interior_interface",
    )

    EDGES = {
        "terrain_interface": ["foundation"],
        "foundation": ["floors", "walls", "stairs"],
        "floors": ["walls", "stairs", "balconies", "roof", "interior_interface"],
        "walls": ["openings", "balconies", "details", "roof", "interior_interface"],
        "openings": ["details", "interior_interface"],
        "stairs": ["interior_interface"],
        "balconies": ["details"],
        "roof": ["details", "interior_interface"],
        "details": [],
        "materials": [],
        "interior_interface": [],
    }

    @classmethod
    def affected_components(cls, old_spec, new_spec):
        """Determine the minimal set of components that need regeneration when specs differ."""
        if old_spec is None:
            return list(cls.NODES)
        roots = []
        if old_spec.aspect_digest("footprint") != new_spec.aspect_digest("footprint") or (
            old_spec.data["dimensions"]["width"] != new_spec.data["dimensions"]["width"]
            or old_spec.data["dimensions"]["length"] != new_spec.data["dimensions"]["length"]
            or old_spec.data["dimensions"]["foundation_depth"] != new_spec.data["dimensions"]["foundation_depth"]
            or old_spec.data["architecture"]["foundation_type"] != new_spec.data["architecture"]["foundation_type"]
        ):
            roots.extend(["terrain_interface", "foundation", "floors", "walls"])
        if old_spec.aspect_digest("walls") != new_spec.aspect_digest("walls"):
            roots.append("walls")
        if old_spec.aspect_digest("openings") != new_spec.aspect_digest("openings"):
            roots.append("openings")
        if old_spec.aspect_digest("roof") != new_spec.aspect_digest("roof"):
            roots.append("roof")
        if old_spec.aspect_digest("details") != new_spec.aspect_digest("details"):
            roots.append("details")
        if old_spec.data["architecture"]["stairs"] != new_spec.data["architecture"]["stairs"]:
            roots.append("stairs")
        if old_spec.data["architecture"]["balconies"] != new_spec.data["architecture"]["balconies"]:
            roots.append("balconies")
        if old_spec.aspect_digest("materials") != new_spec.aspect_digest("materials") or (
            old_spec.aspect_digest("style") != new_spec.aspect_digest("style")
        ):
            roots.append("materials")

        dirty = set()
        queue = list(dict.fromkeys(roots))
        while queue:
            node = queue.pop(0)
            if node in dirty:
                continue
            dirty.add(node)
            for dep in cls.EDGES.get(node, ()):
                if dep not in dirty:
                    queue.append(dep)
        return [n for n in cls.NODES if n in dirty]

    @classmethod
    def export_hierarchy(cls, spec):
        """Return a serializable semantic node tree for a BuildingSpec."""
        floors = []
        z = 0.0
        for idx, h in enumerate(spec.data["dimensions"]["floor_heights"]):
            floors.append({
                "id": f"floor_{idx:02d}",
                "elevation": round(z, 3),
                "height": round(h, 3),
                "children": [f"walls_{idx:02d}", f"openings_{idx:02d}", f"slab_{idx:02d}"],
            })
            z += h
        return {
            "id": spec.data["identity"]["id"],
            "name": spec.data["identity"]["name"],
            "children": {
                "terrain_interface": {"depends_on": []},
                "foundation": {"type": spec.data["architecture"]["foundation_type"], "depends_on": ["terrain_interface"]},
                "floors": floors,
                "roof": {"type": spec.data["architecture"]["roof_type"], "elevation": round(z, 3), "depends_on": ["walls"]},
                "stairs": {"config": spec.data["architecture"]["stairs"], "depends_on": ["floors"]},
                "balconies": {"count": len(spec.data["architecture"]["balconies"]), "depends_on": ["walls"]},
                "details": {"config": spec.data["architecture"]["details"], "depends_on": ["walls", "roof", "openings"]},
                "interior_interface": {"depends_on": ["floors", "walls", "openings", "stairs"]},
            },
        }


class ForgeHistory:
    """Transactional SQLite revision store for undo, history inspection, and rollback."""

    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS revisions ("
                    "building_id TEXT, revision INTEGER, note TEXT, digest TEXT, spec_json TEXT, "
                    "PRIMARY KEY(building_id, revision))"
                )

    def commit(self, spec, note=""):
        bid = spec.data["identity"]["id"]
        with closing(sqlite3.connect(self.db_path)) as conn:
            with conn:
                row = conn.execute(
                    "SELECT COALESCE(MAX(revision), 0) FROM revisions WHERE building_id=?", (bid,)
                ).fetchone()
                rev = row[0] + 1
                conn.execute(
                    "INSERT INTO revisions VALUES (?, ?, ?, ?, ?)",
                    (bid, rev, note, spec.digest(), spec.to_json()),
                )
        return rev

    def list_revisions(self, building_id):
        with closing(sqlite3.connect(self.db_path)) as conn:
            rows = conn.execute(
                "SELECT revision, note, digest FROM revisions WHERE building_id=? ORDER BY revision ASC",
                (building_id,),
            ).fetchall()
        return [{"revision": r, "note": n, "digest": d} for r, n, d in rows]

    def rollback(self, building_id, revision):
        with closing(sqlite3.connect(self.db_path)) as conn:
            row = conn.execute(
                "SELECT spec_json FROM revisions WHERE building_id=? AND revision=?",
                (building_id, revision),
            ).fetchone()
        if row is None:
            raise ValueError(f"Revision {revision} not found for building {building_id}")
        return BuildingSpec(json.loads(row[0]))
