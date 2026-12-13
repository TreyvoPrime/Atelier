"""Procedural Path & Road Engine: terrain grading, slope validation, bridge links, and navigable graph."""
from math import atan2, degrees

import bpy
import bmesh
import numpy as np

from studio.art_direction import resolve_profile
from studio.material_studio import create_material
from terrain.hydrology import _resample_polyline


ROAD_SURFACE_COLORS = {
    "footpath": (0.46, 0.36, 0.24, 1.0),
    "dirt_road": (0.48, 0.35, 0.21, 1.0),
    "paved_road": (0.42, 0.41, 0.40, 1.0),
    "trail": (0.40, 0.32, 0.22, 1.0),
    "boardwalk": (0.34, 0.22, 0.12, 1.0),
}


def apply_roads(heightfield, water_mask, spec, coords):
    """Grade terrain reversibly along road networks, detect water crossings, and build road masks."""
    roads_cfg = spec.data.get("roads", [])
    out = heightfield.copy()
    res_y, res_x = out.shape
    xs = np.linspace(-coords.width * 0.5, coords.width * 0.5, res_x)
    ys = np.linspace(-coords.length * 0.5, coords.length * 0.5, res_y)
    gx, gy = np.meshgrid(xs, ys)

    road_mask = np.zeros_like(out, dtype=np.float64)
    road_paths_3d = []
    bridge_links = []
    slope_warnings = []

    for idx, road in enumerate(roads_cfg):
        pts_raw = road.get("points", [])
        if len(pts_raw) < 2:
            continue
        pts = _resample_polyline(pts_raw, steps_per_segment=8)
        r_width = max(1.0, float(road.get("width", 3.6)))
        r_type = road.get("type", "dirt_road")
        max_slope = float(road.get("max_slope_deg", 16.0))
        shoulder = r_width * 0.9

        # Sample original elevations along centerline and smooth for comfortable grade
        raw_z = [coords.sample_height_and_normal(out, p[0], p[1])[0] for p in pts]
        smooth_z = list(raw_z)
        for _ in range(3):
            for k in range(1, len(smooth_z) - 1):
                smooth_z[k] = 0.25 * smooth_z[k - 1] + 0.5 * smooth_z[k] + 0.25 * smooth_z[k + 1]

        # Grade heightfield smoothly toward centerline elevation
        dist_sq = np.full_like(out, 1e9)
        target_z = np.copy(out)
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            za, zb = smooth_z[i], smooth_z[i + 1]
            vx, vy = bx - ax, by - ay
            len2 = max(1e-5, vx * vx + vy * vy)
            t = np.clip(((gx - ax) * vx + (gy - ay) * vy) / len2, 0.0, 1.0)
            px = ax + t * vx
            py = ay + t * vy
            d2 = (gx - px) ** 2 + (gy - py) ** 2
            closer = d2 < dist_sq
            dist_sq = np.where(closer, d2, dist_sq)
            target_z = np.where(closer, za + t * (zb - za), target_z)

        dist = np.sqrt(dist_sq)
        if road.get("grade_terrain", True):
            blend = np.clip(1.0 - np.maximum(0.0, dist - r_width * 0.5) / shoulder, 0.0, 1.0)
            blend = blend * blend * (3.0 - 2.0 * blend)
            # Do not overwrite submerged riverbeds where bridges cross
            above_water = (water_mask < 0.25).astype(np.float64)
            out = out * (1.0 - blend * above_water) + target_z * (blend * above_water)

        road_mask = np.maximum(road_mask, np.clip(1.0 - np.maximum(0.0, dist - r_width * 0.45) / 0.8, 0.0, 1.0))

        # Check slopes & water crossings for bridge links
        pts_3d = []
        for k, (px, py) in enumerate(pts):
            u, v = coords.local_to_grid(px, py)
            w_val = float(water_mask[int(round(v)), int(round(u))])
            hz = smooth_z[k] + (0.65 if w_val > 0.2 else 0.04)
            pts_3d.append((px, py, hz))
            if w_val > 0.25:
                bridge_links.append({"road_id": road.get("id", f"road_{idx}"), "position": [round(px, 2), round(py, 2), round(hz, 2)]})
            if k > 0:
                seg_d = max(1e-3, ((px - pts[k - 1][0]) ** 2 + (py - pts[k - 1][1]) ** 2) ** 0.5)
                seg_slp = degrees(atan2(abs(hz - pts_3d[k - 1][2]), seg_d))
                if seg_slp > max_slope and not road.get("override_slope"):
                    slope_warnings.append(f"Road '{road.get('id', idx)}' exceeds max_slope_deg ({seg_slp:.1f}° > {max_slope}°) near ({px:.1f}, {py:.1f}).")

        road_paths_3d.append({"id": road.get("id", f"road_{idx}"), "type": r_type, "width": r_width, "points": pts_3d})

    # Build semantic navigable road network graph
    nodes = []
    edges = []
    for rp in road_paths_3d:
        if not rp["points"]:
            continue
        n_start = {"id": f"{rp['id']}_start", "pos": [round(v, 3) for v in rp["points"][0]]}
        n_end = {"id": f"{rp['id']}_end", "pos": [round(v, 3) for v in rp["points"][-1]]}
        nodes.extend([n_start, n_end])
        edges.append({"road_id": rp["id"], "surface": rp["type"], "width": rp["width"], "from": n_start["id"], "to": n_end["id"], "waypoints": len(rp["points"])})

    return {
        "heightfield": out,
        "road_mask": road_mask,
        "roads": road_paths_3d,
        "bridge_links": bridge_links,
        "slope_warnings": slope_warnings,
        "network": {"nodes": nodes, "edges": edges},
    }


def build_road_meshes(roads_res, spec, collection, art_profile):
    """Create terrain-conforming 3D road ribbon meshes in Blender."""
    profile = resolve_profile(art_profile)
    created = []
    for rp in roads_res["roads"]:
        pts = rp["points"]
        if len(pts) < 2:
            continue
        col = ROAD_SURFACE_COLORS.get(rp["type"], ROAD_SURFACE_COLORS["dirt_road"])
        mat = create_material(f"Road_{rp['type']}", "road", col, profile)
        bm = bmesh.new()
        hw = rp["width"] * 0.5
        rows = []
        for i, (px, py, pz) in enumerate(pts):
            nxt = pts[min(len(pts) - 1, i + 1)]
            prv = pts[max(0, i - 1)]
            tx, ty = nxt[0] - prv[0], nxt[1] - prv[1]
            mag = max(1e-5, (tx * tx + ty * ty) ** 0.5)
            nx, ny = -ty / mag, tx / mag
            vl = bm.verts.new((px - nx * hw, py - ny * hw, pz))
            vr = bm.verts.new((px + nx * hw, py + ny * hw, pz))
            rows.append((vl, vr))
        for i in range(len(rows) - 1):
            bm.faces.new([rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"RoadMesh_{rp['id']}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(f"Road_{rp['id']}", mesh)
        collection.objects.link(obj)
        obj["atelier_road"] = rp["id"]
        created.append(obj)
    return created
