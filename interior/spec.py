"""Interior Specification, stable entity identities, SpatialGraph, Connectivity, Acoustic Profiles, and History."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import uuid

from forge.interfaces import INTERIOR_PROTOCOL_VERSION


SHARED_SPATIAL_PROTOCOL_VERSION = 1
AUDIO_CONTRACT_VERSION = 1
NAVIGATION_CONTRACT_VERSION = 1

BUILDING_CATEGORIES = (
    "residential",
    "commercial",
    "civic",
    "hospital",
    "school",
    "office",
    "monumental",
    "industrial",
    "scifi",
    "custom",
)

QUALITY_LEVELS = ("blockout", "preview", "production", "cinematic")

LOCKABLE_INTERIOR_ASPECTS = {
    "layout",
    "walls",
    "doors",
    "windows",
    "furniture",
    "materials",
    "decorations",
    "style",
    "lighting",
}

DRESSING_LAYERS = (
    "architectural_detail",
    "primary_furniture",
    "secondary_furniture",
    "functional_props",
    "decorative_props",
    "surface_wear",
    "scene_specific",
)

# Documented material acoustic absorption coefficients (Sabine alpha mid-band approximations)
SURFACE_ABSORPTION = {
    "stone": 0.04,
    "concrete": 0.03,
    "brick": 0.04,
    "plaster": 0.05,
    "glass": 0.06,
    "metal": 0.04,
    "ceramic": 0.03,
    "wood": 0.12,
    "leather": 0.28,
    "fabric": 0.58,
    "rug": 0.45,
    "curtain": 0.55,
    "vegetation": 0.35,
}

# Documented acoustic presets mapping labels -> quantitative studio audio parameters
ACOUSTIC_PROFILES = {
    "dry": {
        "absorption_multiplier": 1.65,
        "early_reflections_gain": 0.25,
        "late_reverb_gain": 0.15,
        "hf_damping": 0.72,
        "isolation_db": 32.0,
    },
    "absorptive": {
        "absorption_multiplier": 1.4,
        "early_reflections_gain": 0.35,
        "late_reverb_gain": 0.25,
        "hf_damping": 0.65,
        "isolation_db": 28.0,
    },
    "balanced": {
        "absorption_multiplier": 1.0,
        "early_reflections_gain": 0.55,
        "late_reverb_gain": 0.45,
        "hf_damping": 0.45,
        "isolation_db": 24.0,
    },
    "reflective": {
        "absorption_multiplier": 0.65,
        "early_reflections_gain": 0.80,
        "late_reverb_gain": 0.70,
        "hf_damping": 0.25,
        "isolation_db": 26.0,
    },
    "reverberant": {
        "absorption_multiplier": 0.42,
        "early_reflections_gain": 0.88,
        "late_reverb_gain": 0.92,
        "hf_damping": 0.18,
        "isolation_db": 30.0,
    },
    "enclosed_small": {
        "absorption_multiplier": 1.15,
        "early_reflections_gain": 0.72,
        "late_reverb_gain": 0.28,
        "hf_damping": 0.52,
        "isolation_db": 30.0,
    },
    "open_hall": {
        "absorption_multiplier": 0.52,
        "early_reflections_gain": 0.78,
        "late_reverb_gain": 0.85,
        "hf_damping": 0.24,
        "isolation_db": 20.0,
    },
}

DEFAULT_INTERIOR_SPEC = {
    "version": 1,
    "identity": {
        "id": "interior-001",
        "name": "Unnamed Interior",
        "building_id": None,
        "production": "generic",
        "category": "residential",
        "style_profile": "residential_rustic",
        "art_direction": "stylized_fantasy",
        "narrative_context": "neutral",
        "seed": 401,
        "character_scale": {"height_m": 1.72, "radius_m": 0.34, "min_door_width_m": 0.85, "min_ceiling_m": 2.15},
    },
    "geometry": {
        "floor_count": 1,
        "floors": [
            {
                "floor_index": 0,
                "elevation_z": 0.0,
                "ceiling_height": 3.0,
                "ceiling_type": "flat",
                "slab_thickness": 0.16,
                "footprint": [[-4.5, -3.5], [4.5, -3.5], [4.5, 3.5], [-4.5, 3.5]],
            }
        ],
        "wall_thickness": 0.18,
        "exterior_wall_thickness": 0.26,
        "origin": [0.0, 0.0, 0.0],
        "orientation_deg": 0.0,
        "units": "meters",
    },
    "layout": {
        "mode": "parametric",  # parametric | constraint | manual | shell
        "corridor_width": 1.45,
        "room_program": [],
        "adjacencies": [],
        "manual_rooms": [],
        "manual_openings": [],
        "stairs": [],
        "voids": [],  # multi-story openings e.g. stairwells, atriums, mezzanines
    },
    "appearance": {
        "material_overrides": {},  # room_id or global slot -> {"class": ..., "color": ..., "name": ...}
        "detail_density": 0.72,
        "furniture_collections": [],
        "quality_tier": "production",
        "variant_index": 0,
    },
    "lighting": {
        "mode": "interior_practical",
        "practical_warmth": 1.0,
        "sunlight_enabled": True,
        "lighting_zones": [],
    },
    "generation": {
        "source_assets": [],
        "locks": [],
        "protected_entities": [],
        "manual_overrides": {},
        "layer_states": {
            layer: {"enabled": True, "locked": False, "visible": True}
            for layer in DRESSING_LAYERS
        },
        "validation_status": "unvalidated",
        "hardware_mode": "auto",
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


def stable_entity_id(namespace, key):
    """Deterministic persistent UUIDv5 identifier independent of mutable Blender names."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"atelier.interior/{namespace}/{key}"))


def iter_collection_objects(col):
    """Safely snapshot all unique Blender objects in a collection tree (avoids Collection.all_objects cache UAF)."""
    if col is None:
        return []
    seen = set()
    out = []
    for c in [col] + list(col.children_recursive):
        for obj in list(c.objects):
            if obj is not None and obj.name not in seen:
                seen.add(obj.name)
                out.append(obj)
    return out


class InteriorSpec:
    """Versioned, serializable, lock-aware interior specification."""

    def __init__(self, data=None):
        self.data = deep_merge(DEFAULT_INTERIOR_SPEC, data or {})
        self.validate()

    def validate(self):
        ident = self.data["identity"]
        if ident["category"] not in BUILDING_CATEGORIES:
            raise ValueError(f"Unknown interior category: {ident['category']}")
        geo = self.data["geometry"]
        floors = geo.get("floors", [])
        if not floors:
            raise ValueError("Interior geometry requires at least one floor entry")
        geo["floor_count"] = len(floors)
        if geo["wall_thickness"] < 0.05 or geo["wall_thickness"] > 1.0:
            raise ValueError("wall_thickness must be between 0.05m and 1.0m")
        for idx, fl in enumerate(floors):
            fl.setdefault("floor_index", idx)
            if float(fl.get("ceiling_height", 3.0)) < 1.6:
                raise ValueError(f"Floor {idx} ceiling_height must be >= 1.6m")
            pts = fl.get("footprint", [])
            if len(pts) < 3:
                raise ValueError(f"Floor {idx} footprint requires at least 3 [x, y] points")
        app = self.data["appearance"]
        if app["quality_tier"] not in QUALITY_LEVELS:
            raise ValueError(f"Invalid quality_tier: {app['quality_tier']}")
        app["detail_density"] = max(0.0, min(1.0, float(app.get("detail_density", 0.72))))
        locks = set(self.data["generation"].get("locks", []))
        bad_locks = locks - LOCKABLE_INTERIOR_ASPECTS
        if bad_locks:
            raise ValueError(f"Unsupported lock aspect(s): {sorted(bad_locks)}")
        return self

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()

    def aspect_digest(self, aspect):
        if aspect == "layout":
            val = self.data["layout"]
        elif aspect == "walls":
            val = {"floors": self.data["geometry"]["floors"], "wall_thickness": self.data["geometry"]["wall_thickness"], "manual_rooms": self.data["layout"].get("manual_rooms")}
        elif aspect == "doors":
            val = [o for o in self.data["layout"].get("manual_openings", []) if o.get("kind") == "door"]
        elif aspect == "windows":
            val = [o for o in self.data["layout"].get("manual_openings", []) if o.get("kind") == "window"]
        elif aspect == "furniture":
            val = {"variant_index": self.data["appearance"]["variant_index"], "seed": self.data["identity"]["seed"], "furniture_collections": self.data["appearance"]["furniture_collections"]}
        elif aspect == "materials":
            val = self.data["appearance"]["material_overrides"]
        elif aspect == "decorations":
            val = {"detail_density": self.data["appearance"]["detail_density"], "narrative_context": self.data["identity"]["narrative_context"]}
        elif aspect == "style":
            val = {"style_profile": self.data["identity"]["style_profile"], "art_direction": self.data["identity"]["art_direction"]}
        elif aspect == "lighting":
            val = self.data["lighting"]
        else:
            val = {}
        return hashlib.sha256(json.dumps(val, sort_keys=True).encode("utf-8")).hexdigest()

    def check_locks_against(self, new_spec, unlock=()):
        locked = set(self.data["generation"].get("locks", [])) - set(unlock)
        violations = [a for a in sorted(locked) if self.aspect_digest(a) != new_spec.aspect_digest(a)]
        if violations:
            raise ValueError(f"Locked interior aspect(s) cannot be modified without unlocking: {violations}")

    def clone(self, updates=None):
        return InteriorSpec(deep_merge(self.data, updates or {}))

    def to_json(self):
        return json.dumps(self.data, indent=2)

    @classmethod
    def from_json(cls, text):
        return cls(json.loads(text))


class RoomConnectivityGraph:
    """Explicit graph of rooms, doors, arches, stairs, elevators, ladders, and reachability."""

    def __init__(self):
        self.nodes = {}  # room_id -> metadata
        self.edges = []  # list of dicts {from_room, to_room, kind, opening_id, passable, open_ratio}

    def add_room(self, room_dict):
        self.nodes[room_dict["id"]] = {
            "id": room_dict["id"],
            "entity_id": room_dict["entity_id"],
            "name": room_dict["name"],
            "role": room_dict["role"],
            "floor_index": room_dict["floor_index"],
            "intentionally_disconnected": bool(room_dict.get("intentionally_disconnected", False)),
        }

    def add_connection(self, from_room, to_room, kind="door", opening_id=None, passable=True, open_ratio=0.0):
        self.edges.append({
            "from_room": from_room,
            "to_room": to_room,
            "kind": kind,
            "opening_id": opening_id,
            "passable": bool(passable),
            "open_ratio": float(open_ratio),
        })

    def reachable_from(self, start_room_id):
        if start_room_id not in self.nodes:
            return set()
        visited = {start_room_id}
        queue = [start_room_id]
        while queue:
            cur = queue.pop(0)
            for edge in self.edges:
                if not edge["passable"]:
                    continue
                nxt = None
                if edge["from_room"] == cur:
                    nxt = edge["to_room"]
                elif edge["to_room"] == cur:
                    nxt = edge["from_room"]
                if nxt and nxt in self.nodes and nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        return visited

    def unreachable_rooms(self, entry_room_id=None):
        if not self.nodes:
            return []
        if entry_room_id is None:
            for edge in self.edges:
                if edge["from_room"] == "exterior" and edge["to_room"] in self.nodes:
                    entry_room_id = edge["to_room"]
                    break
            if entry_room_id is None:
                entry_room_id = next(iter(self.nodes))
        reached = self.reachable_from(entry_room_id)
        return [
            rid for rid, meta in self.nodes.items()
            if rid not in reached and not meta.get("intentionally_disconnected")
        ]

    def neighbors(self, room_id):
        out = []
        for edge in self.edges:
            if edge["from_room"] == room_id and edge["to_room"] != "exterior":
                out.append(edge["to_room"])
            elif edge["to_room"] == room_id and edge["from_room"] != "exterior":
                out.append(edge["from_room"])
        return sorted(set(out))

    def to_dict(self):
        return {"nodes": list(self.nodes.values()), "edges": list(self.edges)}


class SpatialGraph:
    """Central semantic scene graph tying structure, openings, furnishings, lighting, and acoustics."""

    def __init__(self, interior_id):
        self.interior_id = interior_id
        self.entities = {}  # entity_id -> dict
        self.children = {}  # parent_entity_id -> [child_entity_id]

    def register(self, entity_id, kind, label, parent_id=None, **metadata):
        self.entities[entity_id] = {
            "entity_id": entity_id,
            "kind": kind,
            "label": label,
            "parent_id": parent_id,
            **metadata,
        }
        if parent_id is not None:
            self.children.setdefault(parent_id, [])
            if entity_id not in self.children[parent_id]:
                self.children[parent_id].append(entity_id)
        return entity_id

    def descendants(self, entity_id):
        out = []
        for cid in self.children.get(entity_id, ()):
            out.append(cid)
            out.extend(self.descendants(cid))
        return out

    def dependents_of_wall(self, wall_id):
        """Return all openings, mounted fixtures, and furnishings semantically attached to a wall."""
        wall_eid = next((eid for eid, ent in self.entities.items() if ent.get("wall_id") == wall_id), None)
        if wall_eid is None:
            return []
        return [self.entities[eid] for eid in self.descendants(wall_eid)]

    def to_dict(self):
        return {
            "interior_id": self.interior_id,
            "entity_count": len(self.entities),
            "entities": list(self.entities.values()),
        }


def import_architecture_contract(contract):
    """Validate and convert an Architecture Forge InteriorContract into an InteriorSpec."""
    if not isinstance(contract, dict) or contract.get("schema_version") != INTERIOR_PROTOCOL_VERSION:
        raise ValueError(f"Unsupported Architecture Forge interior contract version: {contract.get('schema_version') if isinstance(contract, dict) else type(contract)}")
    dims = contract.get("dimensions", {})
    width = float(dims.get("width", 0.0))
    length = float(dims.get("length", 0.0))
    thick = float(dims.get("wall_thickness", 0.28))
    if width <= 1.0 or length <= 1.0:
        raise ValueError("Imported building contract has invalid dimensions")

    floors_in = contract.get("floors", [])
    candidates = {c["floor_index"]: c for c in contract.get("room_candidates", [])}
    floors = []
    for fl in floors_in:
        f_idx = int(fl["floor_index"])
        cand = candidates.get(f_idx, {})
        b = cand.get("interior_bounds", {
            "min_x": -width * 0.5 + thick,
            "max_x": width * 0.5 - thick,
            "min_y": -length * 0.5 + thick,
            "max_y": length * 0.5 - thick,
        })
        fp = [
            [round(b["min_x"], 3), round(b["min_y"], 3)],
            [round(b["max_x"], 3), round(b["min_y"], 3)],
            [round(b["max_x"], 3), round(b["max_y"], 3)],
            [round(b["min_x"], 3), round(b["max_y"], 3)],
        ]
        floors.append({
            "floor_index": f_idx,
            "elevation_z": float(fl["elevation_z"]),
            "ceiling_height": float(fl["height"]),
            "ceiling_type": "flat",
            "slab_thickness": 0.16,
            "footprint": fp,
        })

    manual_openings = []
    for idx, op in enumerate(contract.get("openings", [])):
        manual_openings.append({
            "id": f"ext_op_{idx:03d}",
            "floor_index": int(op.get("floor", 0)),
            "kind": op.get("kind", "window"),
            "world_center": list(op.get("world_center", [0.0, 0.0, 1.0])),
            "outward_normal": list(op.get("outward_normal", [0.0, -1.0, 0.0])),
            "width": float(op.get("width", 1.1)),
            "height": float(op.get("height", 1.3)),
            "sill_z": float(op.get("sill_z", 0.9)),
            "exterior_synced": True,
        })

    stairs = list(contract.get("stairs", []))
    return InteriorSpec({
        "identity": {
            "id": f"{contract['building_id']}_interior",
            "name": f"{contract.get('building_name', 'Building')} Interior",
            "building_id": contract["building_id"],
        },
        "geometry": {
            "floors": floors,
            "exterior_wall_thickness": thick,
            "wall_thickness": max(0.10, round(thick * 0.65, 3)),
        },
        "layout": {
            "mode": "shell",
            "manual_openings": manual_openings,
            "stairs": stairs,
        },
        "generation": {
            "dependencies": {"architecture_contract_version": contract["schema_version"]},
        },
    })


def export_shared_spatial_contract(spec, floor_plans, graph, connectivity):
    """Export versioned shared spatial contract for Architecture Forge, Terrain Forge, and Scene Director."""
    return {
        "schema_version": SHARED_SPATIAL_PROTOCOL_VERSION,
        "interior_id": spec.data["identity"]["id"],
        "building_id": spec.data["identity"].get("building_id"),
        "units": spec.data["geometry"]["units"],
        "origin": list(spec.data["geometry"]["origin"]),
        "orientation_deg": spec.data["geometry"]["orientation_deg"],
        "floors": [
            {
                "floor_index": fp["floor_index"],
                "elevation_z": fp["elevation_z"],
                "ceiling_z": fp["elevation_z"] + fp["ceiling_height"],
                "rooms": [
                    {
                        "id": r["id"],
                        "entity_id": r["entity_id"],
                        "name": r["name"],
                        "role": r["role"],
                        "bounds": r["bounds"],
                        "polygon": r["polygon"],
                        "area_m2": r["area_m2"],
                        "volume_m3": round(r["area_m2"] * fp["ceiling_height"], 3),
                        "acoustic_profile": r["acoustic_profile"],
                    }
                    for r in fp["rooms"]
                ],
                "openings": fp["openings"],
            }
            for fp in floor_plans
        ],
        "connectivity": connectivity.to_dict(),
        "entity_count": len(graph.entities),
    }


class InteriorHistory:
    """SQLite-backed versioned InteriorSpec revisions and rollback history."""

    def __init__(self, db_path="build/interior-forge/history.sqlite"):
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as db:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS interior_revisions "
                    "(interior_id TEXT, revision INTEGER, digest TEXT, note TEXT, body TEXT, "
                    "PRIMARY KEY(interior_id, revision))"
                )

    def commit(self, spec, note=""):
        iid = spec.data["identity"]["id"]
        digest = spec.digest()
        with closing(sqlite3.connect(self.db_path)) as db:
            with db:
                row = db.execute(
                    "SELECT COALESCE(MAX(revision), 0) FROM interior_revisions WHERE interior_id=?",
                    (iid,),
                ).fetchone()
                rev = int(row[0]) + 1
                db.execute(
                    "INSERT INTO interior_revisions VALUES (?,?,?,?,?)",
                    (iid, rev, digest, note, spec.to_json()),
                )
        return rev

    def list_revisions(self, interior_id):
        with closing(sqlite3.connect(self.db_path)) as db:
            rows = db.execute(
                "SELECT revision, digest, note FROM interior_revisions WHERE interior_id=? ORDER BY revision ASC",
                (interior_id,),
            ).fetchall()
        return [{"revision": r[0], "digest": r[1], "note": r[2]} for r in rows]

    def rollback(self, interior_id, revision):
        with closing(sqlite3.connect(self.db_path)) as db:
            row = db.execute(
                "SELECT body FROM interior_revisions WHERE interior_id=? AND revision=?",
                (interior_id, revision),
            ).fetchone()
        if not row:
            raise ValueError(f"Interior revision {revision} not found for '{interior_id}'")
        return InteriorSpec.from_json(row[0])
