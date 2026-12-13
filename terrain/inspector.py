"""Terrain Quality Inspector (Geometry, Materials, Repetition, Grounding, Render Analysis, Performance)."""
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector
import numpy as np
from PIL import Image

from studio.inspector import inspect_stage


def verify_non_heightfield_mesh(obj):
    """Verify whether a mesh contains genuine 3D multi-Z-per-(x,y) geometry (caves/overhangs)."""
    if obj is None or obj.type != "MESH":
        return {"is_3d_non_heightfield": False, "multi_hit_columns": 0}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    min_x, max_x = min(p.x for p in pts), max(p.x for p in pts)
    min_y, max_y = min(p.y for p in pts), max(p.y for p in pts)
    min_z, max_z = min(p.z for p in pts), max(p.z for p in pts)
    bm.free()

    graph = bpy.context.evaluated_depsgraph_get()
    multi_hits = 0
    for fx in (0.25, 0.5, 0.75):
        for fy in (0.25, 0.5, 0.75):
            rx = min_x + (max_x - min_x) * fx
            ry = min_y + (max_y - min_y) * fy
            hits_z = []
            z_cur = max_z + 2.0
            for _ in range(6):
                ok, loc, _, _, hit_obj, _ = bpy.context.scene.ray_cast(graph, (rx, ry, z_cur), (0, 0, -1), distance=(max_z - min_z + 6.0))
                if not ok:
                    break
                if hit_obj == obj:
                    hits_z.append(loc.z)
                z_cur = loc.z - 0.05
            if len(hits_z) >= 2:
                multi_hits += 1

    return {"is_3d_non_heightfield": multi_hits > 0, "multi_hit_columns": multi_hits}


def inspect_ground_materials(scene):
    """Inspect ground, road, and terrain shaders for missing textures, normals, plastic gloss, and scale."""
    defects = []
    warnings = []
    ground_mats = []
    for obj in scene.objects:
        if obj.type != "MESH" or obj.get("atelier_vegetation") or obj.get("atelier_scatter_kind"):
            continue
        is_ground = bool(
            obj.get("atelier_terrain_tile")
            or obj.get("atelier_road")
            or obj.get("atelier_ground_surface")
            or any(tag in obj.name.lower() for tag in ("terrain", "ground", "road", "plaza", "floor", "bridge"))
        )
        if not is_ground:
            continue
        for m in obj.data.materials:
            if m and m not in ground_mats:
                ground_mats.append(m)

    for m in ground_mats:
        if m.get("atelier_ground_surface") == "water" or "water" in m.name.lower() or "puddle" in m.name.lower():
            continue
        if not m.use_nodes or not m.node_tree:
            defects.append({"check": "untextured_ground", "detail": f"Ground material '{m.name}' has no node tree."})
            continue
        nodes = m.node_tree.nodes
        tex_nodes = [n for n in nodes if n.type == "TEX_IMAGE"]
        if not tex_nodes:
            defects.append({"check": "missing_ground_textures", "detail": f"Ground material '{m.name}' has 0 image textures (flat/procedural only)."})
        norm_nodes = [n for n in nodes if n.type in ("NORMAL_MAP", "BUMP")]
        if not norm_nodes:
            warnings.append({"check": "missing_ground_normals", "detail": f"Ground material '{m.name}' lacks NormalMap/Bump perturbation."})

        wet_node = nodes.get("atelier_weather_wet")
        wet_val = float(wet_node.outputs[0].default_value) if wet_node else 0.0
        pbr = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        if pbr is not None:
            r_inp = pbr.inputs["Roughness"]
            if not r_inp.is_linked and float(r_inp.default_value) < 0.25 and wet_val < 0.2:
                defects.append({"check": "plastic_ground", "detail": f"Dry ground '{m.name}' has unlinked low roughness ({r_inp.default_value:.2f})."})
            s_inp = pbr.inputs.get("Specular IOR Level")
            if s_inp and not s_inp.is_linked and float(s_inp.default_value) > 0.65 and wet_val < 0.2:
                warnings.append({"check": "excessive_ground_shininess", "detail": f"Ground '{m.name}' has excessive specular ({s_inp.default_value:.2f})."})

        m_rep = m.get("atelier_meters_per_repeat")
        if m_rep is not None and (float(m_rep) < 0.30 or float(m_rep) > 12.0):
            warnings.append({"check": "incorrect_texture_scale", "detail": f"Ground '{m.name}' meters_per_repeat={m_rep} outside physical 0.3..12m band."})

    return {"materials_checked": len(ground_mats), "blocking_defects": defects, "warnings": warnings}


def inspect_rendered_ground_frame(image_path):
    """Analyze bottom ground band of a rendered frame for flat detail, excessive gloss, or repetition."""
    p = Path(image_path)
    if not p.is_file():
        return {"exists": False}
    with Image.open(p) as im:
        rgb = np.array(im.convert("RGB").resize((320, 180)), dtype=np.float32) / 255.0
    lower = rgb[int(rgb.shape[0] * 0.62):, :, :]
    luma = 0.2126 * lower[..., 0] + 0.7152 * lower[..., 1] + 0.0722 * lower[..., 2]
    gx = np.abs(np.diff(luma, axis=1)).mean()
    gy = np.abs(np.diff(luma, axis=0)).mean()
    grad = float(gx + gy)
    spec_glare = float(np.mean(luma > 0.92))

    # Horizontal & vertical repetition proxy across displaced halves of ground band
    half_w = luma.shape[1] // 3
    a = luma[:, :half_w] - luma[:, :half_w].mean()
    b = luma[:, half_w : 2 * half_w] - luma[:, half_w : 2 * half_w].mean()
    denom = float(np.sqrt(np.sum(a * a) * np.sum(b * b)))
    rep_corr = float(np.sum(a * b) / denom) if denom > 1e-6 else 0.0

    return {
        "file": p.name,
        "exists": True,
        "foreground_detail_grad": round(grad, 4),
        "glare_ratio": round(spec_glare, 4),
        "repetition_corr": round(rep_corr, 4),
    }


def inspect_terrain(
    scene,
    heightfield,
    coords,
    hydro_res,
    roads_res,
    terrain_collection,
    veg_collection=None,
    rendered_paths=(),
    generation_seconds=0.0,
    quality="preview",
    *,
    masks=None,
    scatter_collection=None,
    decals_collection=None,
    building_placements=(),
):
    """Run Geometry, Materials, Grounding, Consistency, Rendering, and Performance checks."""
    blocking_defects = []
    warnings = []

    if np.isnan(heightfield).any() or np.isinf(heightfield).any():
        blocking_defects.append({"check": "invalid_elevation_values", "detail": "Heightfield contains NaN or Inf values."})

    if masks and "splat_rgba" in masks:
        sp = masks["splat_rgba"]
        if np.isnan(sp).any() or float(np.abs(sp.sum(axis=-1) - 1.0).max()) > 0.05:
            blocking_defects.append({"check": "broken_material_transitions", "detail": "Terrain splat weights are unnormalized or NaN."})

    # 1. Geometry & Tile Seam Inspection
    tile_objs = [o for o in terrain_collection.objects if o.type == "MESH" and o.get("atelier_terrain_tile")]
    if not tile_objs:
        blocking_defects.append({"check": "missing_terrain", "detail": "No terrain tile meshes found."})

    total_verts = 0
    total_faces = 0
    for obj in tile_objs:
        mesh = obj.data
        total_verts += len(mesh.vertices)
        total_faces += len(mesh.polygons)
        if not mesh.materials or any(m is None for m in mesh.materials):
            blocking_defects.append({"check": "missing_materials", "detail": f"Tile {obj.name} has missing material."})
        bm = bmesh.new()
        bm.from_mesh(mesh)
        degen = sum(1 for f in bm.faces if f.calc_area() < 1e-6)
        bm.free()
        if degen:
            warnings.append({"check": "degenerate_faces", "detail": f"{obj.name} has {degen} degenerate face(s)."})

    # Tile boundary seam check between adjacent equal-LOD tiles
    seam_gaps = 0
    tile_map = {obj.get("atelier_terrain_tile"): obj for obj in tile_objs}
    for key, obj in tile_map.items():
        tx, ty = (int(x) for x in key.split(","))
        right = tile_map.get(f"{tx+1},{ty}")
        if right is not None and obj.get("atelier_tile_lod_step") == right.get("atelier_tile_lod_step"):
            max_x = max(v.co.x for v in obj.data.vertices)
            left_verts = {(round(v.co.y, 3)): v.co.z for v in obj.data.vertices if abs(v.co.x - max_x) < 1e-3}
            min_rx = min(v.co.x for v in right.data.vertices)
            for v in right.data.vertices:
                if abs(v.co.x - min_rx) < 1e-3:
                    lz = left_verts.get(round(v.co.y, 3))
                    if lz is not None and abs(lz - v.co.z) > 1e-3:
                        seam_gaps += 1
    if seam_gaps > 0:
        blocking_defects.append({"check": "tile_seam_gaps", "detail": f"Detected {seam_gaps} vertical seam mismatch(es) between adjacent tiles."})

    # 2. Ground Material Quality Inspection
    mat_audit = inspect_ground_materials(scene)
    blocking_defects.extend(mat_audit["blocking_defects"])
    warnings.extend(mat_audit["warnings"])

    # 3. Hydrology & Road Consistency + Elevation Check
    for issue in hydro_res.get("flow_issues", []):
        blocking_defects.append({"check": "hydrology_flow", "detail": issue})
    for rw in roads_res.get("slope_warnings", []):
        warnings.append({"check": "road_slope", "detail": rw})

    road_z_issues = 0
    for rp in roads_res.get("roads", ()):
        for px, py, pz in rp.get("points", ())[::4]:
            gz, _ = coords.sample_height_and_normal(heightfield, px, py)
            if pz < gz - 0.35:
                road_z_issues += 1
    if road_z_issues:
        warnings.append({"check": "road_terrain_intersection", "detail": f"{road_z_issues} road station(s) sunk beneath graded heightfield."})

    # 4. Vegetation, Scatter & Decal Consistency
    floating_veg = 0
    road_veg = 0
    veg_instances = 0
    road_mask = roads_res.get("road_mask")
    if veg_collection is not None:
        for obj in veg_collection.objects:
            if obj.get("atelier_vegetation"):
                veg_instances += 1
                lx, ly, lz = obj.location.x, obj.location.y, obj.location.z
                gh, _ = coords.sample_height_and_normal(heightfield, lx, ly)
                if abs(lz - gh) > 0.35:
                    floating_veg += 1
                if road_mask is not None:
                    u, v = coords.local_to_grid(lx, ly)
                    if float(road_mask[int(round(v)), int(round(u))]) > 0.25:
                        road_veg += 1
    if floating_veg:
        warnings.append({"check": "floating_vegetation", "detail": f"{floating_veg} vegetation anchor(s) sit >0.35m from terrain surface."})
    if road_veg:
        blocking_defects.append({"check": "vegetation_on_road", "detail": f"{road_veg} vegetation anchor(s) overlap graded roads."})

    scatter_count = 0
    if scatter_collection is not None:
        scatter_objs = [o for o in scatter_collection.objects if o.get("atelier_scatter_kind")]
        scatter_count = len(scatter_objs)
        area_ha = max(0.25, (coords.width * coords.length) / 10000.0)
        if scatter_count > int(3500 * area_ha):
            warnings.append({"check": "excessive_scatter", "detail": f"Scatter count {scatter_count} exceeds density ceiling for {area_ha:.2f} ha."})

    if decals_collection is not None:
        z_fight_decals = 0
        for obj in decals_collection.objects:
            if obj.get("atelier_ground_decal"):
                pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
                cx = sum(p.x for p in pts) / 8.0
                cy = sum(p.y for p in pts) / 8.0
                mean_z = sum(p.z for p in pts) / 8.0
                gh, _ = coords.sample_height_and_normal(heightfield, cx, cy)
                if mean_z < gh - 0.18:
                    z_fight_decals += 1
        if z_fight_decals:
            warnings.append({"check": "decal_ground_offset", "detail": f"{z_fight_decals} decal(s) dip beneath base heightfield."})

    # 5. Building & Character Grounding Checks
    floating_chars = 0
    for obj in scene.objects:
        if obj.get("role") == "production character":
            meshes = [o for o in scene.objects if o.parent == obj and o.type == "MESH"] or ([obj] if obj.type == "MESH" else [])
            if meshes:
                cmin_z = min((o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box)
                gh, _ = coords.sample_height_and_normal(heightfield, obj.location.x, obj.location.y)
                if cmin_z - gh > 0.45 or gh - cmin_z > 0.35:
                    floating_chars += 1
    if floating_chars:
        warnings.append({"check": "floating_characters", "detail": f"{floating_chars} character(s) sit outside +/-0.35..0.45m of terrain height."})

    floating_blds = 0
    for bld in building_placements or ():
        ox, oy = bld.get("origin", (0.0, 0.0))[:2]
        bw = float(bld.get("width", 6.0)) * 0.5
        bl = float(bld.get("length", 6.0)) * 0.5
        zs = [coords.sample_height_and_normal(heightfield, px, py)[0] for px in (ox - bw, ox + bw) for py in (oy - bl, oy + bl)]
        if max(zs) - min(zs) > 1.2 and not bld.get("level_pad", True):
            floating_blds += 1
    if floating_blds:
        warnings.append({"check": "floating_buildings", "detail": f"{floating_blds} un-leveled building footprint(s) span >1.2m slope without apron."})

    # 6. Rendering & Temporal Frame Analysis
    visual = inspect_stage(scene, rendered_paths, quality=quality) if rendered_paths else None
    if visual:
        blocking_defects.extend(visual["blocking_defects"])
        warnings.extend(visual["warnings"])

    render_ground_metrics = []
    prev_arr = None
    flicker_peaks = []
    for rpath in rendered_paths or ():
        gm = inspect_rendered_ground_frame(rpath)
        if gm.get("exists"):
            render_ground_metrics.append(gm)
            if gm["foreground_detail_grad"] < 0.008:
                warnings.append({"check": "flat_foreground", "detail": f"{gm['file']} has low foreground ground gradient ({gm['foreground_detail_grad']})."})
            if gm["glare_ratio"] > 0.14:
                warnings.append({"check": "excessive_ground_glare", "detail": f"{gm['file']} has high specular glare ratio in ground band ({gm['glare_ratio']})."})
            if gm["repetition_corr"] > 0.82:
                warnings.append({"check": "visible_repetition", "detail": f"{gm['file']} exhibits high horizontal repetition corr={gm['repetition_corr']}."})
            with Image.open(rpath) as im:
                cur_arr = np.array(im.convert("RGB").resize((160, 90)), dtype=np.float32) / 255.0
            if prev_arr is not None:
                flicker_peaks.append(float(np.abs(cur_arr[55:] - prev_arr[55:]).mean()))
            prev_arr = cur_arr
    if flicker_peaks and max(flicker_peaks) > 0.25:
        warnings.append({"check": "temporal_flickering", "detail": f"Large sequential ground delta detected (max={max(flicker_peaks):.3f})."})

    # 7. Performance Report
    res_y, res_x = heightfield.shape
    splat_est_bytes = res_x * res_y * 4 * 4
    return {
        "passed": len(blocking_defects) == 0,
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "ground_materials_checked": mat_audit["materials_checked"],
        "ground_renders": render_ground_metrics,
        "performance": {
            "measured": {
                "active_tiles": len(tile_objs),
                "terrain_vertices": total_verts,
                "terrain_faces": total_faces,
                "vegetation_instances": veg_instances,
                "scatter_instances": scatter_count,
                "generation_seconds": round(generation_seconds, 3),
            },
            "estimated": {
                "splatmap_vram_bytes": splat_est_bytes,
            },
        },
        "visual_inspection": visual,
    }


def repair_terrain(heightfield, coords, veg_collection=None, road_mask=None):
    """Safely snap floating vegetation to terrain height and remove road-overlapping vegetation."""
    repaired = 0
    removed = 0
    if veg_collection is not None:
        for obj in list(veg_collection.objects):
            if not obj.get("atelier_vegetation"):
                continue
            lx, ly = obj.location.x, obj.location.y
            if road_mask is not None:
                u, v = coords.local_to_grid(lx, ly)
                if float(road_mask[int(round(v)), int(round(u))]) > 0.25:
                    for ch in list(obj.children):
                        bpy.data.objects.remove(ch, do_unlink=True)
                    bpy.data.objects.remove(obj, do_unlink=True)
                    removed += 1
                    continue
            gh, _ = coords.sample_height_and_normal(heightfield, lx, ly)
            if abs(obj.location.z - gh) > 0.2:
                obj.location.z = gh - 0.05
                repaired += 1
    return {"repaired_floating": repaired, "removed_road_overlaps": removed}
