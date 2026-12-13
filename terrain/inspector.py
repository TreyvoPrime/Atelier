"""Terrain Quality Inspector (Geometry, Landscape Consistency, Rendering, Performance) & Safe Repairs."""
import bpy
import bmesh
from mathutils import Vector
import numpy as np

from studio.inspector import inspect_stage


def verify_non_heightfield_mesh(obj):
    """Verify whether a mesh contains genuine 3D multi-Z-per-(x,y) geometry (caves/overhangs)."""
    if obj is None or obj.type != "MESH":
        return {"is_3d_non_heightfield": False, "multi_hit_columns": 0}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    # Cast vertical rays at sample XY coordinates across mesh bounds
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
):
    """Run Geometry, Landscape Consistency, Rendering, and Performance checks."""
    blocking_defects = []
    warnings = []

    if np.isnan(heightfield).any() or np.isinf(heightfield).any():
        blocking_defects.append({"check": "invalid_elevation_values", "detail": "Heightfield contains NaN or Inf values."})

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

    # 2. Hydrology & Road Consistency
    for issue in hydro_res.get("flow_issues", []):
        blocking_defects.append({"check": "hydrology_flow", "detail": issue})
    for rw in roads_res.get("slope_warnings", []):
        warnings.append({"check": "road_slope", "detail": rw})

    # 3. Vegetation Consistency (floating or inside roads)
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

    # 4. Rendering inspection
    visual = inspect_stage(scene, rendered_paths, quality=quality) if rendered_paths else None
    if visual:
        for bd in visual["blocking_defects"]:
            blocking_defects.append(bd)
        for vw in visual["warnings"]:
            warnings.append(vw)

    # 5. Performance Report (explicitly separating measured vs estimated)
    res_y, res_x = heightfield.shape
    splat_est_bytes = res_x * res_y * 4 * 4
    return {
        "passed": len(blocking_defects) == 0,
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "performance": {
            "measured": {
                "active_tiles": len(tile_objs),
                "terrain_vertices": total_verts,
                "terrain_faces": total_faces,
                "vegetation_instances": veg_instances,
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
