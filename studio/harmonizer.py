"""Universal Asset Harmonizer: Texture Processing, Material Interpretation, Geometry Standardization & Non-Destructive Derivatives."""
import hashlib
from pathlib import Path
from random import Random

import bpy
import bmesh
from mathutils import Matrix, Vector
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from geometry.importers import load_objects
from studio.material_studio import (
    CLASS_DEFAULTS,
    apply_material_profile,
    classify_material_region,
    snapshot_material_source,
)
from studio.visual_dna import resolve_visual_dna


def _default_harmonized_cache():
    return Path(__file__).resolve().parent.parent / "build" / ".harmonized_textures"


def validate_texture_image(image_path):
    """Validate readability, resolution, channels, and tileability edge seam delta on a texture file."""
    p = Path(image_path).resolve()
    if not p.is_file():
        return {"valid": False, "reason": "missing_file", "path": str(p)}
    try:
        with Image.open(p) as im:
            w, h = im.size
            mode = im.mode
            arr = np.array(im.convert("RGB"), dtype=np.float32) / 255.0
    except Exception as exc:
        return {"valid": False, "reason": f"corrupt_image:{exc}", "path": str(p)}

    horiz_seam = float(np.mean(np.abs(arr[:, 0, :] - arr[:, -1, :])))
    vert_seam = float(np.mean(np.abs(arr[0, :, :] - arr[-1, :, :])))
    seam_delta = round(0.5 * (horiz_seam + vert_seam), 4)
    return {
        "valid": True,
        "path": str(p),
        "width": int(w),
        "height": int(h),
        "mode": mode,
        "seam_delta": seam_delta,
        "likely_tileable": seam_delta < 0.085,
        "recommended_colorspace": "sRGB" if mode in ("RGB", "RGBA", "P") else "Non-Color",
    }


def harmonize_texture_for_dna(
    image_path,
    visual_dna,
    *,
    map_kind="BaseColor",
    max_resolution=1024,
    out_dir=None,
):
    """Create a non-destructive harmonized texture derivative matched to Visual DNA without altering source bytes."""
    p = Path(image_path).resolve()
    if not p.is_file():
        raise ValueError(f"Texture file not found: {image_path}")
    dna = resolve_visual_dna(visual_dna)
    tex_cfg = dna.data.get("texture_characteristics", {})
    smooth = max(0.0, min(1.0, float(tex_cfg.get("painterly_smoothing", 0.35))))
    sat_scale = float(tex_cfg.get("saturation_scale", 1.0))
    con_scale = float(tex_cfg.get("contrast_scale", 1.0))

    cache_root = Path(out_dir or _default_harmonized_cache()).resolve() / f"{dna.production_id}_{dna.digest[:10]}"
    cache_root.mkdir(parents=True, exist_ok=True)
    key_hash = hashlib.sha256(f"{p}|{map_kind}|{max_resolution}|{smooth}|{sat_scale}|{con_scale}".encode("utf-8")).hexdigest()[:12]
    out_path = cache_root / f"{p.stem}_{map_kind}_{key_hash}.png"
    if out_path.is_file():
        return {"path": str(out_path), "source": str(p), "cached": True}

    with Image.open(p) as im:
        has_alpha = "A" in im.getbands()
        alpha_band = im.getchannel("A") if has_alpha else None
        rgb = im.convert("RGB")
        if max(rgb.size) > int(max_resolution):
            scale = int(max_resolution) / max(rgb.size)
            new_sz = (max(16, int(round(rgb.width * scale))), max(16, int(round(rgb.height * scale))))
            rgb = rgb.resize(new_sz, Image.Resampling.LANCZOS)
            if alpha_band is not None:
                alpha_band = alpha_band.resize(new_sz, Image.Resampling.LANCZOS)

        if map_kind == "BaseColor":
            if smooth >= 0.25:
                # Edge-preserving stylized smoothing reduces raw photo grain while keeping contours crisp
                radius = 1 + int(round(smooth * 1.8))
                smoothed = rgb.filter(ImageFilter.MedianFilter(size=3 if radius <= 2 else 5))
                rgb = Image.blend(rgb, smoothed, min(0.75, smooth))
            if abs(sat_scale - 1.0) > 0.02:
                rgb = ImageEnhance.Color(rgb).enhance(sat_scale)
            if abs(con_scale - 1.0) > 0.02:
                rgb = ImageEnhance.Contrast(rgb).enhance(con_scale)
            out_im = rgb
            if alpha_band is not None:
                out_im = rgb.convert("RGBA")
                out_im.putalpha(alpha_band)
        elif map_kind in ("NormalGL", "Normal"):
            arr = np.array(rgb, dtype=np.float32) / 255.0
            n_scale = float(dna.data.get("terrain_appearance", {}).get("illustrated_normal_scale", 0.78))
            arr[..., 0] = 0.5 + (arr[..., 0] - 0.5) * n_scale
            arr[..., 1] = 0.5 + (arr[..., 1] - 0.5) * n_scale
            out_im = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0).round().astype(np.uint8))
        elif map_kind == "Roughness":
            gray = rgb.convert("L")
            arr = np.array(gray, dtype=np.float32) / 255.0
            r_floor = 0.24 if dna.realism_degree < 0.7 else 0.10
            arr = np.clip(arr * (1.0 - r_floor * 0.4) + r_floor, r_floor, 0.98)
            out_im = Image.fromarray((arr * 255.0).round().astype(np.uint8))
        else:
            out_im = rgb

        tmp = out_path.with_suffix(".tmp.png")
        out_im.save(tmp)
        tmp.replace(out_path)
    return {"path": str(out_path), "source": str(p), "cached": False}


def _has_deforming_rig(obj):
    if obj.type != "MESH":
        return False
    if obj.parent and obj.parent.type == "ARMATURE":
        return True
    if any(m.type == "ARMATURE" for m in obj.modifiers):
        return True
    if getattr(obj.data, "shape_keys", None) and len(obj.data.shape_keys.key_blocks) > 1:
        return True
    return False


def _ensure_mesh_uv_projection(mesh_obj, scale=0.5):
    mesh = mesh_obj.data
    if mesh.uv_layers:
        return False
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)
    bm.to_mesh(mesh)
    bm.free()
    return True


def standardize_asset_geometry(
    objects,
    visual_dna=None,
    *,
    expected_height_m=None,
    center_ground_pivot=True,
    generate_uvs=True,
    create_lods=False,
):
    """Standardize mesh normals, scale, ground pivot, UVs, and integrity while preserving rigs/morphs."""
    dna = resolve_visual_dna(visual_dna) if visual_dna is not None else None
    meshes = [o for o in objects if o and o.type == "MESH"]
    arms = [o for o in objects if o and o.type == "ARMATURE"]
    if not meshes:
        return {"valid": False, "reason": "no_meshes", "poly_count": 0}

    rigged = any(_has_deforming_rig(m) for m in meshes) or bool(arms)
    total_polys = 0
    repaired_meshes = 0
    added_uvs = 0
    non_manifold_edges = 0
    seen_sigs = set()
    duplicate_meshes = []

    bpy.context.view_layer.update()
    pts_all = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    min_v = Vector((min(p.x for p in pts_all), min(p.y for p in pts_all), min(p.z for p in pts_all)))
    max_v = Vector((max(p.x for p in pts_all), max(p.y for p in pts_all), max(p.z for p in pts_all)))
    cur_h = max(1e-4, max_v.z - min_v.z)

    scale_mult = 1.0
    if expected_height_m is not None and expected_height_m > 0.05:
        scale_mult = float(expected_height_m) / cur_h
    elif cur_h > 45.0:
        # Handle raw centimeter FBX exports (e.g. 200cm instead of 2m) automatically
        scale_mult = 0.01
    elif cur_h < 0.04:
        scale_mult = 100.0

    roots = [o for o in objects if o.parent is None]
    if abs(scale_mult - 1.0) > 1e-4:
        for r in roots:
            r.scale = tuple(c * scale_mult for c in r.scale)
        bpy.context.view_layer.update()

    if center_ground_pivot:
        pts_all = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
        min_v = Vector((min(p.x for p in pts_all), min(p.y for p in pts_all), min(p.z for p in pts_all)))
        max_v = Vector((max(p.x for p in pts_all), max(p.y for p in pts_all), max(p.z for p in pts_all)))
        cx = 0.5 * (min_v.x + max_v.x)
        cy = 0.5 * (min_v.y + max_v.y)
        for r in roots:
            r.location.x -= cx
            r.location.y -= cy
            r.location.z -= min_v.z
        bpy.context.view_layer.update()

    for m in meshes:
        total_polys += len(m.data.polygons)
        sig = (len(m.data.vertices), len(m.data.polygons), tuple(round(v, 3) for v in m.dimensions))
        if sig in seen_sigs:
            duplicate_meshes.append(m.name)
        seen_sigs.add(sig)

        if not _has_deforming_rig(m):
            bm = bmesh.new()
            bm.from_mesh(m.data)
            degen = [f for f in bm.faces if f.calc_area() < 1e-7]
            if degen:
                bmesh.ops.delete(bm, geom=degen, context="FACES")
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            non_manifold_edges += sum(1 for e in bm.edges if not e.is_manifold)
            bm.to_mesh(m.data)
            bm.free()
            repaired_meshes += 1

        if generate_uvs and _ensure_mesh_uv_projection(m):
            added_uvs += 1

    lods_created = []
    if create_lods and not rigged:
        for m in meshes:
            if len(m.data.polygons) > 250 and "AtelierLOD" not in m.modifiers:
                dec = m.modifiers.new(name="AtelierLOD", type="DECIMATE")
                dec.ratio = 0.45
                lods_created.append(m.name)

    pts_final = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    fmin = Vector((min(p.x for p in pts_final), min(p.y for p in pts_final), min(p.z for p in pts_final)))
    fmax = Vector((max(p.x for p in pts_final), max(p.y for p in pts_final), max(p.z for p in pts_final)))
    fsize = fmax - fmin

    budget_ok = True
    if dna is not None:
        max_tris = int(dna.data["geometry_complexity"].get("target_max_tris_prop", 12000))
        budget_ok = total_polys <= max_tris * (6 if expected_height_m and expected_height_m > 3.5 else 2)

    return {
        "valid": total_polys > 0,
        "rigged_preserved": rigged,
        "poly_count": total_polys,
        "within_dna_budget": budget_ok,
        "repaired_meshes": repaired_meshes,
        "added_uvs": added_uvs,
        "non_manifold_edges": non_manifold_edges,
        "duplicate_meshes": duplicate_meshes,
        "dimensions": [round(fsize.x, 4), round(fsize.y, 4), round(fsize.z, 4)],
        "collision_bounds": {"min": [round(c, 4) for c in fmin], "max": [round(c, 4) for c in fmax]},
        "lods_added": lods_created,
    }


def harmonize_asset_artistically(objects, visual_dna, *, role="prop"):
    """Apply Visual-DNA-coherent surface smoothing and beveled edge softness on non-rigged meshes."""
    dna = resolve_visual_dna(visual_dna)
    g_cfg = dna.data.get("geometry_complexity", {})
    bevel_w = float(g_cfg.get("bevel_width_m", 0.015))
    softness = float(g_cfg.get("edge_softness", 0.5))
    meshes = [o for o in objects if o and o.type == "MESH"]

    max_tris = int(g_cfg.get("target_max_tris_building" if role in ("building", "architecture") else "target_max_tris_prop", 15000))
    total_polys = sum(len(m.data.polygons) for m in meshes)
    incompatible_reason = None
    if dna.realism_degree < 0.35 and total_polys > max_tris * 6:
        incompatible_reason = f"High-frequency photoreal mesh density ({total_polys} faces) exceeds {dna.style} complexity envelope."

    beveled = 0
    for m in meshes:
        if _has_deforming_rig(m):
            continue
        for poly in m.data.polygons:
            poly.use_smooth = softness >= 0.35
        if softness >= 0.45 and bevel_w > 0.004 and len(m.data.polygons) < 4000 and "AtelierDNABevel" not in m.modifiers:
            bev = m.modifiers.new(name="AtelierDNABevel", type="BEVEL")
            bev.width = bevel_w
            bev.segments = 1 if len(m.data.polygons) > 1000 else 2
            bev.limit_method = "ANGLE"
            bev.angle_limit = 0.61
            beveled += 1

    return {
        "style": dna.style,
        "total_polys": total_polys,
        "beveled_meshes": beveled,
        "artistically_compatible": incompatible_reason is None,
        "incompatible_reason": incompatible_reason,
    }


def harmonize_imported_asset(
    source_path,
    visual_dna,
    *,
    collection=None,
    expected_height_m=None,
    role="prop",
    quality="production",
):
    """Import an external model non-destructively and harmonize geometry, textures, and shaders to Visual DNA."""
    p = Path(source_path).resolve()
    dna = resolve_visual_dna(visual_dna)
    profile = dna.to_art_direction_profile()
    col = collection or bpy.context.scene.collection

    objs = load_objects(p)
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)

    geom_rep = standardize_asset_geometry(
        objs,
        dna,
        expected_height_m=expected_height_m,
        center_ground_pivot=True,
        generate_uvs=True,
        create_lods=(quality == "production"),
    )

    mat_reports = []
    uncertain_mats = []
    seen_mats = set()
    for o in objs:
        if o.type != "MESH":
            continue
        if not o.data.materials:
            from studio.pbr_library import get_permanent_pbr_material
            def_fam = {"vegetation": "foliage", "architecture": "stone", "character": "skin"}.get(role, "wood")
            def_mat = get_permanent_pbr_material(def_fam, profile=profile, mat_name=f"Harmonized_{o.name}_{dna.production_id}")
            o.data.materials.append(def_mat)
        for m in o.data.materials:
            if not m or m.name in seen_mats:
                continue
            seen_mats.add(m.name)
            snapshot_material_source(m)
            region = classify_material_region(m)
            if region["uncertain"]:
                uncertain_mats.append(m.name)

            # Harmonize linked texture images non-destructively into cached DNA derivatives
            orig_b = m.get("atelier_orig_base_img", "")
            img = bpy.data.images.get(orig_b) if orig_b else None
            if img and img.filepath:
                src_tex = Path(bpy.path.abspath(img.filepath))
                if src_tex.is_file():
                    h_tex = harmonize_texture_for_dna(src_tex, dna, map_kind="BaseColor")
                    h_img = bpy.data.images.load(h_tex["path"], check_existing=True)
                    h_img.colorspace_settings.name = "sRGB"
                    m["atelier_orig_base_img"] = h_img.name

            if not m.get("atelier_skip_stylize"):
                apply_material_profile(m, profile=profile, mat_class=region["material_class"], quality=quality)
            mat_reports.append({"material": m.name, **region})

    art_rep = harmonize_asset_artistically(objs, dna, role=role)
    return {
        "source": str(p),
        "objects": objs,
        "geometry": geom_rep,
        "artistic": art_rep,
        "materials": mat_reports,
        "uncertain_materials": uncertain_mats,
        "passed": geom_rep["valid"] and art_rep["artistically_compatible"],
    }
