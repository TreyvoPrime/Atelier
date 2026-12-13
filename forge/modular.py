"""Universal modular asset inspection, snapping, enhancement, and license tracking."""
import hashlib
import json
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

from geometry.importers import load_objects
from studio.material_studio import apply_profile_to_scene_materials
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


ROLE_HINTS = (
    ("door", ("door", "portal", "gate")),
    ("window", ("window", "shutter")),
    ("balcony", ("balcony", "terrace", "railing")),
    ("roof", ("roof", "dormer", "shingle", "tile")),
    ("corner", ("corner", "pillar", "column")),
    ("wall", ("wall", "arch", "facade")),
    ("floor", ("floor", "stair", "step")),
)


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
    return anchor
