"""Procedural Blender bmesh structural and detailing builders for Architecture Forge."""
from math import atan2, cos, pi, radians, sin, tan

import bpy
import bmesh
from mathutils import Vector

from forge.geometry_2d import (
    ensure_ccw,
    polygon_area,
    polygon_offset,
    solve_wavefront_hip_roof,
    triangulate_polygon_2d,
)


def _assign_box_uvs(bm, scale=0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                uv = (co.y * scale, co.z * scale)
            else:
                uv = (co.x * scale, co.z * scale)
            loop[uv_layer].uv = uv


def _finalize_bmesh(bm, name, collection, mat_list, location=(0, 0, 0), rotation_z=0.0, smooth=False, role="component"):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _assign_box_uvs(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for mat in mat_list:
        if mat is not None:
            mesh.materials.append(mat)
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler.z = rotation_z
    obj["atelier_forge_role"] = role
    return obj


def _create_box_part(bm, center, size, mat_index=0):
    cx, cy, cz = center
    sx, sy, sz = max(0.01, size[0]), max(0.01, size[1]), max(0.01, size[2])
    verts = []
    for dz in (-0.5 * sz, 0.5 * sz):
        for dy in (-0.5 * sy, 0.5 * sy):
            for dx in (-0.5 * sx, 0.5 * sx):
                verts.append(bm.verts.new((cx + dx, cy + dy, cz + dz)))
    faces_idx = [
        (0, 2, 3, 1),
        (4, 5, 7, 6),
        (0, 1, 5, 4),
        (2, 6, 7, 3),
        (0, 4, 6, 2),
        (1, 3, 7, 5),
    ]
    for fidx in faces_idx:
        f = bm.faces.new([verts[i] for i in fidx])
        f.material_index = mat_index


def _create_polygon_prism(pts_2d, z_bottom, z_top, name, collection, mat, inner_hole=None, role="slab"):
    bm = bmesh.new()
    if inner_hole is None:
        bot = [bm.verts.new((x, y, z_bottom)) for x, y in pts_2d]
        top = [bm.verts.new((x, y, z_top)) for x, y in pts_2d]
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
        n = len(pts_2d)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([bot[i], bot[j], top[j], top[i]])
    else:
        # Build ring between outer and inner_hole (4-edge courtyard ring)
        n = len(pts_2d)
        m = len(inner_hole)
        if n == 4 and m == 4:
            # Split courtyard perimeter into 4 clean rectangular bars
            ox0, oy0 = min(p[0] for p in pts_2d), min(p[1] for p in pts_2d)
            ox1, oy1 = max(p[0] for p in pts_2d), max(p[1] for p in pts_2d)
            ix0, iy0 = min(p[0] for p in inner_hole), min(p[1] for p in inner_hole)
            ix1, iy1 = max(p[0] for p in inner_hole), max(p[1] for p in inner_hole)
            cz = (z_bottom + z_top) * 0.5
            h = z_top - z_bottom
            _create_box_part(bm, ((ox0 + ox1) * 0.5, (oy0 + iy0) * 0.5, cz), (ox1 - ox0, iy0 - oy0, h))
            _create_box_part(bm, ((ox0 + ox1) * 0.5, (iy1 + oy1) * 0.5, cz), (ox1 - ox0, oy1 - iy1, h))
            _create_box_part(bm, ((ox0 + ix0) * 0.5, (iy0 + iy1) * 0.5, cz), (ix0 - ox0, iy1 - iy0, h))
            _create_box_part(bm, ((ix1 + ox1) * 0.5, (iy0 + iy1) * 0.5, cz), (ox1 - ix1, iy1 - iy0, h))
        else:
            bot = [bm.verts.new((x, y, z_bottom)) for x, y in pts_2d]
            top = [bm.verts.new((x, y, z_top)) for x, y in pts_2d]
            bm.faces.new(list(reversed(bot)))
            bm.faces.new(top)
    return _finalize_bmesh(bm, name, collection, [mat], role=role)


def build_foundation(spec, footprint, materials, collection, terrain_info=None, quality="production"):
    """Build terrain-aware foundation (flat, raised, terraced, stone_base, timber_platform, pillar_supported, basement)."""
    arch = spec.data["architecture"]
    dims = spec.data["dimensions"]
    ftype = arch.get("foundation_type", "stone_base")
    pts = footprint["points"]
    bounds = footprint["bounds"]

    min_ground = terrain_info["min_z"] if terrain_info else 0.0
    max_ground = terrain_info["max_z"] if terrain_info else 0.0
    base_depth = float(dims["foundation_depth"])
    z_bottom = min_ground - 0.35
    # Ground-relative top elevation prevents giant pedestals on negative-elevation valleys
    z_top = max_ground + max(0.15, min(0.65, base_depth * 0.35))

    mat_found = materials["foundation"]
    mat_wood = materials["frame"]
    objs = []

    if ftype == "pillar_supported":
        # Deck platform + cylindrical/square support piers reaching down into terrain
        deck = _create_polygon_prism(pts, z_top - 0.24, z_top, "Foundation_Deck", collection, mat_wood, footprint.get("inner_hole"), role="foundation")
        objs.append(deck)
        bm = bmesh.new()
        xs = [bounds["min_x"] + 0.4, 0.0, bounds["max_x"] - 0.4]
        ys = [bounds["min_y"] + 0.4, 0.0, bounds["max_y"] - 0.4]
        pier_h = (z_top - 0.24) - z_bottom
        pier_cz = z_bottom + pier_h * 0.5
        for px in xs:
            for py in ys:
                _create_box_part(bm, (px, py, pier_cz), (0.38, 0.38, pier_h), 0)
        objs.append(_finalize_bmesh(bm, "Foundation_Pillars", collection, [mat_found], role="foundation"))
    elif ftype == "terraced":
        # Two stepped foundation terraces adapting to slope
        step_z = (z_bottom + z_top) * 0.5
        pad1 = [(x * 1.06, y * 1.06) for x, y in pts]
        objs.append(_create_polygon_prism(pad1, z_bottom, step_z, "Foundation_Terrace_Lower", collection, mat_found, footprint.get("inner_hole"), role="foundation"))
        pad2 = [(x * 1.02, y * 1.02) for x, y in pts]
        objs.append(_create_polygon_prism(pad2, step_z - 0.05, z_top, "Foundation_Terrace_Upper", collection, mat_found, footprint.get("inner_hole"), role="foundation"))
    else:
        expand = 1.025 if ftype in ("stone_base", "raised", "basement") else 1.005
        pad = [(x * expand, y * expand) for x, y in pts]
        mat = mat_wood if ftype == "timber_platform" else mat_found
        objs.append(_create_polygon_prism(pad, z_bottom, z_top, f"Foundation_{ftype}", collection, mat, footprint.get("inner_hole"), role="foundation"))
        if quality in ("production", "cinematic") and ftype in ("stone_base", "raised"):
            # Subtle stone water-table cap ledge
            cap_pad = [(x * 1.032, y * 1.032) for x, y in pts]
            objs.append(_create_polygon_prism(cap_pad, z_top - 0.12, z_top + 0.02, "Foundation_Cap", collection, mat_found, footprint.get("inner_hole"), role="foundation"))

    return objs, z_top


def _wall_with_openings_bmesh(seg_len, thick, z0, z1, openings, mat_wall=0, u_start=0.0, u_end=None):
    """Build a solid pierced wall segment in local wall coords (u in [u_start, u_end], v in [-thick/2, thick/2], z in [z0, z1])."""
    bm = bmesh.new()
    end_u = seg_len if u_end is None else float(u_end)
    start_u = float(u_start)
    u_cuts = sorted({start_u, end_u} | {o["u0"] for o in openings} | {o["u1"] for o in openings})
    z_cuts = sorted({z0, z1} | {o["z0"] for o in openings} | {o["z1"] for o in openings})

    def is_open(uc, zc):
        return any(o["u0"] < uc < o["u1"] and o["z0"] < zc < o["z1"] for o in openings)

    for iu in range(len(u_cuts) - 1):
        ua, ub = u_cuts[iu], u_cuts[iu + 1]
        if ub - ua < 0.01:
            continue
        uc = 0.5 * (ua + ub)
        for iz in range(len(z_cuts) - 1):
            za, zb = z_cuts[iz], z_cuts[iz + 1]
            if zb - za < 0.01:
                continue
            zc = 0.5 * (za + zb)
            if is_open(uc, zc):
                continue
            _create_box_part(bm, (uc, 0.0, zc), (ub - ua, thick, zb - za), mat_wall)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return bm


def _add_window_assembly(bm, uc, z0, z1, win_w, thick, win_cfg, quality, mats_idx):
    """Populate a pierced window opening with frame, sill, mullions, glass, and shutters."""
    wall_mat, frame_mat, glass_mat, trim_mat, metal_mat = mats_idx
    _ = wall_mat
    h = z1 - z0
    zc = 0.5 * (z0 + z1)
    ft = 0.075
    # Frame perimeter
    _create_box_part(bm, (uc - win_w * 0.5 + ft * 0.5, 0.0, zc), (ft, thick + 0.04, h), frame_mat)
    _create_box_part(bm, (uc + win_w * 0.5 - ft * 0.5, 0.0, zc), (ft, thick + 0.04, h), frame_mat)
    _create_box_part(bm, (uc, 0.0, z1 - ft * 0.5), (win_w, thick + 0.06, ft), frame_mat)
    # Protruding sill
    _create_box_part(bm, (uc, -thick * 0.12, z0 + 0.04), (win_w + 0.18, thick + 0.14, 0.08), trim_mat)
    # Glass pane
    _create_box_part(bm, (uc, 0.0, zc), (win_w - ft * 1.8, 0.03, h - ft * 1.8), glass_mat)

    if quality != "blockout":
        style = win_cfg.get("frame_style", "mullion")
        if style in ("mullion", "grid", "arched"):
            _create_box_part(bm, (uc, 0.0, zc), (0.04, 0.06, h - ft * 1.8), frame_mat)
            _create_box_part(bm, (uc, 0.0, zc + h * 0.08), (win_w - ft * 1.8, 0.06, 0.04), frame_mat)
        if win_cfg.get("shutters") and quality in ("production", "cinematic"):
            sw = min(0.38, win_w * 0.38)
            for side in (-1, 1):
                _create_box_part(bm, (uc + side * (win_w * 0.5 + sw * 0.5 + 0.02), -thick * 0.52, zc), (sw, 0.05, h * 0.92), trim_mat)
        if win_cfg.get("arched") and quality in ("production", "cinematic"):
            _create_box_part(bm, (uc, -thick * 0.54, z1 + 0.09), (win_w + 0.14, 0.10, 0.16), trim_mat)


def _add_door_assembly(bm, uc, z0, z1, door_w, thick, door_cfg, quality, mats_idx):
    """Populate a pierced door opening with frame, door leaf, handle, and entrance steps."""
    frame_mat, door_mat, trim_mat, metal_mat, found_mat = mats_idx
    h = z1 - z0
    zc = 0.5 * (z0 + z1)
    ft = 0.09
    _create_box_part(bm, (uc - door_w * 0.5 + ft * 0.5, 0.0, zc), (ft, thick + 0.05, h), frame_mat)
    _create_box_part(bm, (uc + door_w * 0.5 - ft * 0.5, 0.0, zc), (ft, thick + 0.05, h), frame_mat)
    _create_box_part(bm, (uc, 0.0, z1 - ft * 0.5), (door_w + 0.12, thick + 0.08, ft), frame_mat)
    # Door leaf recessed slightly inward
    _create_box_part(bm, (uc, 0.04, zc), (door_w - ft * 1.8, 0.07, h - ft), door_mat)

    if quality != "blockout":
        # Handle & hinges
        _create_box_part(bm, (uc + door_w * 0.30, -0.02, z0 + 1.02), (0.06, 0.08, 0.14), metal_mat)
        for hz in (z0 + 0.45, z1 - 0.5):
            _create_box_part(bm, (uc - door_w * 0.38, -0.01, hz), (0.10, 0.06, 0.06), metal_mat)
        if door_cfg.get("steps"):
            _create_box_part(bm, (uc, -thick * 0.5 - 0.38, z0 - 0.08), (door_w + 0.4, 0.72, 0.16), found_mat)
            _create_box_part(bm, (uc, -thick * 0.5 - 0.56, z0 - 0.24), (door_w + 0.6, 0.40, 0.16), found_mat)
        if door_cfg.get("porch") and quality in ("production", "cinematic"):
            # Entrance canopy + twin posts
            pw = door_w + 0.9
            _create_box_part(bm, (uc, -thick * 0.5 - 0.62, z1 + 0.25), (pw, 1.25, 0.14), trim_mat)
            for side in (-1, 1):
                _create_box_part(bm, (uc + side * (pw * 0.44), -thick * 0.5 - 1.08, z0 + (h + 0.18) * 0.5), (0.12, 0.12, h + 0.18), frame_mat)


def build_walls_and_openings(spec, footprint, materials, collections, base_z, quality="production"):
    """Generate floor slabs, pierced perimeter walls, windows, and doors with semantic opening metadata."""
    dims = spec.data["dimensions"]
    arch = spec.data["architecture"]
    pts = footprint["points"]
    thick = float(dims["wall_thickness"])
    floor_heights = dims["floor_heights"]
    win_cfg = arch["windows"]
    doors_cfg = arch.get("doors", [])

    wall_mat = materials["wall"]
    frame_mat = materials["frame"]
    glass_mat = materials["glass"]
    trim_mat = materials["trim"]
    door_mat = materials["door"]
    metal_mat = materials["metal"]
    found_mat = materials["foundation"]

    floor_metadata = []
    openings_metadata = []
    all_objs = []
    z_cursor = base_z

    n_edges = len(pts)
    for f_idx, fh in enumerate(floor_heights):
        floor_col = collections["floors"][f_idx]
        wall_col = collections["walls"][f_idx]
        open_col = collections["openings"][f_idx]

        # Floor slab & ceiling elevation
        slab = _create_polygon_prism(pts, z_cursor - 0.12, z_cursor + 0.04, f"FloorSlab_{f_idx:02d}", floor_col, frame_mat, footprint.get("inner_hole"), role="floor_slab")
        all_objs.append(slab)

        floor_metadata.append({
            "floor_index": f_idx,
            "elevation_z": round(z_cursor, 3),
            "ceiling_z": round(z_cursor + fh, 3),
            "height": round(fh, 3),
        })

        for w_idx in range(n_edges):
            p0 = Vector((pts[w_idx][0], pts[w_idx][1], 0.0))
            p1 = Vector((pts[(w_idx + 1) % n_edges][0], pts[(w_idx + 1) % n_edges][1], 0.0))
            delta = p1 - p0
            seg_len = delta.length
            if seg_len < 0.2:
                continue
            yaw = atan2(delta.y, delta.x)
            tangent = delta.normalized()
            # CCW polygon -> outward normal points right (+Y in local wall coords is inward, -Y is outward)
            outward = Vector((tangent.y, -tangent.x, 0.0)).normalized()

            wall_openings = []
            # Doors on ground floor (floor 0)
            if f_idx == 0:
                for d_idx, d_cfg in enumerate(doors_cfg):
                    if d_cfg.get("wall", 0) % n_edges == w_idx and seg_len >= d_cfg["width"] + 0.6:
                        uc = max(d_cfg["width"] * 0.5 + 0.35, min(seg_len - d_cfg["width"] * 0.5 - 0.35, seg_len * 0.5 + float(d_cfg.get("offset", 0.0))))
                        dh = min(fh - 0.35, float(d_cfg["height"]))
                        dw = float(d_cfg["width"])
                        wall_openings.append({
                            "kind": "door",
                            "u0": uc - dw * 0.5,
                            "u1": uc + dw * 0.5,
                            "z0": z_cursor + 0.04,
                            "z1": z_cursor + 0.04 + dh,
                            "cfg": d_cfg,
                        })

            # Windows along straight wall segments
            if seg_len >= max(1.8, win_cfg["width"] + 0.8):
                spacing = max(win_cfg["width"] + 0.6, float(win_cfg["spacing"]))
                count = max(1, int((seg_len - 0.8) // spacing))
                if count == 1:
                    centers = [seg_len * 0.5]
                else:
                    step = (seg_len - 1.2) / (count - 1)
                    centers = [0.6 + i * step for i in range(count)]

                ww = float(win_cfg["width"])
                if win_cfg.get("layout") == "rhythmic":
                    from forge.facade_layout import centers as rhythmic_centers
                    centers = rhythmic_centers(seg_len, ww, float(win_cfg["spacing"]), wall_openings,
                                               jamb=max(.40, thick), pier=.36)
                wh = min(fh - 0.65, float(win_cfg["height"]))
                sill_z = z_cursor + min(fh - wh - 0.25, float(win_cfg.get("sill_height", 0.85)))
                for uc in centers:
                    u0, u1 = uc - ww * 0.5, uc + ww * 0.5
                    # Do not collide with doors on the same wall
                    if any(not (u1 + 0.3 < o["u0"] or u0 - 0.3 > o["u1"]) for o in wall_openings):
                        continue
                    if u0 < 0.35 or u1 > seg_len - 0.35:
                        continue
                    wall_openings.append({
                        "kind": "window",
                        "u0": u0,
                        "u1": u1,
                        "z0": sill_z,
                        "z1": sill_z + wh,
                        "cfg": win_cfg,
                    })

            # Pinwheel corner miter closes corner joints cleanly without notches or Z-fighting on convex corners
            has_room = (not wall_openings or min(o["u0"] for o in wall_openings) > thick * 0.6) and seg_len > thick * 2.4
            u_s = thick * 0.48 if has_room else 0.0
            u_e = seg_len + (thick * 0.48 if seg_len > thick * 2.4 else 0.0)
            bm_wall = _wall_with_openings_bmesh(seg_len, thick, z_cursor, z_cursor + fh, wall_openings, u_start=u_s, u_end=u_e)
            facade_mat=wall_mat
            if spec.data["visual"].get("surface_memory"):
                from forge.surface_blender import facade_material
                facade_mat=facade_material(wall_mat,spec,f_idx=f_idx,w_idx=w_idx,yaw=yaw,
                    length=seg_len,z=z_cursor,height=fh,base_z=base_z,openings=wall_openings,quality=quality)
            wall_obj = _finalize_bmesh(
                bm_wall,
                f"Wall_F{f_idx:02d}_E{w_idx:02d}",
                wall_col,
                [facade_mat],
                location=(p0.x, p0.y, 0.0),
                rotation_z=yaw,
                role="wall",
            )
            all_objs.append(wall_obj)
            if quality in ("production","cinematic") and arch.get("details",{}).get("masonry_courses"):
                from forge.environment_detail import masonry
                blocks=masonry(seg_len,z_cursor,z_cursor+fh,wall_openings,
                               course=.25 if quality=="cinematic" else .40,
                               block=.52 if quality=="cinematic" else .80)
                if blocks:
                    detail_mesh=bmesh.new()
                    for a,b,c,d in blocks:
                        _create_box_part(detail_mesh,((a+b)/2,-thick/2-.009,(c+d)/2),
                                         (b-a,.035,d-c),0)
                    detail_obj=_finalize_bmesh(detail_mesh,f"Masonry_F{f_idx:02d}_E{w_idx:02d}",
                        wall_col,[facade_mat],location=(p0.x,p0.y,0),rotation_z=yaw,role="wall_surface")
                    all_objs.append(detail_obj)

            # Build window and door assemblies inside those actual openings
            if wall_openings:
                bm_open = bmesh.new()
                for op in wall_openings:
                    uc = 0.5 * (op["u0"] + op["u1"])
                    w_op = op["u1"] - op["u0"]
                    if op["kind"] == "window":
                        _add_window_assembly(
                            bm_open, uc, op["z0"], op["z1"], w_op, thick, op["cfg"], quality,
                            (0, 1, 2, 3, 4),
                        )
                    else:
                        _add_door_assembly(
                            bm_open, uc, op["z0"], op["z1"], w_op, thick, op["cfg"], quality,
                            (1, 5, 3, 4, 6),
                        )
                    world_pt = p0 + tangent * uc
                    openings_metadata.append({
                        "floor": f_idx,
                        "wall_index": w_idx,
                        "kind": op["kind"],
                        "world_center": [round(world_pt.x, 3), round(world_pt.y, 3), round(0.5 * (op["z0"] + op["z1"]), 3)],
                        "outward_normal": [round(outward.x, 3), round(outward.y, 3), 0.0],
                        "width": round(w_op, 3),
                        "height": round(op["z1"] - op["z0"], 3),
                        "sill_z": round(op["z0"], 3),
                    })
                op_obj = _finalize_bmesh(
                    bm_open,
                    f"Openings_F{f_idx:02d}_E{w_idx:02d}",
                    open_col,
                    [wall_mat, frame_mat, glass_mat, trim_mat, metal_mat, door_mat, found_mat],
                    location=(p0.x, p0.y, 0.0),
                    rotation_z=yaw,
                    role="opening_assembly",
                )
                all_objs.append(op_obj)

        z_cursor += fh

    return all_objs, z_cursor, floor_metadata, openings_metadata


def build_interior_walls(blueprint, materials, collection):
    """Build deterministic interior partition walls & doorways inside the validated floor envelope (§3)."""
    bp_data = blueprint.data if hasattr(blueprint, "data") else blueprint
    partitions = bp_data.get("interior_walls", [])
    elevs = bp_data.get("floor_elevations", [])
    if not partitions or not elevs:
        return []
    wall_mat = materials["wall"]
    frame_mat = materials["frame"]
    built = []
    for part in partitions:
        f_idx = min(len(elevs) - 1, max(0, int(part.get("floor", 0))))
        z0 = float(elevs[f_idx]["z_bottom"])
        z1 = float(elevs[f_idx]["z_top"])
        sx, sy = part["start"]
        ex, ey = part["end"]
        delta = Vector((ex - sx, ey - sy, 0.0))
        seg_len = delta.length
        if seg_len < 0.4:
            continue
        yaw = atan2(delta.y, delta.x)
        thick = float(part.get("thickness", 0.16))
        door = part.get("doorway")
        openings = []
        if door and seg_len > float(door.get("width", 1.0)) + 0.5:
            dw = float(door["width"])
            dh = min(z1 - z0 - 0.25, float(door.get("height", 2.05)))
            uc = seg_len * float(door.get("u_frac", 0.5))
            openings.append({"kind": "door", "u0": uc - dw * 0.5, "u1": uc + dw * 0.5, "z0": z0, "z1": z0 + dh})
        bm = _wall_with_openings_bmesh(seg_len, thick, z0, z1, openings, mat_wall=0)
        if door and openings:
            op = openings[0]
            _create_box_part(bm, (0.5 * (op["u0"] + op["u1"]), 0.0, op["z1"] + 0.04), (op["u1"] - op["u0"] + 0.08, thick + 0.04, 0.08), 1)
        obj = _finalize_bmesh(
            bm,
            f"InteriorWall_{part.get('id', f_idx)}",
            collection,
            [wall_mat, frame_mat],
            location=(sx, sy, 0.0),
            rotation_z=yaw,
            role="interior_wall",
        )
        built.append(obj)
    return built


def _extrude_poly_prism_into_bm(bm, outer_pts, z_bot, z_top, mat_side=0, mat_cap=0, hole_pts=None):
    """Triangulate & extrude an arbitrary 2D polygon directly into an existing BMesh."""
    outer = ensure_ccw(outer_pts)
    tris = triangulate_polygon_2d(outer, [hole_pts] if hole_pts else ())
    for tri in tris:
        vb = [bm.verts.new((p[0], p[1], z_bot)) for p in reversed(tri)]
        vt = [bm.verts.new((p[0], p[1], z_top)) for p in tri]
        f0 = bm.faces.new(vb)
        f0.material_index = mat_cap
        f1 = bm.faces.new(vt)
        f1.material_index = mat_cap
    loops = [outer] + ([list(reversed(ensure_ccw(hole_pts)))] if hole_pts else [])
    for ring in loops:
        m = len(ring)
        for i in range(m):
            j = (i + 1) % m
            v0 = bm.verts.new((ring[i][0], ring[i][1], z_bot))
            v1 = bm.verts.new((ring[j][0], ring[j][1], z_bot))
            v2 = bm.verts.new((ring[j][0], ring[j][1], z_top))
            v3 = bm.verts.new((ring[i][0], ring[i][1], z_top))
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = mat_side


def build_roof(spec, footprint, materials, collection, top_z, quality="production"):
    """Build mathematically complete roof derived strictly from enclosed footprint boundaries (§4)."""
    arch = spec.data["architecture"]
    dims = spec.data["dimensions"]
    rtype = arch.get("roof_type", "gable")
    bounds = footprint["bounds"]
    pts = ensure_ccw(footprint["points"])
    fp_kind = footprint.get("kind", "rectangular")
    hole = footprint.get("inner_hole")
    wings = footprint.get("wings") or []

    overhang = float(arch.get("roof_overhang", 0.45))
    eave_t = float(arch.get("eave_thickness", 0.14))
    pitch_deg = float(dims.get("roof_pitch_deg", 34.0))
    w = bounds["width"]
    l = bounds["length"]
    cx = 0.5 * (bounds["min_x"] + bounds["max_x"])
    cy = 0.5 * (bounds["min_y"] + bounds["max_y"])
    roof_h = max(0.8, min(float(dims.get("roof_height", 2.6)), 0.5 * min(w, l) * tan(radians(max(12.0, min(68.0, pitch_deg)))) + 0.8))

    mat_roof = materials["roof"]
    mat_trim = materials["trim"]
    mat_wall = materials["wall"]
    mat_found = materials["foundation"]
    mat_accent = materials["accent"]

    bm = bmesh.new()
    # Materials: 0=roof, 1=trim, 2=wall (gable infills), 3=foundation (chimney), 4=accent
    warnings = []
    hx, hy = w * 0.5 + overhang, l * 0.5 + overhang

    def _add_gable_block(bx, by, bw, bl, bh, ridge_along_y=True, inset_overhang=True):
        rhx, rhy = bw * 0.5, bl * 0.5
        ov = overhang if inset_overhang else 0.0
        gt = float(dims["wall_thickness"])
        if ridge_along_y:
            b_fl = bm.verts.new((bx - rhx, by - rhy, top_z))
            b_fr = bm.verts.new((bx + rhx, by - rhy, top_z))
            b_br = bm.verts.new((bx + rhx, by + rhy, top_z))
            b_bl = bm.verts.new((bx - rhx, by + rhy, top_z))
            r_f = bm.verts.new((bx, by - rhy, top_z + bh))
            r_b = bm.verts.new((bx, by + rhy, top_z + bh))
            t_fl = bm.verts.new((bx - rhx, by - rhy, top_z + eave_t))
            t_fr = bm.verts.new((bx + rhx, by - rhy, top_z + eave_t))
            t_br = bm.verts.new((bx + rhx, by + rhy, top_z + eave_t))
            t_bl = bm.verts.new((bx - rhx, by + rhy, top_z + eave_t))
            tr_f = bm.verts.new((bx, by - rhy, top_z + bh + eave_t))
            tr_b = bm.verts.new((bx, by + rhy, top_z + bh + eave_t))
            for verts, m_i in (
                ([t_fl, tr_f, tr_b, t_bl], 0), ([t_fr, t_br, tr_b, tr_f], 0),
                ([b_fl, b_bl, r_b, r_f], 1), ([b_fr, r_f, r_b, b_br], 1),
                ([b_fl, t_fl, t_bl, b_bl], 1), ([b_fr, b_br, t_br, t_fr], 1),
                ([b_fl, r_f, t_fl], 1), ([t_fl, r_f, tr_f], 1),
                ([r_f, b_fr, t_fr], 1), ([r_f, t_fr, tr_f], 1),
                ([b_bl, t_bl, r_b], 1), ([t_bl, tr_b, r_b], 1),
                ([r_b, t_br, b_br], 1), ([r_b, tr_b, t_br], 1),
            ):
                f = bm.faces.new(verts)
                f.material_index = m_i
            gx, gy = max(0.3, rhx - ov), max(0.3, rhy - ov)
            for end_y in (by - gy + gt * 0.5, by + gy - gt * 0.5):
                g_l, g_r, g_p = bm.verts.new((bx - gx, end_y - gt * 0.5, top_z)), bm.verts.new((bx + gx, end_y - gt * 0.5, top_z)), bm.verts.new((bx, end_y - gt * 0.5, top_z + bh))
                g_l2, g_r2, g_p2 = bm.verts.new((bx - gx, end_y + gt * 0.5, top_z)), bm.verts.new((bx + gx, end_y + gt * 0.5, top_z)), bm.verts.new((bx, end_y + gt * 0.5, top_z + bh))
                for fv in ([g_l, g_r, g_p], [g_r2, g_l2, g_p2], [g_l, g_p, g_p2, g_l2], [g_r, g_r2, g_p2, g_p], [g_l, g_l2, g_r2, g_r]):
                    f = bm.faces.new(fv)
                    f.material_index = 2
            _create_box_part(bm, (bx, by, top_z + bh + eave_t + 0.04), (0.20, bl + 0.2, 0.16), 1)
        else:
            b_fl = bm.verts.new((bx - rhx, by - rhy, top_z))
            b_fr = bm.verts.new((bx + rhx, by - rhy, top_z))
            b_br = bm.verts.new((bx + rhx, by + rhy, top_z))
            b_bl = bm.verts.new((bx - rhx, by + rhy, top_z))
            r_l = bm.verts.new((bx - rhx, by, top_z + bh))
            r_r = bm.verts.new((bx + rhx, by, top_z + bh))
            t_fl = bm.verts.new((bx - rhx, by - rhy, top_z + eave_t))
            t_fr = bm.verts.new((bx + rhx, by - rhy, top_z + eave_t))
            t_br = bm.verts.new((bx + rhx, by + rhy, top_z + eave_t))
            t_bl = bm.verts.new((bx - rhx, by + rhy, top_z + eave_t))
            tr_l = bm.verts.new((bx - rhx, by, top_z + bh + eave_t))
            tr_r = bm.verts.new((bx + rhx, by, top_z + bh + eave_t))
            for fv, m_i in (
                ([t_fl, t_fr, tr_r, tr_l], 0), ([t_br, t_bl, tr_l, tr_r], 0),
                ([b_fl, b_fr, r_r, r_l], 1), ([b_br, b_bl, r_l, r_r], 1),
                ([b_fl, t_fl, t_fr, b_fr], 1), ([b_br, t_br, t_bl, b_bl], 1),
                ([b_fl, r_l, t_fl], 1), ([t_fl, r_l, tr_l], 1), ([b_bl, t_bl, r_l], 1), ([t_bl, tr_l, r_l], 1),
                ([b_fr, t_fr, r_r], 1), ([t_fr, tr_r, r_r], 1), ([b_br, r_r, t_br], 1), ([r_r, tr_r, t_br], 1),
            ):
                f = bm.faces.new(fv)
                f.material_index = m_i
            gx, gy = max(0.3, rhx - ov), max(0.3, rhy - ov)
            for end_x in (bx - gx + gt * 0.5, bx + gx - gt * 0.5):
                g_f, g_b, g_p = bm.verts.new((end_x - gt * 0.5, by - gy, top_z)), bm.verts.new((end_x - gt * 0.5, by + gy, top_z)), bm.verts.new((end_x - gt * 0.5, by, top_z + bh))
                g_f2, g_b2, g_p2 = bm.verts.new((end_x + gt * 0.5, by - gy, top_z)), bm.verts.new((end_x + gt * 0.5, by + gy, top_z)), bm.verts.new((end_x + gt * 0.5, by, top_z + bh))
                for fv in ([g_f, g_p, g_b], [g_b2, g_p2, g_f2], [g_f, g_f2, g_p2, g_p], [g_b, g_p, g_p2, g_b2], [g_f, g_b, g_b2, g_f2]):
                    f = bm.faces.new(fv)
                    f.material_index = 2
            _create_box_part(bm, (bx, by, top_z + bh + eave_t + 0.04), (bw + 0.2, 0.20, 0.16), 1)

    def _add_rect_block_by_type(bx, by, bw, bl, bh, kind_type, add_ov=True):
        rhx = bw * 0.5 + (overhang if add_ov else 0.0)
        rhy = bl * 0.5 + (overhang if add_ov else 0.0)
        if kind_type in ("gable", "multi_section"):
            _add_gable_block(bx, by, rhx * 2.0, rhy * 2.0, bh, ridge_along_y=(rhy >= rhx), inset_overhang=add_ov)
        elif kind_type == "hip":
            ridge_len = max(0.35, abs(rhy - rhx) * 1.4)
            c_pts = [(bx - rhx, by - rhy, top_z), (bx + rhx, by - rhy, top_z), (bx + rhx, by + rhy, top_z), (bx - rhx, by + rhy, top_z)]
            v = [bm.verts.new(p) for p in c_pts]
            if rhy >= rhx:
                vr0 = bm.verts.new((bx, by - ridge_len * 0.5, top_z + bh))
                vr1 = bm.verts.new((bx, by + ridge_len * 0.5, top_z + bh))
                pairs = ([v[0], v[1], vr0], [v[1], v[2], vr1, vr0], [v[2], v[3], vr1], [v[3], v[0], vr0, vr1], [v[3], v[2], v[1], v[0]])
            else:
                vr0 = bm.verts.new((bx - ridge_len * 0.5, by, top_z + bh))
                vr1 = bm.verts.new((bx + ridge_len * 0.5, by, top_z + bh))
                pairs = ([v[0], v[1], vr1, vr0], [v[1], v[2], vr1], [v[2], v[3], vr0, vr1], [v[3], v[0], vr0], [v[3], v[2], v[1], v[0]])
            for fv in pairs:
                f = bm.faces.new(fv)
                f.material_index = 0
            _create_box_part(bm, (bx, by, top_z - 0.04), (rhx * 2.01, rhy * 2.01, 0.10), 1)
        elif kind_type in ("mansard", "gambrel") and arch.get("roof_geometry") == "profiled":
            from forge.roof_profiles import profiled_roof
            vertices, faces = profiled_roof(kind_type, 2*rhx, 2*rhy, bh)
            verts = [bm.verts.new((bx+x, by+y, top_z+z)) for x,y,z in vertices]
            for indices, material in faces:
                f = bm.faces.new([verts[i] for i in indices])
                f.material_index = material
        elif kind_type in ("mansard", "gambrel"):
            mid_z = top_z + bh * (0.62 if kind_type == "mansard" else 0.55)
            inset = 0.65 if kind_type == "mansard" else 0.52
            v_bot = [bm.verts.new(p) for p in ((bx - rhx, by - rhy, top_z), (bx + rhx, by - rhy, top_z), (bx + rhx, by + rhy, top_z), (bx - rhx, by + rhy, top_z))]
            mx, my = max(0.5, rhx * inset), max(0.5, rhy * inset)
            v_mid = [bm.verts.new(p) for p in ((bx - mx, by - my, mid_z), (bx + mx, by - my, mid_z), (bx + mx, by + my, mid_z), (bx - mx, by + my, mid_z))]
            for i in range(4):
                j = (i + 1) % 4
                f = bm.faces.new([v_bot[i], v_bot[j], v_mid[j], v_mid[i]])
                f.material_index = 0
            if kind_type == "mansard":
                f_top = bm.faces.new(v_mid)
                f_top.material_index = 0
                _create_box_part(bm, (bx, by, mid_z + 0.06), (mx * 2.04, my * 2.04, 0.12), 1)
            else:
                r0, r1 = bm.verts.new((bx, by - my, top_z + bh)), bm.verts.new((bx, by + my, top_z + bh))
                for fv in ([v_mid[0], r0, r1, v_mid[3]], [v_mid[1], v_mid[2], r1, r0], [v_mid[0], v_mid[1], r0], [v_mid[2], v_mid[3], r1]):
                    f = bm.faces.new(fv)
                    f.material_index = 0
            _create_box_part(bm, (bx, by, top_z - 0.04), (rhx * 2.01, rhy * 2.01, 0.10), 1)
        elif kind_type == "flat":
            _create_box_part(bm, (bx, by, top_z + 0.14), (rhx * 2.0, rhy * 2.0, 0.28), 0)
            p_h, p_t = 0.45, 0.22
            _create_box_part(bm, (bx, by - rhy + p_t * 0.5, top_z + 0.28 + p_h * 0.5), (rhx * 2.0, p_t, p_h), 1)
            _create_box_part(bm, (bx, by + rhy - p_t * 0.5, top_z + 0.28 + p_h * 0.5), (rhx * 2.0, p_t, p_h), 1)
            _create_box_part(bm, (bx - rhx + p_t * 0.5, by, top_z + 0.28 + p_h * 0.5), (p_t, rhy * 2.0, p_h), 1)
            _create_box_part(bm, (bx + rhx - p_t * 0.5, by, top_z + 0.28 + p_h * 0.5), (p_t, rhy * 2.0, p_h), 1)
        elif kind_type == "shed":
            v = [
                bm.verts.new((bx - rhx, by - rhy, top_z)),
                bm.verts.new((bx + rhx, by - rhy, top_z)),
                bm.verts.new((bx + rhx, by + rhy, top_z + bh * 0.65)),
                bm.verts.new((bx - rhx, by + rhy, top_z + bh * 0.65)),
            ]
            vt = [bm.verts.new((co.co.x, co.co.y, co.co.z + eave_t + 0.06)) for co in v]
            for fv, m_i in (([vt[0], vt[1], vt[2], vt[3]], 0), ([v[3], v[2], v[1], v[0]], 1), ([v[0], v[1], vt[1], vt[0]], 1), ([v[1], v[2], vt[2], vt[1]], 2), ([v[2], v[3], vt[3], vt[2]], 1), ([v[3], v[0], vt[0], vt[3]], 2)):
                f = bm.faces.new(fv)
                f.material_index = m_i
        elif kind_type == "curved":
            segs = 10
            ov_c = overhang if add_ov else 0.0
            gt_c = float(dims["wall_thickness"])
            for i in range(segs):
                a0, a1 = pi * i / segs, pi * (i + 1) / segs
                x0, z0 = bx - rhx * cos(a0), top_z + bh * sin(a0)
                x1, z1 = bx - rhx * cos(a1), top_z + bh * sin(a1)
                f = bm.faces.new([bm.verts.new((x0, by - rhy, z0)), bm.verts.new((x1, by - rhy, z1)), bm.verts.new((x1, by + rhy, z1)), bm.verts.new((x0, by + rhy, z0))])
                f.material_index = 0
                # Solid vertical semicircular gable end-wall infills inside overhang
                gx_0, gx_1 = bx - max(0.2, rhx - ov_c) * cos(a0), bx - max(0.2, rhx - ov_c) * cos(a1)
                gz_0, gz_1 = top_z + bh * sin(a0), top_z + bh * sin(a1)
                for end_y in (by - rhy + ov_c + gt_c * 0.25, by + rhy - ov_c - gt_c * 0.25):
                    vc = bm.verts.new((bx, end_y, top_z))
                    va = bm.verts.new((gx_0, end_y, gz_0))
                    vb = bm.verts.new((gx_1, end_y, gz_1))
                    if abs(gx_1 - gx_0) + abs(gz_1 - gz_0) > 1e-4:
                        tri_f = bm.faces.new([vc, va, vb] if end_y < by else [vc, vb, va])
                        tri_f.material_index = 2
            _create_box_part(bm, (bx, by, top_z - 0.04), (rhx * 2.01, rhy * 2.01, 0.12), 1)

    def _add_polygon_roof(kind_type):
        eave_poly = polygon_offset(pts, overhang)
        if kind_type in ("hip", "gable", "multi_section"):
            # Straight-skeleton / wavefront hip solver ensures 100% polygonal enclosure with zero gaps
            facets = solve_wavefront_hip_roof(pts, pitch_deg=pitch_deg, overhang=overhang)
            for fc in facets:
                verts = [bm.verts.new((p[0], p[1], top_z + p[2])) for p in fc]
                f = bm.faces.new(verts)
                f.material_index = 0
            # Sealed eave soffit plane under roof perimeter
            for tri in triangulate_polygon_2d(eave_poly):
                f_bot = bm.faces.new([bm.verts.new((p[0], p[1], top_z - 0.02)) for p in reversed(tri)])
                f_bot.material_index = 1
        elif kind_type == "flat":
            _extrude_poly_prism_into_bm(bm, eave_poly, top_z, top_z + 0.28, mat_side=1, mat_cap=0)
            inner_parapet = polygon_offset(eave_poly, -0.22)
            if polygon_area(inner_parapet) > 0.5:
                _extrude_poly_prism_into_bm(bm, eave_poly, top_z + 0.28, top_z + 0.72, mat_side=1, mat_cap=1, hole_pts=inner_parapet)
        elif kind_type in ("mansard", "gambrel"):
            in_poly = polygon_offset(eave_poly, -min(w, l) * 0.22)
            if len(in_poly) == len(eave_poly) and polygon_area(in_poly) > 0.6:
                mid_z = top_z + roof_h * 0.65
                m_cnt = len(eave_poly)
                vb = [bm.verts.new((p[0], p[1], top_z)) for p in eave_poly]
                vm = [bm.verts.new((p[0], p[1], mid_z)) for p in in_poly]
                for i in range(m_cnt):
                    j = (i + 1) % m_cnt
                    f = bm.faces.new([vb[i], vb[j], vm[j], vm[i]])
                    f.material_index = 0
                for tri in triangulate_polygon_2d(in_poly):
                    f_t = bm.faces.new([bm.verts.new((p[0], p[1], mid_z)) for p in tri])
                    f_t.material_index = 0
                for tri in triangulate_polygon_2d(eave_poly):
                    f_b = bm.faces.new([bm.verts.new((p[0], p[1], top_z - 0.02)) for p in reversed(tri)])
                    f_b.material_index = 1
            else:
                _add_polygon_roof("hip")
        elif kind_type == "shed":
            # Tilted polygonal shed slab aligned across Y span
            ymin, ymax = min(p[1] for p in eave_poly), max(p[1] for p in eave_poly)
            yspan = max(0.5, ymax - ymin)
            tris = triangulate_polygon_2d(eave_poly)
            for tri in tris:
                vb = [bm.verts.new((p[0], p[1], top_z + ((p[1] - ymin) / yspan) * roof_h * 0.6)) for p in reversed(tri)]
                vt = [bm.verts.new((p[0], p[1], top_z + ((p[1] - ymin) / yspan) * roof_h * 0.6 + eave_t)) for p in tri]
                bm.faces.new(vb).material_index = 1
                bm.faces.new(vt).material_index = 0
            for i in range(len(eave_poly)):
                j = (i + 1) % len(eave_poly)
                z0_a = top_z + ((eave_poly[i][1] - ymin) / yspan) * roof_h * 0.6
                z0_b = top_z + ((eave_poly[j][1] - ymin) / yspan) * roof_h * 0.6
                v0, v1, v2, v3 = bm.verts.new((eave_poly[i][0], eave_poly[i][1], z0_a)), bm.verts.new((eave_poly[j][0], eave_poly[j][1], z0_b)), bm.verts.new((eave_poly[j][0], eave_poly[j][1], z0_b + eave_t)), bm.verts.new((eave_poly[i][0], eave_poly[i][1], z0_a + eave_t))
                bm.faces.new([v0, v1, v2, v3]).material_index = 1
        else:
            _add_rect_block_by_type(cx, cy, w, l, roof_h, kind_type, add_ov=True)

    # Dispatch strictly by footprint geometry class
    if rtype in ("dome", "tower", "spire"):
        from mathutils import Matrix
        if fp_kind == "courtyard":
            warnings.append("Courtyard footprint with dome/tower roof falls back to courtyard ring hip roof.")
            rtype_use = "hip"
        else:
            rtype_use = None
            drum_r = min(w, l) * 0.44
            drum_h = 0.85 if rtype == "dome" else roof_h * 0.55
            bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=drum_r, radius2=drum_r, depth=drum_h, matrix=Matrix.Translation((cx, cy, top_z + drum_h * 0.5)))
            for f in bm.faces:
                f.material_index = 2
            if rtype == "dome":
                dome_base_z = top_z + drum_h
                res_sph = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=drum_r * 1.02, matrix=Matrix.Translation((cx, cy, dome_base_z)))
                low_verts = [v for v in res_sph["verts"] if v.co.z < dome_base_z - 0.05]
                if low_verts:
                    bmesh.ops.delete(bm, geom=low_verts, context="VERTS")
            else:
                spire_h = roof_h * 1.35
                bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=drum_r * 1.15, radius2=0.04, depth=spire_h, matrix=Matrix.Translation((cx, cy, top_z + drum_h + spire_h * 0.5)))
            _create_box_part(bm, (cx, cy, top_z + drum_h + (drum_r if rtype == "dome" else roof_h * 1.35) + 0.35), (0.12, 0.12, 0.8), 4)
            _extrude_poly_prism_into_bm(bm, polygon_offset(pts, overhang), top_z, top_z + 0.18, mat_side=1, mat_cap=0)
    else:
        rtype_use = rtype

    if rtype_use is not None:
        if fp_kind == "courtyard" and hole is not None:
            # 4 enclosed courtyard perimeter bars leaving open sky over central hole
            xs_h = [p[0] for p in hole]
            ys_h = [p[1] for p in hole]
            ihx0, ihx1 = min(xs_h), max(xs_h)
            ihy0, ihy1 = min(ys_h), max(ys_h)
            ox0, ox1 = bounds["min_x"] - overhang, bounds["max_x"] + overhang
            oy0, oy1 = bounds["min_y"] - overhang, bounds["max_y"] + overhang
            bar_kind = "hip" if rtype_use in ("dome", "tower", "curved") else rtype_use
            # Front/Back horizontal wing bars & Left/Right side bars framing the open courtyard
            bars = [
                (0.5 * (ox0 + ox1), 0.5 * (oy0 + ihy0), ox1 - ox0, ihy0 - oy0),
                (0.5 * (ox0 + ox1), 0.5 * (ihy1 + oy1), ox1 - ox0, oy1 - ihy1),
                (0.5 * (ox0 + ihx0), 0.5 * (oy0 + oy1), ihx0 - ox0, oy1 - oy0),
                (0.5 * (ihx1 + ox1), 0.5 * (oy0 + oy1), ox1 - ihx1, oy1 - oy0),
            ]
            for bx, by, bw_b, bl_b in bars:
                if bw_b > 0.3 and bl_b > 0.3:
                    _add_rect_block_by_type(bx, by, bw_b, bl_b, roof_h * 0.85, bar_kind, add_ov=False)
        elif wings:
            # Build exact wing-by-wing roof blocks covering every L/U/T wing + overhang cleanly
            w_kind = "gable" if rtype_use == "multi_section" else rtype_use
            for wing in wings:
                wx, wy = wing["center"]
                _add_rect_block_by_type(wx, wy, wing["width"], wing["length"], roof_h * 0.92, w_kind, add_ov=True)
        elif fp_kind in ("circular", "polygonal", "asymmetrical", "custom_polygon"):
            _add_polygon_roof(rtype_use)
        else:
            _add_rect_block_by_type(cx, cy, w, l, roof_h, rtype_use, add_ov=True)

    # Chimney seated securely inside enclosed footprint (never hovering off convex corner!)
    details_cfg = arch.get("details", {})
    if details_cfg.get("chimney") and rtype not in ("flat", "dome") and quality != "blockout":
        if wings:
            ch_x, ch_y = wings[0]["center"]
        else:
            ch_x, ch_y = cx + w * 0.22, cy + l * 0.16
        ch_h = roof_h + 1.15
        _create_box_part(bm, (ch_x, ch_y, top_z + ch_h * 0.5 - 0.2), (0.62, 0.62, ch_h), 3)
        _create_box_part(bm, (ch_x, ch_y, top_z + ch_h - 0.15), (0.80, 0.80, 0.18), 1)

    # Optional authorized corner turret extension
    if arch.get("tower"):
        t_cfg = arch["tower"]
        tr = float(t_cfg.get("radius", 1.45))
        th = float(t_cfg.get("height", top_z + roof_h + 2.2))
        tx, ty = bounds["min_x"] + tr * 0.65, bounds["min_y"] + tr * 0.65
        from mathutils import Matrix
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=tr, radius2=tr * 0.96, depth=th, matrix=Matrix.Translation((tx, ty, th * 0.5)))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=tr * 1.22, radius2=0.05, depth=tr * 2.1, matrix=Matrix.Translation((tx, ty, th + tr * 1.05)))

    if quality in ("production", "cinematic") and rtype in ("gable", "hip", "shed") and fp_kind in ("rectangular", "square") and details_cfg.get("roof_trim", True):
        steps = 4 if quality == "production" else 6
        for i in range(1, steps):
            frac = i / steps
            if rtype == "gable" and l >= w:
                z_rib = top_z + eave_t + roof_h * (1.0 - frac)
                for side in (-1, 1):
                    _create_box_part(bm, (cx + side * hx * frac, cy, z_rib), (0.06, hy * 2.0, 0.05), 1)

    roof_obj = _finalize_bmesh(
        bm,
        f"Roof_{rtype}",
        collection,
        [mat_roof, mat_trim, mat_wall, mat_found, mat_accent],
        smooth=(rtype in ("curved", "dome")),
        role="roof",
    )
    roof_obj["atelier_roof_role"] = "primary"
    return [roof_obj], warnings


def build_stairs_and_balconies(spec, footprint, materials, collections, base_z, quality="production"):
    """Generate elevation-connected stairs (straight, L, U, spiral, exterior) and balconies."""
    arch = spec.data["architecture"]
    dims = spec.data["dimensions"]
    bounds = footprint["bounds"]
    stairs_cfg = arch.get("stairs", {})
    balconies = arch.get("balconies", [])

    mat_wood = materials["frame"]
    mat_trim = materials["trim"]
    mat_metal = materials["metal"]
    objs = []
    stair_meta = []

    floor_heights = dims["floor_heights"]
    if stairs_cfg.get("enabled") and len(floor_heights) > 1 and quality != "blockout":
        stype = stairs_cfg.get("type", "straight")
        exterior = bool(stairs_cfg.get("exterior", False))
        bm = bmesh.new()
        z_cur = base_z
        for f_idx in range(len(floor_heights) - 1):
            fh = floor_heights[f_idx]
            risers = max(6, int(round(fh / 0.21)))
            dz = fh / risers
            run_x = bounds["max_x"] + (0.65 if exterior else -1.6)
            start_y = bounds["min_y"] + 1.0
            tread_d = 0.28
            for r in range(risers):
                if stype == "spiral":
                    ang = r * (pi * 1.5 / risers)
                    sx = (bounds["max_x"] - 1.2) + 0.65 * cos(ang)
                    sy = 0.0 + 0.65 * sin(ang)
                    _create_box_part(bm, (sx, sy, z_cur + (r + 0.5) * dz), (0.75, 0.32, 0.08), 0)
                elif stype in ("l_shaped", "u_shaped") and r >= risers // 2 and not exterior:
                    shift = r - risers // 2
                    _create_box_part(bm, (run_x - shift * tread_d, start_y + (risers // 2) * tread_d + 0.5, z_cur + (r + 0.5) * dz), (tread_d, 0.95, 0.09), 0)
                else:
                    _create_box_part(bm, (run_x, start_y + r * tread_d, z_cur + (r + 0.5) * dz), (0.95, tread_d, 0.09), 0)
            if exterior or stype == "straight":
                # Diagonal/stepped stringer spine connecting treads cleanly
                mid_y = start_y + risers * tread_d * 0.5
                _create_box_part(bm, (run_x - 0.38 if exterior else run_x, mid_y, z_cur + fh * 0.45), (0.14, risers * tread_d * 0.92, 0.22), 0)
            if exterior:
                # Exterior stair handrail & landing post
                _create_box_part(bm, (run_x + 0.45, start_y + risers * tread_d * 0.5, z_cur + fh * 0.5 + 0.45), (0.06, risers * tread_d, 0.06), 1)
                _create_box_part(bm, (run_x + 0.45, start_y + risers * tread_d, z_cur + fh * 0.5), (0.09, 0.09, fh + 0.8), 1)
            stair_meta.append({
                "from_floor": f_idx,
                "to_floor": f_idx + 1,
                "type": stype,
                "exterior": exterior,
                "world_base": [round(run_x, 3), round(start_y, 3), round(z_cur, 3)],
            })
            z_cur += fh
        objs.append(_finalize_bmesh(bm, f"Stairs_{stype}", collections["stairs"], [mat_wood, mat_metal], role="stairs"))

    if balconies and quality != "blockout":
        bm_bal = bmesh.new()
        z_levels = [base_z]
        for fh in floor_heights[:-1]:
            z_levels.append(z_levels[-1] + fh)
        pts = footprint["points"]
        n_edges = len(pts)
        for b_idx, bal in enumerate(balconies):
            f_idx = min(len(z_levels) - 1, max(1, int(bal.get("floor", 1))))
            bz = z_levels[f_idx]
            w_idx = int(bal.get("wall", 0)) % n_edges
            p0 = Vector((pts[w_idx][0], pts[w_idx][1], 0.0))
            p1 = Vector((pts[(w_idx + 1) % n_edges][0], pts[(w_idx + 1) % n_edges][1], 0.0))
            tangent = (p1 - p0).normalized()
            outward = Vector((tangent.y, -tangent.x, 0.0)).normalized()
            bw = min((p1 - p0).length * 0.85, float(bal.get("width", 2.8)))
            bd = float(bal.get("depth", 1.25))
            mid = (p0 + p1) * 0.5 + outward * (bd * 0.5 + dims["wall_thickness"] * 0.5)
            # Build in local space then rotate to edge yaw
            yaw = atan2(tangent.y, tangent.x)
            bm_local = bmesh.new()
            _create_box_part(bm_local, (0.0, 0.0, 0.0), (bw, bd, 0.14), 0)
            # Railing posts & top bar
            _create_box_part(bm_local, (0.0, -bd * 0.5 + 0.04, 0.92), (bw, 0.07, 0.07), 0)
            for px in (-bw * 0.48, 0.0, bw * 0.48):
                _create_box_part(bm_local, (px, -bd * 0.5 + 0.04, 0.46), (0.07, 0.07, 0.92), 0)
                _create_box_part(bm_local, (px, bd * 0.25, -0.32), (0.12, bd * 0.7, 0.14), 0)
            for s in (-1, 1):
                _create_box_part(bm_local, (s * (bw * 0.5 - 0.04), 0.0, 0.92), (0.07, bd, 0.07), 0)
            objs.append(_finalize_bmesh(
                bm_local,
                f"Balcony_{b_idx:02d}",
                collections["balconies"],
                [mat_trim],
                location=(mid.x, mid.y, bz),
                rotation_z=yaw,
                role="balcony",
            ))
        bm_bal.free()

    return objs, stair_meta


def build_details(spec, footprint, materials, collection, base_z, top_z, quality="production"):
    """Apply style-appropriate architectural details (beams, cornices, braces, columns)."""
    if quality == "blockout":
        return []
    arch = spec.data["architecture"]
    dims = spec.data["dimensions"]
    details = arch.get("details", {})
    pts = footprint["points"]
    bounds = footprint["bounds"]
    mat_frame = materials["frame"]
    mat_trim = materials["trim"]
    mat_accent = materials["accent"]
    mat_found = materials["foundation"]

    bm = bmesh.new()
    # 0=frame, 1=trim, 2=accent, 3=foundation

    # Story cornices & corner pilasters
    z_cur = base_z
    for f_idx, fh in enumerate(dims["floor_heights"]):
        z_cur += fh
        if details.get("cornices", True) and f_idx < len(dims["floor_heights"]) - 1:
            n = len(pts)
            for i in range(n):
                p0 = Vector((pts[i][0], pts[i][1], 0.0))
                p1 = Vector((pts[(i + 1) % n][0], pts[(i + 1) % n][1], 0.0))
                d = p1 - p0
                if d.length < 0.2:
                    continue
                t = d.normalized()
                out = Vector((t.y, -t.x, 0.0)).normalized()
                # Quick axis-aligned cornice beam along edge via rotated box vertices
                ang = atan2(d.y, d.x)
                ca, sa = cos(ang), sin(ang)
                mid = (p0 + p1) * 0.5 + out * (dims["wall_thickness"] * 0.5 + 0.04)
                hl = d.length * 0.5 + 0.04
                ht, hz = 0.07, 0.08
                verts = []
                for zz in (z_cur - hz, z_cur + hz):
                    for lv in (-ht, ht):
                        for lu in (-hl, hl):
                            wx = mid.x + lu * ca - lv * sa
                            wy = mid.y + lu * sa + lv * ca
                            verts.append(bm.verts.new((wx, wy, zz)))
                for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
                    f = bm.faces.new([verts[k] for k in fidx])
                    f.material_index = 1

    # Corner vertical posts / pilasters & timber framing braces
    if details.get("beams", True):
        total_h = top_z - base_z
        zc = base_z + total_h * 0.5
        for px, py in pts:
            _create_box_part(bm, (px, py, zc), (0.24, 0.24, total_h), 0)

    if details.get("braces", True) and quality in ("production", "cinematic"):
        # Attach eave bracket corbels strictly along actual perimeter wall segments (never bounding box corners)
        n_pts = len(pts)
        for i in range(n_pts):
            p0 = Vector((pts[i][0], pts[i][1], 0.0))
            p1 = Vector((pts[(i + 1) % n_pts][0], pts[(i + 1) % n_pts][1], 0.0))
            d = p1 - p0
            if d.length < 1.6:
                continue
            t = d.normalized()
            out = Vector((t.y, -t.x, 0.0)).normalized()
            ang = atan2(d.y, d.x)
            ca, sa = cos(ang), sin(ang)
            mid = (p0 + p1) * 0.5 + out * (dims["wall_thickness"] * 0.5 + 0.08)
            verts = []
            for zz in (top_z - 0.30, top_z - 0.04):
                for lv in (-0.11, 0.11):
                    for lu in (-0.07, 0.07):
                        verts.append(bm.verts.new((mid.x + lu * ca - lv * sa, mid.y + lu * sa + lv * ca, zz)))
            for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
                f = bm.faces.new([verts[k] for k in fidx])
                f.material_index = 0

    # Civic / Monumental Columns
    if arch.get("columns"):
        col_y = bounds["min_y"] - 1.15
        col_h = dims["floor_heights"][0] + (dims["floor_heights"][1] if len(dims["floor_heights"]) > 1 else 0.0)
        count = max(2, int(bounds["width"] // 2.4))
        for i in range(count):
            cx = bounds["min_x"] + 0.6 + i * ((bounds["width"] - 1.2) / max(1, count - 1))
            _create_box_part(bm, (cx, col_y, base_z + 0.15), (0.55, 0.55, 0.30), 3)
            _create_box_part(bm, (cx, col_y, base_z + col_h * 0.5), (0.34, 0.34, col_h), 2)
            _create_box_part(bm, (cx, col_y, base_z + col_h - 0.12), (0.58, 0.58, 0.24), 2)
        # Portico entablature lintel
        _create_box_part(bm, (0.5 * (bounds["min_x"] + bounds["max_x"]), col_y, base_z + col_h + 0.22), (bounds["width"] + 0.4, 0.72, 0.44), 2)

    if not bm.verts:
        bm.free()
        return []
    det_obj = _finalize_bmesh(bm, "Architectural_Details", collection, [mat_frame, mat_trim, mat_accent, mat_found], role="details")
    return [det_obj]
