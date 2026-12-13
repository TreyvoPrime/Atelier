"""Intelligent 3D Road & Pathway Engine: smooth Catmull-Rom curves, 3D cross-sections, curbs, skirts, road-aligned UVs, and textured ground shaders."""
from math import atan2, degrees, radians

import bpy
import bmesh
from mathutils import Vector
import numpy as np

from studio.art_direction import resolve_profile
from terrain.materials import build_ground_material, resolve_surface_type


ROAD_STYLE_CONFIG = {
    "medieval_cobblestone": {
        "surface": "cobblestone",
        "curb_surface": "flagstone",
        "sidewalk_surface": "flagstone",
        "crown": 0.045,
        "rut_depth": 0.0,
        "curb_height": 0.13,
        "curb_width": 0.24,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.34,
        "shoulder_blend": 1.0,
        "scale_mult": 1.0,
    },
    "stone_sidewalk": {
        "surface": "flagstone",
        "curb_surface": "flagstone",
        "sidewalk_surface": "flagstone",
        "crown": 0.02,
        "rut_depth": 0.0,
        "curb_height": 0.14,
        "curb_width": 0.22,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.32,
        "shoulder_blend": 0.85,
        "scale_mult": 1.0,
    },
    "palace_road": {
        "surface": "marble_flooring",
        "curb_surface": "flagstone",
        "sidewalk_surface": "flagstone",
        "crown": 0.03,
        "rut_depth": 0.0,
        "curb_height": 0.14,
        "curb_width": 0.28,
        "sidewalk_width": 1.4,
        "skirt_drop": 0.36,
        "shoulder_blend": 0.9,
        "scale_mult": 1.15,
    },
    "rural_dirt": {
        "surface": "packed_dirt",
        "curb_surface": None,
        "sidewalk_surface": None,
        "crown": 0.015,
        "rut_depth": 0.065,
        "curb_height": 0.0,
        "curb_width": 0.0,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.26,
        "shoulder_blend": 1.25,
        "scale_mult": 1.0,
    },
    "village_pathway": {
        "surface": "packed_dirt",
        "curb_surface": None,
        "sidewalk_surface": None,
        "crown": 0.015,
        "rut_depth": 0.03,
        "curb_height": 0.0,
        "curb_width": 0.0,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.24,
        "shoulder_blend": 1.15,
        "scale_mult": 0.95,
    },
    "gravel_trail": {
        "surface": "gravel",
        "curb_surface": None,
        "sidewalk_surface": None,
        "crown": 0.025,
        "rut_depth": 0.02,
        "curb_height": 0.0,
        "curb_width": 0.0,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.25,
        "shoulder_blend": 1.1,
        "scale_mult": 0.9,
    },
    "forest_path": {
        "surface": "forest_floor",
        "curb_surface": None,
        "sidewalk_surface": None,
        "crown": 0.01,
        "rut_depth": 0.025,
        "curb_height": 0.0,
        "curb_width": 0.0,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.22,
        "shoulder_blend": 1.3,
        "scale_mult": 1.0,
    },
    "mountain_trail": {
        "surface": "rocky_terrain",
        "curb_surface": None,
        "sidewalk_surface": None,
        "crown": 0.01,
        "rut_depth": 0.02,
        "curb_height": 0.0,
        "curb_width": 0.0,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.28,
        "shoulder_blend": 1.2,
        "scale_mult": 0.9,
    },
    "boardwalk": {
        "surface": "wooden_flooring",
        "curb_surface": "wooden_flooring",
        "sidewalk_surface": None,
        "crown": 0.0,
        "rut_depth": 0.0,
        "curb_height": 0.09,
        "curb_width": 0.16,
        "sidewalk_width": 0.0,
        "skirt_drop": 0.42,
        "shoulder_blend": 0.75,
        "scale_mult": 0.9,
    },
}

_ROAD_TYPE_ALIASES = {
    "paved_road": "medieval_cobblestone",
    "cobblestone": "medieval_cobblestone",
    "cobble_street": "medieval_cobblestone",
    "dirt_road": "rural_dirt",
    "footpath": "village_pathway",
    "trail": "gravel_trail",
    "palace": "palace_road",
    "sidewalk": "stone_sidewalk",
}

ROAD_SURFACE_COLORS = {
    "footpath": (0.46, 0.36, 0.24, 1.0),
    "dirt_road": (0.48, 0.35, 0.21, 1.0),
    "paved_road": (0.42, 0.41, 0.40, 1.0),
    "trail": (0.40, 0.32, 0.22, 1.0),
    "boardwalk": (0.34, 0.22, 0.12, 1.0),
}


def resolve_road_style(road_type):
    low = str(road_type or "rural_dirt").strip().lower().replace(" ", "_").replace("-", "_")
    canonical = _ROAD_TYPE_ALIASES.get(low, low)
    if canonical not in ROAD_STYLE_CONFIG:
        canonical = "rural_dirt"
    return canonical, dict(ROAD_STYLE_CONFIG[canonical])


def catmull_rom_resample(points, samples_per_segment=8, max_step_m=2.2):
    """Interpolate a polyline smoothly with centripetal Catmull-Rom splines clamped by max segment step."""
    pts = [(float(p[0]), float(p[1])) for p in points]
    if len(pts) < 2:
        return pts
    if len(pts) == 2:
        ax, ay = pts[0]
        bx, by = pts[1]
        seg_len = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        n = max(2, int(samples_per_segment), int(seg_len / max(0.5, float(max_step_m))) + 1)
        return [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n + 1)]

    ext = [pts[0]] + pts + [pts[-1]]
    out = []
    n_seg = len(pts) - 1
    for i in range(n_seg):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        seg_len = ((p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2) ** 0.5
        steps = max(3, int(samples_per_segment), int(seg_len / max(0.5, float(max_step_m))) + 1)
    for i in range(n_seg):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for s in range(steps):
            t = s / steps
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2.0 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
            )
            out.append((x, y))
    out.append(pts[-1])
    return out


def apply_roads(heightfield, water_mask, spec, coords):
    """Grade terrain along smooth Catmull-Rom roads, detect water crossings, and build road metadata."""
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
        style_key, style_cfg = resolve_road_style(road.get("type", "dirt_road"))
        pts = catmull_rom_resample(pts_raw, samples_per_segment=int(road.get("samples_per_segment", 8)))
        r_width = max(1.0, float(road.get("width", 3.6)))
        max_slope = float(road.get("max_slope_deg", 16.0))
        shoulder = r_width * style_cfg["shoulder_blend"]

        # Sample elevations along centerline and smooth for comfortable grade
        raw_z = [coords.sample_height_and_normal(out, p[0], p[1])[0] for p in pts]
        smooth_z = list(raw_z)
        for _ in range(4):
            for k in range(1, len(smooth_z) - 1):
                smooth_z[k] = 0.25 * smooth_z[k - 1] + 0.5 * smooth_z[k] + 0.25 * smooth_z[k + 1]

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
            blend = np.clip(1.0 - np.maximum(0.0, dist - r_width * 0.52) / max(0.4, shoulder), 0.0, 1.0)
            blend = blend * blend * (3.0 - 2.0 * blend)
            above_water = (water_mask < 0.25).astype(np.float64)
            out = out * (1.0 - blend * above_water) + target_z * (blend * above_water)

        road_mask = np.maximum(road_mask, np.clip(1.0 - np.maximum(0.0, dist - r_width * 0.48) / 0.85, 0.0, 1.0))

        # Arc length + elevation + water crossing checks
        pts_3d = []
        arc = [0.0]
        for k, (px, py) in enumerate(pts):
            u, v = coords.local_to_grid(px, py)
            w_val = float(water_mask[int(round(v)), int(round(u))])
            deck_lift = 0.085 if style_cfg["curb_height"] > 0.0 else 0.045
            hz = smooth_z[k] + (0.68 if w_val > 0.2 else deck_lift)
            pts_3d.append((px, py, hz))
            if w_val > 0.25:
                bridge_links.append({"road_id": road.get("id", f"road_{idx}"), "position": [round(px, 2), round(py, 2), round(hz, 2)]})
            if k > 0:
                seg_d = max(1e-3, ((px - pts[k - 1][0]) ** 2 + (py - pts[k - 1][1]) ** 2) ** 0.5)
                arc.append(arc[-1] + seg_d)
                seg_slp = degrees(atan2(abs(hz - pts_3d[k - 1][2]), seg_d))
                if seg_slp > max_slope and not road.get("override_slope"):
                    slope_warnings.append(f"Road '{road.get('id', idx)}' exceeds max_slope_deg ({seg_slp:.1f}° > {max_slope}°) near ({px:.1f}, {py:.1f}).")

        road_paths_3d.append({
            "id": road.get("id", f"road_{idx}"),
            "type": road.get("type", style_key),
            "style": style_key,
            "surface": resolve_surface_type(road.get("surface", style_cfg["surface"])),
            "curb_surface": style_cfg["curb_surface"],
            "sidewalk_surface": style_cfg["sidewalk_surface"],
            "width": r_width,
            "crown": float(road.get("crown", style_cfg["crown"])),
            "rut_depth": float(road.get("rut_depth", style_cfg["rut_depth"])),
            "curb_height": float(road.get("curb_height", style_cfg["curb_height"])),
            "curb_width": float(road.get("curb_width", style_cfg["curb_width"])),
            "sidewalk_width": float(road.get("sidewalk_width", style_cfg["sidewalk_width"])),
            "skirt_drop": float(road.get("skirt_drop", style_cfg["skirt_drop"])),
            "scale_mult": float(road.get("scale_mult", style_cfg["scale_mult"])),
            "points": pts_3d,
            "arc_lengths": arc,
        })

    nodes = []
    edges = []
    for rp in road_paths_3d:
        if not rp["points"]:
            continue
        n_start = {"id": f"{rp['id']}_start", "pos": [round(v, 3) for v in rp["points"][0]]}
        n_end = {"id": f"{rp['id']}_end", "pos": [round(v, 3) for v in rp["points"][-1]]}
        nodes.extend([n_start, n_end])
        edges.append({"road_id": rp["id"], "surface": rp["surface"], "width": rp["width"], "from": n_start["id"], "to": n_end["id"], "waypoints": len(rp["points"])})

    return {
        "heightfield": out,
        "road_mask": road_mask,
        "roads": road_paths_3d,
        "bridge_links": bridge_links,
        "slope_warnings": slope_warnings,
        "network": {"nodes": nodes, "edges": edges},
    }


def _cross_section_profile(rp):
    """Build multi-station lateral profile [(offset_x, offset_z, slot_idx), ...] for a 3D road."""
    hw = rp["width"] * 0.5
    crown = rp["crown"]
    rut = rp["rut_depth"]
    curb_h = rp["curb_height"]
    curb_w = rp["curb_width"] if curb_h > 0.0 else 0.0
    sw_w = rp["sidewalk_width"] if curb_h > 0.0 else 0.0
    drop = rp["skirt_drop"]

    pts = []
    # Left buried skirt
    outer_l = hw + curb_w + sw_w
    pts.append((-outer_l - 0.18, -drop, 1 if curb_h > 0 else 0))
    if sw_w > 0.0:
        pts.append((-hw - curb_w - sw_w, curb_h, 2))
        pts.append((-hw - curb_w, curb_h, 2))
    if curb_h > 0.0 and curb_w > 0.0:
        pts.append((-hw - curb_w, curb_h, 1))
        pts.append((-hw - 0.04, curb_h, 1))
        pts.append((-hw, 0.0, 0))
    else:
        pts.append((-hw, -0.02, 0))

    # Carriageway cross-section (ruts on dirt tracks, crowned stones on paved streets)
    if rut > 0.0:
        pts.extend([
            (-hw * 0.65, -rut, 0),
            (-hw * 0.35, -rut, 0),
            (0.0, crown, 0),
            (hw * 0.35, -rut, 0),
            (hw * 0.65, -rut, 0),
        ])
    else:
        pts.extend([
            (-hw * 0.5, crown * 0.65, 0),
            (0.0, crown, 0),
            (hw * 0.5, crown * 0.65, 0),
        ])

    if curb_h > 0.0 and curb_w > 0.0:
        pts.append((hw, 0.0, 0))
        pts.append((hw + 0.04, curb_h, 1))
        pts.append((hw + curb_w, curb_h, 1))
    else:
        pts.append((hw, -0.02, 0))

    if sw_w > 0.0:
        pts.append((hw + curb_w, curb_h, 2))
        pts.append((hw + curb_w + sw_w, curb_h, 2))
    pts.append((outer_l + 0.18, -drop, 1 if curb_h > 0 else 0))
    return pts


def build_road_meshes(roads_res, spec, collection, art_profile, *, quality="production"):
    """Create 3D cambered, curbed, skirted road meshes with road-following metric UVs and real textures."""
    profile = resolve_profile(art_profile)
    weather_cfg = spec.data.get("weather", {})
    created = []
    mat_cache = {}

    def _get_road_mat(surf_name, suffix, scale_mult=1.0):
        key = (surf_name, profile["id"], quality, round(scale_mult, 2))
        if key not in mat_cache:
            mat_cache[key] = build_ground_material(
                surf_name,
                profile=profile,
                quality=quality,
                weather=weather_cfg,
                mat_name=f"Road_{suffix}_{surf_name}_{profile['id']}",
                use_uv=True,
                scale_mult=scale_mult,
            )
        return mat_cache[key]

    for rp in roads_res.get("roads", ()):
        pts = rp["points"]
        arcs = rp.get("arc_lengths") or [float(i) for i in range(len(pts))]
        if len(pts) < 2:
            continue

        section = _cross_section_profile(rp)
        main_mat = _get_road_mat(rp["surface"], rp["id"], rp.get("scale_mult", 1.0))
        mats = [main_mat]
        curb_idx = 0
        sw_idx = 0
        if rp.get("curb_surface"):
            curb_idx = len(mats)
            mats.append(_get_road_mat(rp["curb_surface"], f"{rp['id']}_curb", 1.15))
        if rp.get("sidewalk_surface") and rp.get("sidewalk_width", 0.0) > 0.0:
            sw_idx = len(mats)
            mats.append(_get_road_mat(rp["sidewalk_surface"], f"{rp['id']}_sidewalk", 1.0))

        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        rows = []

        def _near_other_road(wx, wy):
            for o_idx, other in enumerate(roads_res.get("roads", ())):
                if other["id"] == rp["id"]:
                    continue
                opts = other["points"]
                hw_other = other["width"] * 0.58 + 0.45
                for j in range(len(opts) - 1):
                    ax, ay, az = opts[j][0], opts[j][1], opts[j][2]
                    bx, by, bz = opts[j + 1][0], opts[j + 1][1], opts[j + 1][2]
                    vx, vy = bx - ax, by - ay
                    len2 = max(1e-5, vx * vx + vy * vy)
                    t = max(0.0, min(1.0, ((wx - ax) * vx + (wy - ay) * vy) / len2))
                    if ((wx - (ax + t * vx)) ** 2 + (wy - (ay + t * vy)) ** 2) ** 0.5 <= hw_other:
                        return True, az + t * (bz - az), (other["width"] > rp["width"] or o_idx < rp_idx)
            return False, None, False

        rp_idx = roads_res.get("roads", ()).index(rp)
        for i, (px, py, pz) in enumerate(pts):
            nxt = pts[min(len(pts) - 1, i + 1)]
            prv = pts[max(0, i - 1)]
            tx, ty = nxt[0] - prv[0], nxt[1] - prv[1]
            mag = max(1e-5, (tx * tx + ty * ty) ** 0.5)
            nx, ny = -ty / mag, tx / mag
            s_m = arcs[i]
            in_junction, other_z, yield_to_other = _near_other_road(px, py)
            row_verts = []
            for lat_x, off_z, slot_kind in section:
                if in_junction:
                    adj_off = min(off_z, rp["crown"] * 0.35) if (slot_kind > 0 and off_z > 0.0) else off_z
                    base_z = (other_z - 0.015) if (yield_to_other and other_z is not None and off_z >= -0.05) else pz
                else:
                    adj_off = off_z
                    base_z = pz
                v = bm.verts.new((px + nx * lat_x, py + ny * lat_x, base_z + adj_off))
                row_verts.append((v, lat_x, s_m, 0 if (in_junction and slot_kind == 1) else slot_kind))
            rows.append(row_verts)

        for r in range(len(rows) - 1):
            for c in range(len(section) - 1):
                v00, u00, s00, sk0 = rows[r][c]
                v10, u10, s10, _ = rows[r + 1][c]
                v11, u11, s11, sk1 = rows[r + 1][c + 1]
                v01, u01, s01, _ = rows[r][c + 1]
                f = bm.faces.new([v00, v10, v11, v01])
                f.smooth = True
                slot_kind = max(sk0, sk1)
                if slot_kind == 2 and sw_idx > 0:
                    f.material_index = sw_idx
                elif slot_kind == 1 and curb_idx > 0:
                    f.material_index = curb_idx
                else:
                    f.material_index = 0
                for loop, uv in zip(f.loops, ((u00, s00), (u10, s10), (u11, s11), (u01, s01))):
                    loop[uv_layer].uv = uv

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"RoadMesh_{rp['id']}")
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)

        obj = bpy.data.objects.new(f"Road_{rp['id']}", mesh)
        collection.objects.link(obj)
        obj["atelier_road"] = rp["id"]
        obj["atelier_ground_surface"] = rp["surface"]
        obj["atelier_road_style"] = rp.get("style", rp["type"])
        created.append(obj)

    return created
