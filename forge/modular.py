"""Universal modular asset inspection, snapping, enhancement, and license tracking."""
import hashlib
import json
from math import radians
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

from forge.components import _assign_box_uvs
from geometry.importers import load_objects
from studio.material_studio import apply_profile_to_scene_materials
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


ROLE_HINTS = (
    ("door", ("door", "portal", "gate", "entry")),
    ("window", ("window", "shutter", "casement")),
    ("balcony", ("balcony", "terrace", "railing")),
    ("roof", ("roof", "dormer", "shingle", "tile", "gable", "thatch")),
    ("chimney", ("chimney", "flue", "stack")),
    ("column_arch", ("corner", "pillar", "column", "arch", "buttress")),
    ("beam", ("beam", "rafter", "truss", "lintel", "timber")),
    ("foundation", ("foundation", "plinth", "base", "step", "stair")),
    ("ornament", ("ornament", "gargoyle", "finial", "crest", "sign", "lantern")),
    ("wall", ("wall", "facade", "masonry", "plaster")),
    ("floor", ("floor", "deck", "slab")),
)

SOCKET_COMPATIBILITY = {
    "foundation_top": {"wall_bottom", "floor_bottom", "column_bottom", "door_threshold", "staircase_base"},
    "wall_top": {"wall_bottom", "roof_eave", "balcony_anchor", "chimney_mount", "beam_end"},
    "wall_left": {"wall_right", "corner_join"},
    "wall_right": {"wall_left", "corner_join"},
    "wall_corner": {"wall_corner", "column_bottom", "beam_end"},
    "wall_extension": {"wall_left", "wall_right"},
    "opening_frame": {"door_threshold", "window_sill"},
    "roof_eave": {"chimney_mount", "dormer_base", "ornament_mount"},
    "floor_top": {"staircase_base", "wall_bottom", "balcony_anchor"},
    "exterior_mount": {"balcony_anchor", "ornament_mount", "beam_end", "staircase_base"},
}

STANDARD_SOCKET_SCHEMA = {
    "wall_corner": {"normal": [1, 0, 0], "max_gap_m": 0.05},
    "wall_extension": {"normal": [1, 0, 0], "max_gap_m": 0.05},
    "roof_connection": {"normal": [0, 0, 1], "max_gap_m": 0.08},
    "floor_connection": {"normal": [0, 0, 1], "max_gap_m": 0.06},
    "foundation": {"normal": [0, 0, 1], "max_gap_m": 0.06},
    "window": {"normal": [0, -1, 0], "max_gap_m": 0.04},
    "door": {"normal": [0, -1, 0], "max_gap_m": 0.04},
    "beam": {"normal": [0, 0, 1], "max_gap_m": 0.08},
    "column": {"normal": [0, 0, 1], "max_gap_m": 0.06},
    "balcony": {"normal": [0, -1, 0], "max_gap_m": 0.08},
    "staircase": {"normal": [0, 0, 1], "max_gap_m": 0.12},
    "decoration": {"normal": [0, 0, 1], "max_gap_m": 0.12},
}


def infer_asset_role(name):
    low = name.lower()
    for role, keys in ROLE_HINTS:
        if any(k in low for k in keys):
            return role
    return "prop"


def inspect_modular_asset(path, license_record=None):
    """Import an asset in isolation and measure bounds, pivot, materials, and snap points."""
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"Asset file not found: {path}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = load_objects(path)
    meshes = [o for o in objects if o.type == "MESH"]
    if not meshes:
        raise ValueError(f"Asset contains no mesh geometry: {path.name}")

    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_v = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    max_v = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    size = max_v - min_v
    center = (min_v + max_v) * 0.5
    materials = sorted({m.name for o in meshes for m in o.data.materials if m})

    return {
        "name": path.stem,
        "path": str(path),
        "sha256": digest,
        "role": infer_asset_role(path.stem),
        "dimensions": [round(size.x, 4), round(size.y, 4), round(size.z, 4)],
        "bounds_min": [round(min_v.x, 4), round(min_v.y, 4), round(min_v.z, 4)],
        "bounds_max": [round(max_v.x, 4), round(max_v.y, 4), round(max_v.z, 4)],
        "origin_offset_z": round(-min_v.z, 4),
        "snap_points": {
            "base_center": [round(center.x, 4), round(center.y, 4), round(min_v.z, 4)],
            "top_center": [round(center.x, 4), round(center.y, 4), round(max_v.z, 4)],
            "left_edge": [round(min_v.x, 4), round(center.y, 4), round(min_v.z, 4)],
            "right_edge": [round(max_v.x, 4), round(center.y, 4), round(min_v.z, 4)],
        },
        "materials": materials,
        "license": license_record or {
            "source": path.parent.name,
            "redistribution": "check_pack_license",
            "attribution_required": True,
        },
    }


def register_modular_catalog(paths, output_json=None, license_record=None):
    """Inspect a list of modular asset files and optionally save a reusable catalog JSON."""
    entries = {}
    for p in paths:
        meta = inspect_modular_asset(p, license_record=license_record)
        entries[meta["name"]] = meta
    if output_json is not None:
        target = Path(output_json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    return entries


def snap_modular_piece(collection, path, name, location, rotation_deg=0.0, target_width=None, target_height=None, art_profile=None, asset_root=None, quality="production"):
    """Load, ground-align, optionally scale-adapt, and stylize a modular architectural asset."""
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"Missing modular asset: {path}")

    objects = load_objects(path)
    meshes = [o for o in objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_z = min(p.z for p in pts) if pts else 0.0
    max_z = max(p.z for p in pts) if pts else 1.0
    min_x = min(p.x for p in pts) if pts else -0.5
    max_x = max(p.x for p in pts) if pts else 0.5
    width = max(0.05, max_x - min_x)
    height = max(0.05, max_z - min_z)

    anchor = bpy.data.objects.new(name, None)
    collection.objects.link(anchor)
    sx = (target_width / width) if target_width else 1.0
    sz = (target_height / height) if target_height else 1.0
    sy = sx
    anchor.scale = (sx, sy, sz)
    anchor.location = (location[0], location[1], location[2] - min_z * sz)
    anchor.rotation_euler.z = radians(rotation_deg)

    for obj in objects:
        for parent in list(obj.users_collection):
            parent.objects.unlink(obj)
        collection.objects.link(obj)
        if obj.parent is None:
            obj.parent = anchor
        if obj.type == "MESH":
            for poly in obj.data.polygons:
                poly.use_smooth = True

    root = Path(asset_root) if asset_root else None
    if root is None:
        try:
            root = resolve_asset_root()
        except ValueError:
            root = path.parent.parent
    tex_idx = build_texture_index(root)
    relink_images(tex_idx, extra_dirs=(path.parent, path.parent.parent / "Textures"))
    if art_profile is not None:
        apply_profile_to_scene_materials(art_profile, quality=quality)

    anchor["atelier_modular_source"] = path.name
    anchor["atelier_modular_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    anchor["atelier_modular_role"] = infer_asset_role(path.stem)
    return anchor


def default_sockets_for_role(role, bounds_min, bounds_max):
    """Build standard connection sockets for a modular architectural component."""
    min_v = Vector(bounds_min)
    max_v = Vector(bounds_max)
    center = (min_v + max_v) * 0.5
    if role == "foundation":
        return {"foundation_top": [center.x, center.y, max_v.z]}
    if role == "wall":
        return {
            "wall_bottom": [center.x, center.y, min_v.z],
            "wall_top": [center.x, center.y, max_v.z],
            "wall_left": [min_v.x, center.y, min_v.z],
            "wall_right": [max_v.x, center.y, min_v.z],
            "opening_frame": [center.x, min_v.y, min_v.z],
            "exterior_mount": [center.x, min_v.y, center.z],
        }
    if role == "roof":
        return {
            "roof_eave": [center.x, center.y, min_v.z],
            "roof_apex": [center.x, center.y, max_v.z],
        }
    if role == "door":
        return {"door_threshold": [center.x, center.y, min_v.z]}
    if role == "window":
        return {"window_sill": [center.x, center.y, min_v.z]}
    if role == "balcony":
        return {"balcony_anchor": [center.x, max_v.y, min_v.z]}
    if role == "chimney":
        return {"chimney_mount": [center.x, center.y, min_v.z]}
    if role == "column_arch":
        return {
            "column_bottom": [center.x, center.y, min_v.z],
            "wall_top": [center.x, center.y, max_v.z],
            "corner_join": [center.x, center.y, min_v.z],
        }
    return {
        "base_center": [center.x, center.y, min_v.z],
        "top_center": [center.x, center.y, max_v.z],
    }


def _object_world_bounds(obj):
    meshes = [o for o in ([obj] + list(obj.children_recursive)) if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if not pts:
        v = obj.matrix_world.translation
        return v.copy(), v.copy()
    return (
        Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
        Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))),
    )


def connect_modular_components(
    base_obj,
    attach_obj,
    base_socket="foundation_top",
    attach_socket="wall_bottom",
    *,
    offset=(0.0, 0.0, 0.0),
):
    """Align and snap attach_obj onto base_obj via validated architectural sockets."""
    allowed = SOCKET_COMPATIBILITY.get(base_socket, set())
    if attach_socket not in allowed:
        raise ValueError(
            f"Incompatible modular socket pair: {base_socket} cannot connect to {attach_socket}"
        )

    bmin, bmax = _object_world_bounds(base_obj)
    amin, amax = _object_world_bounds(attach_obj)
    base_role = str(base_obj.get("atelier_modular_role", infer_asset_role(base_obj.name)))
    attach_role = str(attach_obj.get("atelier_modular_role", infer_asset_role(attach_obj.name)))
    bsockets = default_sockets_for_role(base_role, bmin, bmax)
    asockets = default_sockets_for_role(attach_role, amin, amax)

    b_pt = Vector(bsockets.get(base_socket, [(bmin.x + bmax.x) * 0.5, (bmin.y + bmax.y) * 0.5, bmax.z]))
    a_pt = Vector(asockets.get(attach_socket, [(amin.x + amax.x) * 0.5, (amin.y + amax.y) * 0.5, amin.z]))
    delta = (b_pt + Vector(offset)) - a_pt
    attach_obj.location = Vector(attach_obj.location) + delta
    attach_obj["atelier_connected_to"] = base_obj.name
    attach_obj["atelier_socket_pair"] = f"{base_socket}->{attach_socket}"
    return {
        "connected": True,
        "base": base_obj.name,
        "attached": attach_obj.name,
        "socket_pair": f"{base_socket}->{attach_socket}",
        "delta": [round(delta.x, 4), round(delta.y, 4), round(delta.z, 4)],
    }


def validate_modular_assembly(objects, *, max_gap_m=0.12):
    """Verify structural connectivity across assembled modular building components."""
    meshes = [o for o in objects if o.type == "MESH"]
    role_bounds = {}
    for o in meshes:
        role = str(o.get("atelier_modular_role") or o.get("atelier_forge_role") or infer_asset_role(o.name))
        bmin, bmax = _object_world_bounds(o)
        role_bounds.setdefault(role, []).append((o, bmin, bmax))

    defects = []
    if "wall" not in role_bounds:
        defects.append("Assembly contains no wall components.")
    if "roof" not in role_bounds:
        defects.append("Assembly contains no roof components.")
    if "foundation" in role_bounds and "wall" in role_bounds:
        f_top = max(b[2].z for b in role_bounds["foundation"])
        w_min = min(b[1].z for b in role_bounds["wall"])
        if w_min - f_top > max_gap_m:
            defects.append(f"Wall base ({w_min:.2f}m) sits above foundation top ({f_top:.2f}m).")
    if "wall" in role_bounds and "roof" in role_bounds:
        w_top = max(b[2].z for b in role_bounds["wall"])
        r_min = min(b[1].z for b in role_bounds["roof"])
        if r_min - w_top > max_gap_m:
            defects.append(f"Roof eave ({r_min:.2f}m) floats above walls ({w_top:.2f}m).")
    if "door" in role_bounds and "wall" in role_bounds:
        f_top = max(b[2].z for b in role_bounds.get("foundation", role_bounds["wall"]))
        if "foundation" not in role_bounds:
            f_top = min(b[1].z for b in role_bounds["wall"])
        for door_obj, dmin, _ in role_bounds["door"]:
            if dmin.z > f_top + 0.65:
                defects.append(f"Door {door_obj.name} threshold ({dmin.z:.2f}m) is inaccessible above floor ({f_top:.2f}m).")

    return {
        "valid": len(defects) == 0,
        "roles_present": sorted(role_bounds.keys()),
        "defects": defects,
    }


def _classify_island_role(bmin, bmax, total_min, total_max, mat_names, src_name):
    size = bmax - bmin
    total_size = Vector((
        max(0.1, total_max.x - total_min.x),
        max(0.1, total_max.y - total_min.y),
        max(0.1, total_max.z - total_min.z),
    ))
    rel_z_bot = (bmin.z - total_min.z) / total_size.z
    rel_z_top = (bmax.z - total_min.z) / total_size.z
    hint_text = " ".join([src_name] + list(mat_names)).lower()
    for role, keys in ROLE_HINTS:
        if any(k in hint_text for k in keys):
            return role

    max_xy = max(size.x, size.y, 1e-4)
    min_xy = min(size.x, size.y)
    # Structural heuristics from geometry proportions & elevation
    if rel_z_bot >= 0.48 and (size.x * size.y >= 0.35 * total_size.x * total_size.y):
        return "roof"
    if rel_z_top >= 0.72 and size.z > max_xy * 1.4 and max_xy < 1.6:
        return "chimney"
    if rel_z_bot <= 0.14 and size.z <= 0.22 * total_size.z and size.x * size.y >= 0.45 * total_size.x * total_size.y:
        return "foundation"
    if 0.8 <= size.z <= 2.6 and 0.6 <= max_xy <= 2.4 and min_xy <= 0.45 and rel_z_bot <= 0.18:
        return "door"
    if 0.45 <= size.z <= 1.9 and 0.45 <= max_xy <= 2.2 and min_xy <= 0.45 and rel_z_bot >= 0.15:
        return "window"
    if size.z >= max_xy * 1.8 and min_xy <= 0.65:
        return "column_arch"
    if size.x * size.y >= 0.35 and size.z <= 0.45 and rel_z_bot >= 0.25:
        return "balcony"
    if min_xy <= 0.65 and max_xy >= 1.2 and size.z >= 1.5:
        return "wall"
    return "ornament"


def extract_architectural_components(
    source_path,
    *,
    output_dir=None,
    visual_dna=None,
    min_part_extent_m=0.25,
):
    """Non-destructively extract reusable architectural components from a complete building model.

    If a model is a single fused shell or cannot be reliably segmented, honestly flags
    extractable=False and retains it as a complete reference/structure asset.
    """
    src = Path(source_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Source building not found: {src}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    loaded = load_objects(src)
    meshes = [o for o in loaded if o.type == "MESH" and len(o.data.polygons) > 0]
    if not meshes:
        return {
            "source": str(src),
            "extractable": False,
            "status": "no_mesh_geometry",
            "components": [],
        }

    # Global building bounds for elevation heuristics
    all_pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    tot_min = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
    tot_max = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
    tot_vol = max(1e-4, (tot_max.x - tot_min.x) * (tot_max.y - tot_min.y) * (tot_max.z - tot_min.z))

    # Split each mesh into loose connected components in isolated BMesh passes
    candidates = []
    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        if len(obj.data.vertices) > 0:
            bpy.ops.mesh.separate(type="LOOSE")
        parts = [o for o in bpy.context.selected_objects if o.type == "MESH"]
        for part in parts:
            pts = [part.matrix_world @ Vector(c) for c in part.bound_box]
            if not pts:
                continue
            bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            size = bmax - bmin
            if max(size.x, size.y, size.z) < min_part_extent_m:
                continue
            mat_names = [m.name for m in part.data.materials if m]
            role = _classify_island_role(bmin, bmax, tot_min, tot_max, mat_names, part.name)
            vol = size.x * size.y * size.z
            candidates.append((part, role, bmin, bmax, size, vol))

    unique_roles = {c[1] for c in candidates}
    max_ratio = max((c[5] / tot_vol for c in candidates), default=1.0)
    if len(candidates) <= 1 or (max_ratio > 0.90 and len(unique_roles) <= 1):
        return {
            "source": str(src),
            "extractable": False,
            "status": "fused_single_shell_retain_as_complete_asset",
            "candidate_count": len(candidates),
            "components": [],
        }

    out_root = Path(output_dir) if output_dir else Path("build") / "extracted_components" / src.stem
    out_root.mkdir(parents=True, exist_ok=True)
    exported = []
    for idx, (part, role, bmin, bmax, size, _vol) in enumerate(candidates):
        bm = bmesh.new()
        bm.from_mesh(part.data)
        degen = [f for f in bm.faces if f.calc_area() < 1e-6]
        if degen:
            bmesh.ops.delete(bm, geom=degen, context="FACES")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if not bm.loops.layers.uv:
            _assign_box_uvs(bm)
        bm.to_mesh(part.data)
        bm.free()

        if len(part.data.polygons) == 0:
            continue

        # Normalize local base pivot without mutating source asset on disk
        center_xy = Vector(((bmin.x + bmax.x) * 0.5, (bmin.y + bmax.y) * 0.5, bmin.z))
        shift = Matrix.Translation(-center_xy) @ part.matrix_world
        part.data.transform(shift)
        part.matrix_world = Matrix.Identity(4)
        part["atelier_modular_role"] = role
        part["atelier_extracted_from"] = src.name

        local_min, local_max = _object_world_bounds(part)
        sockets = default_sockets_for_role(role, local_min, local_max)
        comp_path = out_root / f"{src.stem}_{role}_{idx:02d}.blend"
        bpy.data.libraries.write(str(comp_path), {part, part.data}, fake_user=True)

        exported.append({
            "name": comp_path.stem,
            "role": role,
            "blend_path": str(comp_path),
            "validated": True,
            "dimensions": [round(size.x, 3), round(size.y, 3), round(size.z, 3)],
            "sockets": sockets,
            "faces": len(part.data.polygons),
        })

    return {
        "source": str(src),
        "extractable": len(exported) > 0,
        "status": "extracted_validated_components" if exported else "validation_rejected_all",
        "roles_extracted": sorted({c["role"] for c in exported}),
        "components": exported,
    }
