"""Procedural Blender bmesh structural and detailing builders for Architecture Forge."""
from math import atan2, cos, pi, radians, sin, tan

import bpy
import bmesh
from mathutils import Vector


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
    z_top = max(max_ground + 0.15, base_depth)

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


def _wall_with_openings_bmesh(seg_len, thick, z0, z1, openings, mat_wall=0):
    """Build a solid pierced wall segment in local wall coords (u in [0, seg_len], v in [-thick/2, thick/2], z in [z0, z1])."""
    bm = bmesh.new()
    hv = thick * 0.5
    u_cuts = sorted({0.0, seg_len} | {o["u0"] for o in openings} | {o["u1"] for o in openings})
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

            bm_wall = _wall_with_openings_bmesh(seg_len, thick, z_cursor, z_cursor + fh, wall_openings)
            wall_obj = _finalize_bmesh(
                bm_wall,
                f"Wall_F{f_idx:02d}_E{w_idx:02d}",
                wall_col,
                [wall_mat],
                location=(p0.x, p0.y, 0.0),
                rotation_z=yaw,
                role="wall",
            )
            all_objs.append(wall_obj)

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


def build_roof(spec, footprint, materials, collection, top_z, quality="production"):
    """Build procedural roof (gable, hip, gambrel, mansard, flat, shed, curved, dome, tower, multi_section)."""
    arch = spec.data["architecture"]
    dims = spec.data["dimensions"]
    rtype = arch.get("roof_type", "gable")
    bounds = footprint["bounds"]
    pts = footprint["points"]
    overhang = float(arch.get("roof_overhang", 0.45))
    eave_t = float(arch.get("eave_thickness", 0.14))
    pitch_deg = float(dims.get("roof_pitch_deg", 34.0))
    w = bounds["width"]
    l = bounds["length"]
    cx = 0.5 * (bounds["min_x"] + bounds["max_x"])
    cy = 0.5 * (bounds["min_y"] + bounds["max_y"])
    roof_h = max(0.8, min(float(dims.get("roof_height", 2.6)), 0.5 * min(w, l) * tan(radians(max(12.0, min(68.0, pitch_deg))) ) + 0.8))

    mat_roof = materials["roof"]
    mat_trim = materials["trim"]
    mat_wall = materials["wall"]
    mat_found = materials["foundation"]
    mat_accent = materials["accent"]

    bm = bmesh.new()
    # Materials: 0=roof, 1=trim, 2=wall (gable infills), 3=foundation (chimney), 4=accent
    warnings = []
    hx, hy = w * 0.5 + overhang, l * 0.5 + overhang

    def _add_gable_block(bx, by, bw, bl, bh, ridge_along_y=True):
        rhx, rhy = bw * 0.5, bl * 0.5
        if ridge_along_y:
            # Ridge runs along Y axis (x = bx)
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

            # Roof slopes (top & underside)
            for verts, m_i in (
                ([t_fl, tr_f, tr_b, t_bl], 0),
                ([t_fr, t_br, tr_b, tr_f], 0),
                ([b_fl, b_bl, r_b, r_f], 1),
                ([b_fr, r_f, r_b, b_br], 1),
                ([b_fl, t_fl, t_bl, b_bl], 1),
                ([b_fr, b_br, t_br, t_fr], 1),
                ([b_fl, r_f, t_fl], 1),
                ([t_fl, r_f, tr_f], 1),
                ([r_f, b_fr, t_fr], 1),
                ([r_f, t_fr, tr_f], 1),
                ([b_bl, t_bl, r_b], 1),
                ([t_bl, tr_b, r_b], 1),
                ([r_b, t_br, b_br], 1),
                ([r_b, tr_b, t_br], 1),
            ):
                f = bm.faces.new(verts)
                f.material_index = m_i

            # Solid wall gable triangles inset inside overhang
            gx = rhx - overhang
            gy = rhy - overhang
            gt = float(dims["wall_thickness"])
            for end_y in (by - gy + gt * 0.5, by + gy - gt * 0.5):
                g_l = bm.verts.new((bx - gx, end_y - gt * 0.5, top_z))
                g_r = bm.verts.new((bx + gx, end_y - gt * 0.5, top_z))
                g_p = bm.verts.new((bx, end_y - gt * 0.5, top_z + bh))
                g_l2 = bm.verts.new((bx - gx, end_y + gt * 0.5, top_z))
                g_r2 = bm.verts.new((bx + gx, end_y + gt * 0.5, top_z))
                g_p2 = bm.verts.new((bx, end_y + gt * 0.5, top_z + bh))
                for fv in ([g_l, g_r, g_p], [g_r2, g_l2, g_p2], [g_l, g_p, g_p2, g_l2], [g_r, g_r2, g_p2, g_p], [g_l, g_l2, g_r2, g_r]):
                    f = bm.faces.new(fv)
                    f.material_index = 2
        else:
            b_fl = bm.verts.new((bx - rhx, by - rhy, top_z))
            b_fr = bm.verts.new((bx + rhx, by - rhy, top_z))
            b_br = bm.verts.new((bx + rhx, by + rhy, top_z))
            b_bl = bm.verts.new((bx - rhx, by + rhy, top_z))
            r_l = bm.verts.new((bx - rhx, by, top_z + bh))
            r_r = bm.verts.new((bx + rhx, by, top_z + bh))
            for fv, m_i in (
                ([b_fl, b_fr, r_r, r_l], 0),
                ([b_br, b_bl, r_l, r_r], 0),
                ([b_fl, r_l, b_bl], 2),
                ([b_fr, b_br, r_r], 2),
            ):
                f = bm.faces.new(fv)
                f.material_index = m_i

        # Ridge beam
        if ridge_along_y:
            _create_box_part(bm, (bx, by, top_z + bh + eave_t + 0.04), (0.20, bl + 0.2, 0.16), 1)
        else:
            _create_box_part(bm, (bx, by, top_z + bh + eave_t + 0.04), (bw + 0.2, 0.20, 0.16), 1)

    if rtype == "multi_section" or (rtype == "gable" and footprint.get("wings")):
        if footprint.get("wings"):
            for wing in footprint["wings"]:
                wx, wy = wing["center"]
                ww, wl = wing["width"] + overhang * 2.0, wing["length"] + overhang * 2.0
                _add_gable_block(wx, wy, ww, wl, roof_h * 0.9, ridge_along_y=(wl >= ww))
        else:
            _add_gable_block(cx, cy, w + overhang * 2.0, l + overhang * 2.0, roof_h, ridge_along_y=(l >= w))
    elif rtype == "gable":
        _add_gable_block(cx, cy, w + overhang * 2.0, l + overhang * 2.0, roof_h, ridge_along_y=(l >= w))
    elif rtype == "hip":
        # Hip roof over bounding footprint
        ridge_len = max(0.4, abs(l - w) * 0.8)
        if l >= w:
            p0 = (cx, cy - ridge_len * 0.5, top_z + roof_h)
            p1 = (cx, cy + ridge_len * 0.5, top_z + roof_h)
            c_pts = [(cx - hx, cy - hy, top_z), (cx + hx, cy - hy, top_z), (cx + hx, cy + hy, top_z), (cx - hx, cy + hy, top_z)]
            v = [bm.verts.new(p) for p in c_pts]
            vr0, vr1 = bm.verts.new(p0), bm.verts.new(p1)
            for fv in ([v[0], v[1], vr0], [v[1], v[2], vr1, vr0], [v[2], v[3], vr1], [v[3], v[0], vr0, vr1], [v[3], v[2], v[1], v[0]]):
                f = bm.faces.new(fv)
                f.material_index = 0
        else:
            p0 = (cx - ridge_len * 0.5, cy, top_z + roof_h)
            p1 = (cx + ridge_len * 0.5, cy, top_z + roof_h)
            c_pts = [(cx - hx, cy - hy, top_z), (cx + hx, cy - hy, top_z), (cx + hx, cy + hy, top_z), (cx - hx, cy + hy, top_z)]
            v = [bm.verts.new(p) for p in c_pts]
            vr0, vr1 = bm.verts.new(p0), bm.verts.new(p1)
            for fv in ([v[0], v[1], vr1, vr0], [v[1], v[2], vr1], [v[2], v[3], vr0, vr1], [v[3], v[0], vr0], [v[3], v[2], v[1], v[0]]):
                f = bm.faces.new(fv)
                f.material_index = 0
        _create_box_part(bm, (cx, cy, top_z - 0.04), (hx * 2.02, hy * 2.02, 0.10), 1)
    elif rtype in ("mansard", "gambrel"):
        # Lower steep skirt + upper shallow cap
        mid_z = top_z + roof_h * (0.62 if rtype == "mansard" else 0.55)
        inset = 0.65 if rtype == "mansard" else 0.52
        v_bot = [bm.verts.new(p) for p in ((cx - hx, cy - hy, top_z), (cx + hx, cy - hy, top_z), (cx + hx, cy + hy, top_z), (cx - hx, cy + hy, top_z))]
        mx, my = max(0.6, hx * inset), max(0.6, hy * inset)
        v_mid = [bm.verts.new(p) for p in ((cx - mx, cy - my, mid_z), (cx + mx, cy - my, mid_z), (cx + mx, cy + my, mid_z), (cx - mx, cy + my, mid_z))]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new([v_bot[i], v_bot[j], v_mid[j], v_mid[i]])
            f.material_index = 0
        if rtype == "mansard":
            f_top = bm.faces.new(v_mid)
            f_top.material_index = 0
            # Decorative mansard parapet trim
            _create_box_part(bm, (cx, cy, mid_z + 0.06), (mx * 2.04, my * 2.04, 0.12), 1)
        else:
            r0 = bm.verts.new((cx, cy - my, top_z + roof_h))
            r1 = bm.verts.new((cx, cy + my, top_z + roof_h))
            for fv in ([v_mid[0], r0, r1, v_mid[3]], [v_mid[1], v_mid[2], r1, r0], [v_mid[0], v_mid[1], r0], [v_mid[2], v_mid[3], r1]):
                f = bm.faces.new(fv)
                f.material_index = 0
        _create_box_part(bm, (cx, cy, top_z - 0.04), (hx * 2.02, hy * 2.02, 0.10), 1)
    elif rtype == "flat":
        # Modern flat roof slab + perimeter parapet walls
        _create_box_part(bm, (cx, cy, top_z + 0.14), (hx * 2.0, hy * 2.0, 0.28), 0)
        p_h = 0.55
        p_t = 0.24
        _create_box_part(bm, (cx, cy - hy + p_t * 0.5, top_z + 0.28 + p_h * 0.5), (hx * 2.0, p_t, p_h), 1)
        _create_box_part(bm, (cx, cy + hy - p_t * 0.5, top_z + 0.28 + p_h * 0.5), (hx * 2.0, p_t, p_h), 1)
        _create_box_part(bm, (cx - hx + p_t * 0.5, cy, top_z + 0.28 + p_h * 0.5), (p_t, hy * 2.0, p_h), 1)
        _create_box_part(bm, (cx + hx - p_t * 0.5, cy, top_z + 0.28 + p_h * 0.5), (p_t, hy * 2.0, p_h), 1)
    elif rtype == "shed":
        # Single-slope shed roof tilting from +Y high to -Y low
        v = [
            bm.verts.new((cx - hx, cy - hy, top_z)),
            bm.verts.new((cx + hx, cy - hy, top_z)),
            bm.verts.new((cx + hx, cy + hy, top_z + roof_h * 0.65)),
            bm.verts.new((cx - hx, cy + hy, top_z + roof_h * 0.65)),
        ]
        vt = [bm.verts.new((co.co.x, co.co.y, co.co.z + eave_t + 0.06)) for co in v]
        for fv, m_i in (
            ([vt[0], vt[1], vt[2], vt[3]], 0),
            ([v[3], v[2], v[1], v[0]], 1),
            ([v[0], v[1], vt[1], vt[0]], 1),
            ([v[1], v[2], vt[2], vt[1]], 2),
            ([v[2], v[3], vt[3], vt[2]], 1),
            ([v[3], v[0], vt[0], vt[3]], 2),
        ):
            f = bm.faces.new(fv)
            f.material_index = m_i
    elif rtype == "curved":
        # Barrel vault curved roof
        segs = 10
        for i in range(segs):
            a0 = pi * i / segs
            a1 = pi * (i + 1) / segs
            x0, z0 = cx - hx * cos(a0), top_z + roof_h * sin(a0)
            x1, z1 = cx - hx * cos(a1), top_z + roof_h * sin(a1)
            v0 = bm.verts.new((x0, cy - hy, z0))
            v1 = bm.verts.new((x1, cy - hy, z1))
            v2 = bm.verts.new((x1, cy + hy, z1))
            v3 = bm.verts.new((x0, cy + hy, z0))
            f = bm.faces.new([v0, v1, v2, v3])
            f.material_index = 0
        _create_box_part(bm, (cx, cy, top_z - 0.04), (hx * 2.02, hy * 2.02, 0.12), 1)
    elif rtype in ("dome", "tower"):
        from mathutils import Matrix
        if footprint["kind"] == "courtyard":
            warnings.append("Courtyard footprint with dome/tower roof requires a solid center support; using perimeter hip cap fallback.")
        # Drum + dome or conical spire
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
        # Finial spire
        _create_box_part(bm, (cx, cy, top_z + drum_h + (drum_r if rtype == "dome" else roof_h * 1.35) + 0.35), (0.12, 0.12, 0.8), 4)
        # Base roof deck over outer footprint
        _create_box_part(bm, (cx, cy, top_z + 0.08), (hx * 2.0, hy * 2.0, 0.16), 0)
    else:
        raise ValueError(f"Unsupported roof type: {rtype}")

    # Chimney (seated through roof)
    details_cfg = arch.get("details", {})
    if details_cfg.get("chimney") and rtype not in ("flat", "dome") and quality != "blockout":
        ch_x = cx + w * 0.26
        ch_y = cy + l * 0.20
        ch_h = roof_h + 1.15
        _create_box_part(bm, (ch_x, ch_y, top_z + ch_h * 0.5 - 0.2), (0.65, 0.65, ch_h), 3)
        _create_box_part(bm, (ch_x, ch_y, top_z + ch_h - 0.15), (0.82, 0.82, 0.18), 1)

    # Optional turret tower attached to corner
    if arch.get("tower"):
        t_cfg = arch["tower"]
        tr = float(t_cfg.get("radius", 1.45))
        th = float(t_cfg.get("height", top_z + roof_h + 2.2))
        tx, ty = bounds["min_x"] + tr * 0.65, bounds["min_y"] + tr * 0.65
        from mathutils import Matrix
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=tr, radius2=tr * 0.96, depth=th, matrix=Matrix.Translation((tx, ty, th * 0.5)))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=tr * 1.22, radius2=0.05, depth=tr * 2.1, matrix=Matrix.Translation((tx, ty, th + tr * 1.05)))

    # Roof tile/shingle ribs at production/cinematic tier
    if quality in ("production", "cinematic") and rtype in ("gable", "hip", "shed") and details_cfg.get("roof_trim", True):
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
        # Add subtle bracket corbels under roof eaves on front & back
        for px in (bounds["min_x"] + 0.5, 0.0, bounds["max_x"] - 0.5):
            for py in (bounds["min_y"] - 0.14, bounds["max_y"] + 0.14):
                _create_box_part(bm, (px, py, top_z - 0.18), (0.14, 0.26, 0.28), 0)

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
