"""Hydrology Engine: rivers, lakes, waterfalls, coastlines, carving, and flow validation."""
from math import atan2, cos, pi, sin

import bpy
import bmesh
import numpy as np

from studio.art_direction import resolve_profile
from studio.material_studio import create_material


def _resample_polyline(points, steps_per_segment=6):
    if len(points) < 2:
        return [tuple(p) for p in points]
    pts = []
    for i in range(len(points) - 1):
        p0, p1 = points[i], points[i + 1]
        for s in range(steps_per_segment):
            t = s / steps_per_segment
            pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    pts.append(tuple(points[-1]))
    return pts


def _apply_meander(points, amplitude=2.5, seed=42):
    if len(points) < 3 or amplitude <= 0.0:
        return points
    out = [points[0]]
    n = len(points)
    for i in range(1, n - 1):
        px, py = points[i]
        tx = points[i + 1][0] - points[i - 1][0]
        ty = points[i + 1][1] - points[i - 1][1]
        mag = max(1e-5, (tx * tx + ty * ty) ** 0.5)
        nx, ny = -ty / mag, tx / mag
        wave = sin(i * 0.45 + seed * 0.13) * sin(pi * i / (n - 1)) * amplitude
        out.append((px + nx * wave, py + ny * wave))
    out.append(points[-1])
    return out


def trace_drainage_path(heightfield, coords, source_xy, target_xy=None, max_steps=64):
    """Trace a downslope river path from source_xy (optionally steered toward target_xy)."""
    pts = [tuple(source_xy)]
    cx, cy = float(source_xy[0]), float(source_xy[1])
    step_dist = max(1.5, min(coords.width, coords.length) / 36.0)
    hw, hl = coords.width * 0.48, coords.length * 0.48

    for _ in range(max_steps):
        if target_xy is not None:
            dx_t, dy_t = target_xy[0] - cx, target_xy[1] - cy
            dist_t = (dx_t * dx_t + dy_t * dy_t) ** 0.5
            if dist_t < step_dist * 1.2:
                pts.append(tuple(target_xy))
                break
        _, n = coords.sample_height_and_normal(heightfield, cx, cy)
        # Downslope horizontal gradient = (nx, ny) since normal points away from slope
        gx, gy = n[0], n[1]
        if target_xy is not None:
            tx, ty = target_xy[0] - cx, target_xy[1] - cy
            tmag = max(1e-5, (tx * tx + ty * ty) ** 0.5)
            gx = gx * 0.45 + (tx / tmag) * 0.55
            gy = gy * 0.45 + (ty / tmag) * 0.55
        gmag = (gx * gx + gy * gy) ** 0.5
        if gmag < 1e-4:
            break
        cx += (gx / gmag) * step_dist
        cy += (gy / gmag) * step_dist
        pts.append((float(cx), float(cy)))
        if abs(cx) > hw or abs(cy) > hl:
            break
    return pts


def apply_hydrology(heightfield, spec, coords):
    """Carve rivers & lakes into heightfield, build water/shoreline masks, and validate flow."""
    hydro = spec.data.get("hydrology", {})
    out = heightfield.copy()
    res_y, res_x = out.shape
    xs = np.linspace(-coords.width * 0.5, coords.width * 0.5, res_x)
    ys = np.linspace(-coords.length * 0.5, coords.length * 0.5, res_y)
    gx, gy = np.meshgrid(xs, ys)

    water_mask = np.zeros_like(out, dtype=np.float64)
    shore_mask = np.zeros_like(out, dtype=np.float64)
    river_paths_3d = []
    waterfalls_meta = []
    flow_issues = []

    physical_check = bool(hydro.get("physical_flow_check", True))

    # 1. Rivers
    for r_idx, river in enumerate(hydro.get("rivers", [])):
        if "points" in river and len(river["points"]) >= 2:
            raw_pts = _resample_polyline(river["points"], steps_per_segment=6)
        elif "source" in river:
            raw_pts = trace_drainage_path(out, coords, river["source"], river.get("destination"))
        else:
            continue

        pts = _apply_meander(raw_pts, amplitude=float(river.get("meander", 2.0)), seed=spec.data["identity"]["seed"] + r_idx)
        r_width = max(1.0, float(river.get("width", 4.0)))
        r_depth = max(0.3, float(river.get("depth", 1.4)))
        bank_w = r_width * float(river.get("bank_slope", 1.8))

        # Compute min distance and closest river-bed target elevation from each cell to polyline
        raw_bed = [coords.sample_height_and_normal(out, px, py)[0] for px, py in pts]
        mono_bed = []
        if raw_bed:
            cur_b = raw_bed[0] - r_depth
            for idx_b, bz in enumerate(raw_bed):
                if not river.get("fantasy_override"):
                    if bz - r_depth > cur_b + r_depth * 2.5 and not river.get("carve_gorge"):
                        flow_issues.append(
                            f"River '{river.get('id', r_idx)}' encounters uphill terrain (+{(bz - r_depth) - cur_b:.2f}m > carve limit) near ({pts[idx_b][0]:.1f}, {pts[idx_b][1]:.1f})."
                        )
                    cur_b = min(cur_b, bz - r_depth)
                else:
                    cur_b = bz - r_depth
                mono_bed.append(cur_b)

        dist_sq = np.full_like(out, 1e9)
        target_bed_z = np.copy(out)
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            za, zb = mono_bed[i], mono_bed[i + 1]
            vx, vy = bx - ax, by - ay
            len2 = max(1e-5, vx * vx + vy * vy)
            t = np.clip(((gx - ax) * vx + (gy - ay) * vy) / len2, 0.0, 1.0)
            px = ax + t * vx
            py = ay + t * vy
            d2 = (gx - px) ** 2 + (gy - py) ** 2
            closer = d2 < dist_sq
            dist_sq = np.where(closer, d2, dist_sq)
            target_bed_z = np.where(closer, za + t * (zb - za), target_bed_z)
        dist = np.sqrt(dist_sq)

        # Carve smooth riverbed down to monotonically descending bed target
        carve_t = np.clip(1.0 - dist / (r_width * 0.5 + bank_w), 0.0, 1.0)
        carve_t = carve_t * carve_t * (3.0 - 2.0 * carve_t)
        out = np.minimum(out, out * (1.0 - carve_t) + target_bed_z * carve_t)

        water_mask = np.maximum(water_mask, np.clip(1.0 - dist / (r_width * 0.5), 0.0, 1.0))
        shore_zone = (dist >= r_width * 0.4) & (dist <= r_width * 0.5 + bank_w)
        shore_mask = np.maximum(shore_mask, shore_zone.astype(np.float64))

        # Sample river elevations & check uphill flow / waterfalls
        path_3d = []
        elevs = []
        for px, py in pts:
            h_s, _ = coords.sample_height_and_normal(out, px, py)
            elevs.append(h_s)
        # Enforce monotonically non-increasing water surface unless fantasy_override
        water_elevs = []
        running_min = elevs[0] + r_depth * 0.45 if elevs else 0.0
        for idx_p, (px, py) in enumerate(pts):
            e_surf = elevs[idx_p] + r_depth * 0.45
            if not river.get("fantasy_override") and e_surf > running_min + 0.35:
                flow_issues.append(f"River '{river.get('id', r_idx)}' rises uphill (+{e_surf - running_min:.2f}m) near ({px:.1f}, {py:.1f}).")
            running_min = min(running_min, e_surf) if not river.get("fantasy_override") else e_surf
            water_elevs.append(running_min)
            path_3d.append((px, py, running_min))
            if idx_p > 0:
                drop = water_elevs[idx_p - 1] - water_elevs[idx_p]
                seg_d = ((pts[idx_p][0] - pts[idx_p - 1][0]) ** 2 + (pts[idx_p][1] - pts[idx_p - 1][1]) ** 2) ** 0.5
                if drop > 2.4 and seg_d < 8.0:
                    waterfalls_meta.append({
                        "top": [pts[idx_p - 1][0], pts[idx_p - 1][1], water_elevs[idx_p - 1]],
                        "bottom": [px, py, water_elevs[idx_p]],
                        "width": r_width * 0.85,
                    })

        river_paths_3d.append({"id": river.get("id", f"river_{r_idx}"), "width": r_width, "points": path_3d})

    # 2. Lakes & Basins
    lakes_meta = []
    for l_idx, lake in enumerate(hydro.get("lakes", [])):
        cx, cy = float(lake.get("center_x", 0.0)), float(lake.get("center_y", 0.0))
        rad = max(3.0, float(lake.get("radius", 12.0)))
        w_lvl = float(lake.get("water_level", 0.0))
        depth = max(0.5, float(lake.get("depth", 2.5)))

        dist = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2)
        if lake.get("carve_basin", True):
            t = np.clip(1.0 - dist / (rad * 1.25), 0.0, 1.0)
            t = t * t * (3.0 - 2.0 * t)
            target_bed = w_lvl - depth * t
            # Carve basin where terrain is below rim or within lake radius
            out = np.where(dist <= rad * 1.25, np.minimum(out, target_bed * t + out * (1.0 - t)), out)

        in_lake = (out < w_lvl) & (dist <= rad * 1.35)
        water_mask = np.maximum(water_mask, in_lake.astype(np.float64))
        shore_ring = (dist >= rad * 0.85) & (dist <= rad * 1.35)
        shore_mask = np.maximum(shore_mask, shore_ring.astype(np.float64))

        # Check if lake visibly floats above rim perimeter
        rim_pts = dist >= rad * 1.2
        rim_min = float(out[rim_pts].min()) if np.any(rim_pts) else w_lvl
        if physical_check and not lake.get("fantasy_override") and w_lvl > rim_min + 0.6 and not lake.get("carve_basin", True):
            flow_issues.append(f"Lake '{lake.get('id', l_idx)}' water level ({w_lvl:.2f}m) floats above surrounding rim ({rim_min:.2f}m).")

        lakes_meta.append({"id": lake.get("id", f"lake_{l_idx}"), "center": (cx, cy), "radius": rad * 1.05, "water_level": w_lvl})

    # 3. Coastline / Ocean Plane
    coast = hydro.get("coastline")
    if coast:
        sea_lvl = float(coast.get("sea_level", 0.0))
        underwater = out < sea_lvl
        water_mask = np.maximum(water_mask, underwater.astype(np.float64))
        beach = (out >= sea_lvl - 0.5) & (out <= sea_lvl + 1.6)
        shore_mask = np.maximum(shore_mask, beach.astype(np.float64))
        lakes_meta.append({"id": "coastline_ocean", "center": (0.0, 0.0), "radius": max(coords.width, coords.length) * 0.5, "water_level": sea_lvl, "is_ocean": True})

    # Explicit waterfalls
    for wf in hydro.get("waterfalls", []):
        waterfalls_meta.append(wf)

    return {
        "heightfield": out,
        "water_mask": water_mask,
        "shore_mask": shore_mask,
        "rivers": river_paths_3d,
        "lakes": lakes_meta,
        "waterfalls": waterfalls_meta,
        "flow_valid": len(flow_issues) == 0,
        "flow_issues": flow_issues,
    }


def build_water_meshes(hydro_res, spec, collection, art_profile):
    """Create Blender river ribbons, lake planes, waterfall sheets, and mist anchors."""
    profile = resolve_profile(art_profile)
    water_mat = create_material("TerrainForge_Water", "water", (0.12, 0.36, 0.46, 1.0), profile)
    foam_mat = create_material("TerrainForge_WaterFoam", "emissive", (0.78, 0.88, 0.94, 1.0), profile, overrides={"emission": 0.45})
    created = []

    for r_info in hydro_res["rivers"]:
        pts = r_info["points"]
        if len(pts) < 2:
            continue
        bm = bmesh.new()
        hw = r_info["width"] * 0.55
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
        mesh = bpy.data.meshes.new(f"Water_{r_info['id']}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(water_mat)
        obj = bpy.data.objects.new(f"Water_{r_info['id']}", mesh)
        collection.objects.link(obj)
        obj["atelier_water_role"] = "river"
        created.append(obj)

    for lake in hydro_res["lakes"]:
        bm = bmesh.new()
        if lake.get("is_ocean"):
            bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=lake["radius"])
        else:
            bmesh.ops.create_circle(bm, cap_ends=True, radius=lake["radius"], segments=28)
        mesh = bpy.data.meshes.new(f"Water_{lake['id']}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(water_mat)
        obj = bpy.data.objects.new(f"Water_{lake['id']}", mesh)
        collection.objects.link(obj)
        obj.location = (lake["center"][0], lake["center"][1], lake["water_level"])
        obj["atelier_water_role"] = "lake"
        created.append(obj)

    for idx, wf in enumerate(hydro_res["waterfalls"]):
        top, bot = wf["top"], wf["bottom"]
        w = float(wf.get("width", 3.0)) * 0.5
        tx, ty = bot[0] - top[0], bot[1] - top[1]
        mag = max(1e-5, (tx * tx + ty * ty) ** 0.5)
        nx, ny = -ty / mag, tx / mag
        bm = bmesh.new()
        v0 = bm.verts.new((top[0] - nx * w, top[1] - ny * w, top[2]))
        v1 = bm.verts.new((top[0] + nx * w, top[1] + ny * w, top[2]))
        v2 = bm.verts.new((bot[0] + nx * w, bot[1] + ny * w, bot[2]))
        v3 = bm.verts.new((bot[0] - nx * w, bot[1] - ny * w, bot[2]))
        bm.faces.new([v0, v1, v2, v3])
        mesh = bpy.data.meshes.new(f"Waterfall_{idx:02d}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(foam_mat)
        obj = bpy.data.objects.new(f"Waterfall_{idx:02d}", mesh)
        collection.objects.link(obj)
        obj["atelier_water_role"] = "waterfall"
        created.append(obj)

    return created
