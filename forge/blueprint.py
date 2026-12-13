"""SIACE Authoritative Building Blueprint, Construction Grammar, Dependency Graph, and Category Constraints (§2, §6, §13, §14)."""
from copy import deepcopy
import hashlib
import json
from math import hypot

from forge.footprints import check_footprint_plausibility, generate_footprint
from forge.geometry_2d import ensure_ccw, point_in_polygon, polygon_area
from forge.spec import BuildingSpec
from forge.styles import build_archetype_spec


class BlueprintValidationError(ValueError):
    """Raised when a blueprint or AI design intent violates mandatory SIACE invariants."""


# Architectural Construction Grammars (§13)
ARCHITECTURAL_GRAMMARS = {
    "building": {
        "required_roles": ("foundation", "floor_slab", "wall", "roof"),
        "allowed_attachments": ("opening_assembly", "stairs", "balcony", "details", "interior_wall"),
        "roof_rules": {
            "flat": {"requires": ("roof_slab", "parapet_or_drip")},
            "gable": {"requires": ("roof_slopes", "ridge", "eaves", "gables")},
            "hip": {"requires": ("hip_slopes", "ridge_or_apex", "eaves")},
            "shed": {"requires": ("single_slope", "fascia")},
            "gambrel": {"requires": ("lower_slopes", "upper_slopes", "gables")},
            "mansard": {"requires": ("skirt_slopes", "upper_cap", "parapet_trim")},
            "curved": {"requires": ("vault_segments", "end_caps")},
            "dome": {"requires": ("drum", "hemisphere_cap", "deck")},
            "tower": {"requires": ("drum", "conical_spire", "deck")},
            "spire": {"requires": ("drum", "conical_spire", "deck")},
            "multi_section": {"requires": ("wing_slopes", "ridges", "valleys")},
        },
        "support_rules": {
            "foundation": ("terrain",),
            "floor_slab": ("foundation", "wall"),
            "wall": ("foundation", "floor_slab", "wall"),
            "interior_wall": ("floor_slab", "foundation"),
            "opening_assembly": ("wall",),
            "roof": ("wall", "floor_slab"),
            "stairs": ("floor_slab", "foundation", "wall"),
            "balcony": ("wall", "floor_slab"),
            "details": ("wall", "roof", "foundation"),
        },
    }
}

# Reusable Structural Intelligence Constraints Beyond Buildings (§14)
CATEGORY_STRUCTURAL_RULES = {
    "bridge": {
        "required_parts": ("abutment_start", "abutment_end", "deck"),
        "optional_parts": ("pier", "railing", "arch"),
        "rules": {"abutments_grounded_to_terrain": True, "deck_spans_abutments": True, "zero_floating": True},
    },
    "road": {
        "required_parts": ("road_bed",),
        "optional_parts": ("curb", "drainage_gutter", "transition"),
        "rules": {"follows_terrain_elevation": True, "no_discontinuous_gaps": True, "zero_floating": True},
    },
    "staircase": {
        "required_parts": ("tread", "stringer_or_support"),
        "optional_parts": ("handrail", "landing"),
        "rules": {"base_supported": True, "top_connects_elevation": True, "uniform_riser_height": True},
    },
    "furniture": {
        "required_parts": ("support_base_or_legs", "body_or_surface"),
        "optional_parts": ("backrest", "armrest", "drawer"),
        "rules": {"base_contacts_floor": True, "components_attached": True, "zero_floating": True},
    },
    "fountain": {
        "required_parts": ("plinth", "basin", "water_plane"),
        "optional_parts": ("tiered_spindle", "nozzle"),
        "rules": {"plinth_grounded": True, "tiers_stacked_within_basin": True, "water_contained": True},
    },
    "tree": {
        "required_parts": ("trunk", "canopy_or_branches"),
        "optional_parts": ("roots", "twigs"),
        "rules": {"trunk_grounded": True, "canopy_attached_to_branches": True, "zero_floating_leaves": True},
    },
    "carriage": {
        "required_parts": ("chassis", "wheel_axle", "cabin_or_bed"),
        "optional_parts": ("yoke_pole", "canopy", "seat"),
        "rules": {"wheels_touch_ground": True, "chassis_supported_by_axles": True, "cabin_seated_on_chassis": True},
    },
    "fence": {
        "required_parts": ("post", "rail_or_panel"),
        "optional_parts": ("gate", "post_cap"),
        "rules": {"all_posts_grounded": True, "rails_connect_consecutive_posts": True},
    },
    "interior": {
        "required_parts": ("floor", "wall", "ceiling"),
        "optional_parts": ("door_portal", "window_aperture", "lighting_fixture"),
        "rules": {"enclosure_sealed": True, "door_passable_clearance": True, "furniture_grounded": True},
    },
    "environmental_structure": {
        "required_parts": ("base_anchor", "primary_structure"),
        "optional_parts": ("roof_cover", "brace"),
        "rules": {"base_grounded": True, "zero_floating_parts": True},
    },
}


class BuildingBlueprint:
    """Single source of truth for deterministic SIACE architectural compilation & validation."""

    def __init__(self, spec_or_dict, *, visual_dna=None, terrain_info=None, authorized_exceptions=None):
        self.spec = spec_or_dict if isinstance(spec_or_dict, BuildingSpec) else BuildingSpec(spec_or_dict)
        self.spec.validate()
        self.footprint = generate_footprint(self.spec)
        self.visual_dna = visual_dna
        self.terrain_info = dict(terrain_info or {"min_z": 0.0, "max_z": 0.0, "slope_deg": 0.0, "slope_valid": True})
        self.authorized_exceptions = list(authorized_exceptions or self.spec.data["metadata"].get("authorized_exceptions", []))
        self.data = self._build_authoritative_dict()
        self.validate()

    def _compute_interior_partitions(self, dims, pts):
        """Derive valid interior room boundary lines inside footprint without overlapping doors."""
        w, l = float(dims["width"]), float(dims["length"])
        partitions = []
        if self.footprint["kind"] in ("rectangular", "square") and w >= 6.5 and l >= 5.5 and len(dims["floor_heights"]) >= 1:
            # One subtle transverse interior room partition offset safely from central stair/entry
            x_div = round(w * 0.14, 3)
            y0, y1 = -l * 0.5 + float(dims["wall_thickness"]) * 0.5, l * 0.5 - float(dims["wall_thickness"]) * 0.5
            if point_in_polygon((x_div, 0.0), pts) and y1 - y0 >= 2.8:
                partitions.append({
                    "id": "interior_partition_0",
                    "floor": 0,
                    "start": [x_div, round(y0, 3)],
                    "end": [x_div, round(y1, 3)],
                    "thickness": round(min(0.18, float(dims["wall_thickness"]) * 0.75), 3),
                    "doorway": {"u_frac": 0.5, "width": 1.05, "height": round(min(2.1, dims["floor_heights"][0] - 0.35), 2)},
                })
        return partitions

    def _build_authoritative_dict(self):
        d = self.spec.data
        dims = d["dimensions"]
        arch = d["architecture"]
        pts = ensure_ccw(self.footprint["points"])
        hole = self.footprint.get("inner_hole")

        base_z = float(self.terrain_info.get("max_z", 0.0)) + max(0.15, min(0.55, float(dims["foundation_depth"]) * 0.35))
        elevs = []
        zc = base_z
        for f_idx, fh in enumerate(dims["floor_heights"]):
            elevs.append({"floor": f_idx, "z_bottom": round(zc, 4), "z_top": round(zc + float(fh), 4), "height": round(float(fh), 4)})
            zc += float(fh)

        if arch.get("tower"):
            self.authorized_exceptions.append({"type": "secondary_roof", "owner": "tower_turret"})
        if hole is not None:
            self.authorized_exceptions.append({"type": "uncovered_courtyard", "hole_polygon": hole})
        if arch.get("balconies"):
            self.authorized_exceptions.append({"type": "cantilever_balcony", "count": len(arch["balconies"])})

        return {
            "blueprint_version": 1,
            "identity": deepcopy(d["identity"]),
            "seed": int(d["metadata"].get("seed", 101)),
            "local_coordinate_system": {"origin": list(d.get("placement", {}).get("origin", [0.0, 0.0, 0.0])), "yaw_deg": float(dims.get("orientation_deg", 0.0)), "up_axis": "Z"},
            "footprint": {
                "kind": self.footprint["kind"],
                "outer_polygon": pts,
                "courtyard_hole": hole,
                "wings": deepcopy(self.footprint.get("wings", [])),
                "area_m2": self.footprint["plausibility"]["area_m2"],
            },
            "dimensions": deepcopy(dims),
            "foundation": {
                "type": arch.get("foundation_type", "stone_base"),
                "z_bottom": round(float(self.terrain_info.get("min_z", 0.0)) - 0.35, 4),
                "z_top": round(base_z, 4),
            },
            "floor_elevations": elevs,
            "upper_wall_top_z": round(zc, 4),
            "interior_walls": self._compute_interior_partitions(dims, pts),
            "roof": {
                "primary_roof_type": arch.get("roof_type", "gable"),
                "pitch_deg": float(dims.get("roof_pitch_deg", 34.0)),
                "overhang_m": float(arch.get("roof_overhang", 0.45)),
                "eave_thickness_m": float(arch.get("eave_thickness", 0.14)),
                "roof_height_m": float(dims.get("roof_height", 2.6)),
                "authorized_secondary_roofs": 1 if arch.get("tower") else len(self.footprint.get("wings", [])),
            },
            "openings": {"windows": deepcopy(arch["windows"]), "doors": deepcopy(arch.get("doors", []))},
            "extensions": {
                "balconies": deepcopy(arch.get("balconies", [])),
                "stairs": deepcopy(arch.get("stairs", {})),
                "tower": deepcopy(arch.get("tower")),
                "columns": bool(arch.get("columns")),
                "chimney": bool(arch.get("details", {}).get("chimney")),
            },
            "materials": deepcopy(d["visual"]["materials"]),
            "terrain_relationship": deepcopy(self.terrain_info),
            "authorized_exceptions": self.authorized_exceptions,
            "grammar": deepcopy(ARCHITECTURAL_GRAMMARS["building"]),
        }

    def validate(self):
        """Enforce hard mathematical blueprint schema & construction grammar rules."""
        issues = []
        fp = self.data["footprint"]
        plaus = check_footprint_plausibility(fp["outer_polygon"], fp.get("courtyard_hole"))
        if not plaus["plausible"]:
            issues.extend(plaus["issues"])

        dims = self.data["dimensions"]
        if not (1.0 <= dims["roof_pitch_deg"] <= 72.0):
            issues.append(f"Unsupported roof_pitch_deg ({dims['roof_pitch_deg']}); expected 1..72 deg.")
        if not (0.05 <= float(self.data["roof"]["overhang_m"]) <= 2.2):
            issues.append(f"Invalid roof overhang_m ({self.data['roof']['overhang_m']}m); expected 0.05..2.2m.")
        rtype = self.data["roof"]["primary_roof_type"]
        if rtype not in ARCHITECTURAL_GRAMMARS["building"]["roof_rules"]:
            issues.append(f"Unsupported roof_type '{rtype}'.")

        min_fh = min(float(h) for h in dims["floor_heights"])
        if min_fh < 2.0:
            issues.append(f"Minimum floor height ({min_fh}m) < 2.0m clearance.")

        win = self.data["openings"]["windows"]
        if float(win["height"]) + 0.35 > min_fh:
            issues.append(f"Window height ({win['height']}m) exceeds floor clearance ({min_fh}m).")
        if float(win["width"]) < 0.35 or float(win["width"]) > dims["width"] * 0.85:
            issues.append(f"Window width ({win['width']}m) out of valid structural bounds.")

        doors = self.data["openings"].get("doors", [])
        n_edges = len(fp["outer_polygon"])
        for idx, dr in enumerate(doors):
            if float(dr["height"]) + 0.2 > float(dims["floor_heights"][0]):
                issues.append(f"Door {idx} height ({dr['height']}m) exceeds ground floor height ({dims['floor_heights'][0]}m).")
            w_idx = int(dr.get("wall", 0)) % n_edges
            p0, p1 = fp["outer_polygon"][w_idx], fp["outer_polygon"][(w_idx + 1) % n_edges]
            wall_len = hypot(p1[0] - p0[0], p1[1] - p0[1])
            if float(dr["width"]) + 0.45 > wall_len:
                issues.append(f"Door {idx} width ({dr['width']}m) leaves insufficient masonry jamb on wall {w_idx} ({wall_len:.2f}m).")

        if issues:
            raise BlueprintValidationError("Invalid BuildingBlueprint: " + "; ".join(issues))
        return True

    def digest(self):
        return hashlib.sha256(json.dumps(self.data, sort_keys=True).encode("utf-8")).hexdigest()


def ai_intent_to_blueprint(intent, *, visual_dna=None, terrain_info=None):
    """Convert structured AI creative design intent into a strictly validated BuildingBlueprint.

    Rejects arbitrary raw AI world/vertex mesh injection unless validated through floor-plan rules.
    """
    if not isinstance(intent, dict):
        raise BlueprintValidationError("AI architectural intent must be a dict.")
    for blocked in ("raw_vertex_coords", "freehand_mesh_coords", "override_world_coords", "bypass_validation"):
        if blocked in intent:
            raise BlueprintValidationError(f"Unconstrained AI spatial key '{blocked}' is forbidden under SIACE.")

    archetype = intent.get("archetype", "house")
    wealth = intent.get("wealth", "modest")
    age = intent.get("age", "established")
    seed = int(intent.get("seed", 101))
    spec = build_archetype_spec(archetype, visual_dna=visual_dna, wealth=wealth, age=age, seed=seed, name=intent.get("name"))

    if "footprint" in intent:
        spec.data["architecture"]["footprint"] = str(intent["footprint"])
    if "roof_type" in intent:
        spec.data["architecture"]["roof_type"] = str(intent["roof_type"])
    if "floor_count" in intent:
        fc = int(intent["floor_count"])
        h0 = spec.data["dimensions"]["floor_heights"][0]
        spec.data["dimensions"]["floor_count"] = fc
        spec.data["dimensions"]["floor_heights"] = [round(h0 if i == 0 else max(2.4, h0 * 0.88), 2) for i in range(fc)]
    if "width_m" in intent:
        spec.data["dimensions"]["width"] = float(intent["width_m"])
    if "length_m" in intent:
        spec.data["dimensions"]["length"] = float(intent["length_m"])
    if "roof_pitch_deg" in intent:
        spec.data["dimensions"]["roof_pitch_deg"] = float(intent["roof_pitch_deg"])

    # Ensure polygonal/circular facets have sufficient straight jamb width for requested door
    fp_kind = spec.data["architecture"]["footprint"]
    if fp_kind in ("circular", "polygonal"):
        min_edge = (3.14 * spec.data["dimensions"]["width"]) / (20.0 if fp_kind == "circular" else 8.0)
        for dr in spec.data["architecture"].get("doors", []):
            dr["width"] = round(min(float(dr["width"]), max(0.55, min_edge - 0.5)), 2)

    return BuildingBlueprint(spec.validate(), visual_dna=visual_dna, terrain_info=terrain_info)


class StructuralDependencyGraph:
    """Semantic and geometric parent-child dependency DAG for a compiled building (§6)."""

    def __init__(self, blueprint_digest):
        self.blueprint_digest = blueprint_digest
        self.nodes = {}

    def register(
        self,
        component_id,
        component_type,
        *,
        obj_name=None,
        supporting_ids=(),
        attachment_interfaces=(),
        allowed_intersections=(),
        is_intentional_overhang=False,
        contact_tolerance_m=0.14,
    ):
        self.nodes[component_id] = {
            "component_id": component_id,
            "component_type": component_type,
            "object_name": obj_name or component_id,
            "supporting_ids": list(supporting_ids),
            "attachment_interfaces": list(attachment_interfaces),
            "allowed_intersections": list(allowed_intersections),
            "is_intentional_overhang": bool(is_intentional_overhang),
            "contact_tolerance_m": float(contact_tolerance_m),
        }

    def validate_semantics(self):
        issues = []
        rules = ARCHITECTURAL_GRAMMARS["building"]["support_rules"]
        for cid, node in self.nodes.items():
            ctype = node["component_type"]
            allowed_sup_types = rules.get(ctype, ())
            for sid in node["supporting_ids"]:
                if sid == "terrain":
                    if "terrain" not in allowed_sup_types:
                        issues.append(f"{cid} ({ctype}) cannot be supported directly by terrain.")
                    continue
                parent = self.nodes.get(sid)
                if parent is None:
                    # Also allow role-level support reference if a component with that role exists
                    parent = next((n for n in self.nodes.values() if n["component_type"] == sid), None)
                if parent is None:
                    issues.append(f"{cid} references missing supporting component '{sid}'.")
                elif allowed_sup_types and parent["component_type"] not in allowed_sup_types:
                    issues.append(f"{cid} ({ctype}) has invalid support {sid} ({parent['component_type']}); expected {allowed_sup_types}.")
        return {"valid": len(issues) == 0, "node_count": len(self.nodes), "issues": issues}

    def to_dict(self):
        return {"blueprint_digest": self.blueprint_digest, "nodes": deepcopy(self.nodes)}


def validate_category_structure(category, components, *, ground_z=0.0, tolerance_m=0.15):
    """Validate structural coherence for non-building asset categories (§14: bridge, road, furniture, tree, etc.)."""
    cat = str(category).strip().lower()
    if cat not in CATEGORY_STRUCTURAL_RULES:
        raise ValueError(f"Unsupported structural category '{category}'. Supported: {sorted(CATEGORY_STRUCTURAL_RULES)}")
    spec = CATEGORY_STRUCTURAL_RULES[cat]
    present_roles = {str(c.get("role", "")).lower(): c for c in components}
    defects = []

    for req in spec["required_parts"]:
        if req not in present_roles:
            defects.append(f"{cat}: missing required structural part '{req}'.")

    # Contact & ground rules
    ground_roles = {
        "abutment_start", "abutment_end", "road_bed", "support_base_or_legs",
        "plinth", "trunk", "wheel_axle", "post", "floor", "base_anchor", "stringer_or_support",
    }
    for c in components:
        role = str(c.get("role", "")).lower()
        min_z = float(c.get("min_z", ground_z))
        if role in ground_roles and min_z > ground_z + tolerance_m:
            defects.append(f"{cat}: grounded role '{role}' floats ({min_z:.3f}m > {ground_z + tolerance_m:.3f}m).")
        if c.get("parent_id"):
            parent = next((p for p in components if p.get("id") == c["parent_id"]), None)
            if parent is None:
                defects.append(f"{cat}: component '{c.get('id')}' references missing parent '{c['parent_id']}'.")
            else:
                # Simple vertical proximity check between child bottom and parent top
                p_max_z = float(parent.get("max_z", ground_z))
                p_min_z = float(parent.get("min_z", ground_z))
                if min_z > p_max_z + tolerance_m or float(c.get("max_z", min_z)) < p_min_z - tolerance_m:
                    defects.append(f"{cat}: '{c.get('id')}' is vertically disconnected from parent '{parent.get('id')}'.")

    return {"valid": len(defects) == 0, "category": cat, "rules": spec["rules"], "defects": defects}
