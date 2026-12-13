"""Non-destructive modular Quaternius asset pipeline for Even Roses Die."""
import hashlib
import json
import os
from math import cos, radians, sin
from pathlib import Path

import bpy

from geometry.importers import load_objects
from studio.shading import build_texture_index, relink_images, stylize_material


SUPPORTED_EXTS = {".fbx", ".gltf", ".glb", ".obj"}


def resolve_asset_root():
    root = Path(os.environ.get("EVEN_ROSES_ASSETS", Path.home() / "Desktop" / "Even Roses Die")).resolve()
    if not root.is_dir():
        raise ValueError("Set EVEN_ROSES_ASSETS to the Even Roses Die asset folder")
    return root


def _apply_geometry_refinement(obj, entry):
    """Stage 2: Selective non-destructive bevel/smoothing on architectural meshes."""
    if obj.type != "MESH" or not obj.data.polygons:
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if entry.get("bevel"):
        mod = obj.modifiers.new(name="AtelierBevel", type="BEVEL")
        mod.width = float(entry.get("bevel_width", 0.015))
        mod.segments = int(entry.get("bevel_segments", 2))
        mod.limit_method = "ANGLE"
        mod.angle_limit = radians(32.0)


def _apply_wind_sway(anchor, entry, wind_strength, frame_count, fps):
    """Stage 8: Subtle secondary environmental sway for trees, bushes, and banners."""
    if frame_count <= 1 or wind_strength == 0:
        return
    low = (entry.get("name", "") + " " + entry.get("file", "")).lower()
    is_banner = any(k in low for k in ("banner", "cloth", "flag", "awning"))
    is_foliage = any(k in low for k in ("tree", "bush", "flower", "grass", "clover", "fern", "vine"))
    if not (entry.get("sway") or is_banner or is_foliage):
        return
    amp = radians((1.4 if is_banner else 0.75) * min(2.5, abs(wind_strength) + 0.35))
    phase = (anchor.location.x * 0.37 + anchor.location.y * 0.53) % 6.283
    base_rx, base_ry = anchor.rotation_euler.x, anchor.rotation_euler.y
    step = max(1, fps // 4)
    for frame in range(1, frame_count + 1, step):
        t = (frame - 1) / max(1, fps)
        anchor.rotation_euler.x = base_rx + amp * sin(t * 1.7 + phase)
        anchor.rotation_euler.y = base_ry + amp * 0.7 * cos(t * 1.3 + phase * 0.8)
        anchor.keyframe_insert("rotation_euler", frame=frame)
    anchor.rotation_euler.x = base_rx
    anchor.rotation_euler.y = base_ry


def add_assets(scene, recipe, base, *, stylize=True, quality="preview", wind_strength=0.35, frame_count=1, fps=12):
    """Import, relink textures, refine, and stylize modular assets without altering source files."""
    root = resolve_asset_root()
    source = (base / recipe).resolve()
    if not source.is_relative_to(base.resolve()):
        raise ValueError("Asset recipe must be beside the cinematic brief")
    entries = json.loads(source.read_text(encoding="utf-8"))["assets"]

    collection = bpy.data.collections.new("Even Roses Die | modular assets")
    scene.collection.children.link(collection)

    texture_index = build_texture_index(root)
    manifest = []
    imported_cache = {}
    relinked_total = 0
    missing_all = []

    for entry in entries:
        path = (root / entry["file"]).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() not in SUPPORTED_EXTS or not path.is_file():
            raise ValueError(f"Missing or invalid asset: {entry['file']}")

        anchor = bpy.data.objects.new(entry.get("name", path.stem), None)
        collection.objects.link(anchor)
        anchor.location = entry["position"]
        anchor.rotation_euler.z = radians(entry.get("rotation", 0))
        scale = entry.get("scale", 1)
        anchor.scale = tuple(scale) if isinstance(scale, (list, tuple)) else (scale, scale, scale)

        cache_key = str(path)
        if cache_key in imported_cache:
            # Instance shared mesh data for repeated modular assets.
            objects = []
            for template in imported_cache[cache_key]:
                dup = bpy.data.objects.new(f"{anchor.name}_{template.name}", template.data)
                dup.location = template.location.copy()
                dup.rotation_euler = template.rotation_euler.copy()
                dup.scale = template.scale.copy()
                collection.objects.link(dup)
                dup.parent = anchor
                objects.append(dup)
        else:
            objects = load_objects(path)
            for obj in objects:
                for parent in list(obj.users_collection):
                    parent.objects.unlink(obj)
                collection.objects.link(obj)
                if obj.parent is None:
                    obj.parent = anchor
                if entry.get("refine", True):
                    _apply_geometry_refinement(obj, entry)
            imported_cache[cache_key] = [obj for obj in objects if obj.type == "MESH"]

            relink = relink_images(texture_index, extra_dirs=(path.parent, path.parent.parent / "Textures"))
            relinked_total += relink["relinked"]
            missing_all.extend(relink["missing"])

            if stylize:
                for obj in objects:
                    if obj.type == "MESH":
                        for mat in obj.data.materials:
                            stylize_material(mat, quality=quality)

        _apply_wind_sway(anchor, entry, wind_strength, frame_count, fps)

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        anchor["source_relative"] = entry["file"]
        anchor["source_sha256"] = digest
        anchor["atelier_asset"] = True
        manifest.append({
            "name": anchor.name,
            "file": entry["file"],
            "sha256": digest,
            "relinked_textures": relinked_total,
        })

    if missing_all:
        raise ValueError(f"Unresolved asset textures: {sorted(set(missing_all))}")
    return manifest
