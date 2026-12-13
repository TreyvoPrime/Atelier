"""Procedural Blender bmesh room geometry engine: floors, dual-sided walls, openings, ceilings, trim, and stairs."""
from math import atan2, cos, pi, radians, sin

import bpy
import bmesh
from mathutils import Vector

from forge.components import _assign_box_uvs, _create_box_part, _finalize_bmesh, _wall_with_openings_bmesh
from interior.spec import stable_entity_id
from interior.styles import apply_narrative_to_color, resolve_interior_style
from studio.art_direction import resolve_profile
from studio.material_studio import create_material


def _soften_interior_bump(mat, max_strength=0.06):
    """Prevent coarse outdoor rock noise bump from creating sandpaper speckles on interior plaster/floors."""
    if mat and mat.use_nodes and mat.node_tree:
        for node in mat.node_tree.nodes:
            if node.type == "BUMP":
                node.inputs["Strength"].default_value = min(float(node.inputs["Strength"].default_value), max_strength)


def build_interior_materials(spec, art_profile=None):
    """Build Style- and Art-Direction-aware interior materials (global + per-room overrides)."""
    ident = spec.data["identity"]
    iid = ident["id"]
    style = resolve_interior_style(ident["style_profile"])
    profile = resolve_profile(art_profile or ident.get("art_direction", "stylized_fantasy"))
    narrative = ident.get("narrative_context", "neutral")
    overrides = spec.data["appearance"].get("material_overrides", {})

    mats = {}
    all_slots = dict(style["materials"])
    # Support global slot overrides like {"floor": {"class": "stone", "color": ...}}
    for key, val in overrides.items():
        if isinstance(val, dict) and "class" in val and key in all_slots:
            all_slots[key] = val

    for slot, cfg in all_slots.items():
        col = apply_narrative_to_color(cfg.get("color", [0.6, 0.6, 0.6, 1.0]), narrative)
        mat_name = f"{iid} | Int_{cfg.get('name', slot)}"
        mat = create_material(mat_name, mat_class=cfg.get("class", "stone"), base_color=col, profile=profile)
        _soften_interior_bump(mat)
        mats[slot] = mat

    # Ensure glass material exists for windows & screens
    mats["glass"] = create_material(f"{iid} | Int_WindowGlass", "glass", (0.20, 0.34, 0.44, 1.0), profile)
    mats["emissive_warm"] = create_material(f"{iid} | Int_PracticalWarm", "emissive", (1.0, 0.78, 0.44, 1.0), profile, overrides={"emission": 4.2})
    mats["emissive_cool"] = create_material(f"{iid} | Int_PracticalCool", "emissive", (0.62, 0.88, 1.0, 1.0), profile, overrides={"emission": 3.8})

    # Per-room custom materials (e.g. room_overrides = {"f00_r01_kitchen": {"floor": ...}})
    room_mats = {}
    for key, val in overrides.items():
        if isinstance(val, dict) and "class" not in val:
            rm = {}
            for sub_slot, sub_cfg in val.items():
                if isinstance(sub_cfg, dict) and "class" in sub_cfg:
                    scol = apply_narrative_to_color(sub_cfg.get("color", [0.6, 0.6, 0.6, 1.0]), narrative)
                    mname = f"{iid} | {key}_{sub_cfg.get('name', sub_slot)}"
                    rm[sub_slot] = create_material(mname, mat_class=sub_cfg["class"], base_color=scol, profile=profile)
            if rm:
                room_mats[key] = rm
    return mats, room_mats


def _room_mat(mats, room_mats, room_id, slot):
    if room_id in room_mats and slot in room_mats[room_id]:
        return room_mats[room_id][slot]
    return mats[slot]


def _tag_obj(obj, entity_id, role, floor_index, room_id=None, wall_id=None):
    obj["atelier_entity_id"] = entity_id
    obj["atelier_interior_role"] = role
    obj["atelier_floor_index"] = int(floor_index)
    if room_id is not None:
        obj["atelier_room_id"] = str(room_id)
    if wall_id is not None:
        obj["atelier_wall_id"] = str(wall_id)
    return obj


def _build_floor_with_voids(bm, bnd, z_bot, z_top, voids, mat_index=0):
    """Build floor or flat ceiling prism subdivided around rectangular stairwell/atrium voids."""
    xs = sorted({bnd["min_x"], bnd["max_x"]} | {max(bnd["min_x"], min(bnd["max_x"], v["min_x"])) for v in voids} | {max(bnd["min_x"], min(bnd["max_x"], v["max_x"])) for v in voids})
    ys = sorted({bnd["min_y"], bnd["max_y"]} | {max(bnd["min_y"], min(bnd["max_y"], v["min_y"])) for v in voids} | {max(bnd["min_y"], min(bnd["max_y"], v["max_y"])) for v in voids})
    cz = 0.5 * (z_bot + z_top)
    hz = max(0.02, z_top - z_bot)
    for ix in range(len(xs) - 1):
        xa, xb = xs[ix], xs[ix + 1]
        if xb - xa < 0.02:
            continue
        xc = 0.5 * (xa + xb)
        for iy in range(len(ys) - 1):
            ya, yb = ys[iy], ys[iy + 1]
            if yb - ya < 0.02:
                continue
            yc = 0.5 * (ya + yb)
            if any(v["min_x"] < xc < v["max_x"] and v["min_y"] < yc < v["max_y"] for v in voids):
                continue
            _create_box_part(bm, (xc, yc, cz), (xb - xa, yb - ya, hz), mat_index)


def _build_ceiling_mesh(floor_plan, style, mats, collection, iid, quality):
    """Generate configurable ceiling geometry (flat, vaulted, sloped, exposed_beams, coffered, suspended, scifi_ribbed)."""
    f_idx = floor_plan["floor_index"]
    ceil_z = floor_plan["elevation_z"] + floor_plan["ceiling_height"]
    bnd = floor_plan["bounds"]
    voids = floor_plan["voids"]
    ctype = floor_plan.get("ceiling_type", style["ceiling_type"])
    cx = 0.5 * (bnd["min_x"] + bnd["max_x"])
    cy = 0.5 * (bnd["min_y"] + bnd["max_y"])
    w, l = bnd["width"], bnd["length"]

    bm = bmesh.new()
    # Slot 0 = ceiling, Slot 1 = trim
    _build_floor_with_voids(bm, bnd, ceil_z, ceil_z + 0.14, voids, mat_index=0)

    if quality != "blockout":
        if ctype == "exposed_beams":
            n_beams = max(2, int(l / 2.2))
            for i in range(1, n_beams):
                by = bnd["min_y"] + i * (l / n_beams)
                _create_box_part(bm, (cx, by, ceil_z - 0.10), (w - 0.06, 0.18, 0.20), 1)
        elif ctype == "coffered":
            nx, ny = max(2, int(w / 2.6)), max(2, int(l / 2.6))
            for i in range(1, nx):
                bx = bnd["min_x"] + i * (w / nx)
                _create_box_part(bm, (bx, cy, ceil_z - 0.07), (0.14, l - 0.06, 0.14), 1)
            for j in range(1, ny):
                by = bnd["min_y"] + j * (l / ny)
                _create_box_part(bm, (cx, by, ceil_z - 0.07), (w - 0.06, 0.14, 0.14), 1)
        elif ctype == "vaulted":
            segs = 6
            arch_h = min(0.85, w * 0.14)
            for i in range(segs):
                a0 = pi * i / segs
                a1 = pi * (i + 1) / segs
                x0 = cx - w * 0.48 * cos(a0)
                x1 = cx - w * 0.48 * cos(a1)
                z0 = ceil_z - 0.05 + arch_h * sin(a0)
                z1 = ceil_z - 0.05 + arch_h * sin(a1)
                v0 = bm.verts.new((x0, bnd["min_y"], z0))
                v1 = bm.verts.new((x1, bnd["min_y"], z1))
                v2 = bm.verts.new((x1, bnd["max_y"], z1))
                v3 = bm.verts.new((x0, bnd["max_y"], z0))
                f = bm.faces.new([v0, v3, v2, v1])
                f.material_index = 0
        elif ctype == "sloped":
            pitch = 0.55
            v = [
                bm.verts.new((bnd["min_x"], bnd["min_y"], ceil_z - 0.15)),
                bm.verts.new((bnd["max_x"], bnd["min_y"], ceil_z - 0.15)),
                bm.verts.new((bnd["max_x"], bnd["max_y"], ceil_z + pitch)),
                bm.verts.new((bnd["min_x"], bnd["max_y"], ceil_z + pitch)),
            ]
            f = bm.faces.new(list(reversed(v)))
            f.material_index = 0
        elif ctype == "suspended":
            grid_n = max(2, int(w / 1.8))
            for i in range(1, grid_n):
                gx = bnd["min_x"] + i * (w / grid_n)
                _create_box_part(bm, (gx, cy, ceil_z - 0.04), (0.04, l - 0.06, 0.06), 1)
        elif ctype == "scifi_ribbed":
            n_ribs = max(3, int(l / 1.6))
            for i in range(1, n_ribs):
                ry = bnd["min_y"] + i * (l / n_ribs)
                _create_box_part(bm, (cx, ry, ceil_z - 0.09), (w - 0.1, 0.22, 0.18), 1)
                _create_box_part(bm, (cx, ry, ceil_z - 0.18), (w * 0.65, 0.08, 0.03), 2)

    obj = _finalize_bmesh(
        bm,
        f"Ceiling_F{f_idx:02d}_{ctype}",
        collection,
        [mats["ceiling"], mats["trim"], mats["emissive_cool"]],
        role="ceiling",
    )
    _tag_obj(obj, stable_entity_id(iid, f"ceiling/f{f_idx:02d}"), "ceiling", f_idx)
    return obj


def _build_dual_material_partition(part, z0, z1, mats, room_mats, collection, trim_style, iid, quality):
    """Build an interior wall with distinct left-room / right-room materials, doorways, frames, hinged door leaves, and baseboards."""
    p0 = Vector((part["p0"][0], part["p0"][1], 0.0))
    p1 = Vector((part["p1"][0], part["p1"][1], 0.0))
    delta = p1 - p0
    seg_len = delta.length
    if seg_len < 0.2:
        return []
    yaw = atan2(delta.y, delta.x)
    thick = float(part["thickness"])

    open_rects = []
    for op in part.get("openings", []):
        uc = float(op["u_center"])
        hw = float(op["width"]) * 0.5
        open_rects.append({"u0": max(0.08, uc - hw), "u1": min(seg_len - 0.08, uc + hw), "z0": z0, "z1": min(z1 - 0.18, z0 + op["height"]), "op": op})

    bm = _wall_with_openings_bmesh(seg_len, thick, z0, z1, open_rects, mat_wall=0)
    # Assign separate materials by face normal direction: -Y = left_room (slot 0), +Y = right_room (slot 1), jambs = slot 2
    for f in bm.faces:
        if f.normal.y < -0.5:
            f.material_index = 0
        elif f.normal.y > 0.5:
            f.material_index = 1
        else:
            f.material_index = 2

    # Baseboards & wainscoting trim along solid intervals
    if quality != "blockout":
        intervals = []
        cuts = sorted({0.0, seg_len} | {r["u0"] for r in open_rects} | {r["u1"] for r in open_rects})
        for i in range(len(cuts) - 1):
            ua, ub = cuts[i], cuts[i + 1]
            uc = 0.5 * (ua + ub)
            if ub - ua > 0.08 and not any(r["u0"] <= uc <= r["u1"] for r in open_rects):
                intervals.append((ua, ub))
        for ua, ub in intervals:
            uc = 0.5 * (ua + ub)
            span = ub - ua
            for side in (-1, 1):
                _create_box_part(bm, (uc, side * (thick * 0.5 + 0.014), z0 + 0.075), (span, 0.028, 0.15), 2)
                if quality in ("production", "cinematic") and trim_style in ("wainscot", "cornice_gilt", "bulkhead_rib"):
                    _create_box_part(bm, (uc, side * (thick * 0.5 + 0.012), z0 + 0.95), (span, 0.024, 0.06), 2)

    mat_left = _room_mat(mats, room_mats, part["left_room"], "wall")
    mat_right = _room_mat(mats, room_mats, part["right_room"], "wall")
    obj = _finalize_bmesh(
        bm,
        f"IntWall_{part['wall_id']}",
        collection,
        [mat_left, mat_right, mats["trim"]],
        location=(p0.x, p0.y, 0.0),
        rotation_z=yaw,
        role="partition_wall",
    )
    _tag_obj(obj, part["entity_id"], "partition_wall", part["floor_index"], wall_id=part["wall_id"])
    created = [obj]

    # Door casing + hinged leaf + handle for each interior doorway
    for r in open_rects:
        op = r["op"]
        uc = float(op["u_center"])
        w_d = r["u1"] - r["u0"]
        h_d = r["z1"] - r["z0"]
        zc = 0.5 * (r["z0"] + r["z1"])
        ft = 0.07

        bm_frame = bmesh.new()
        _create_box_part(bm_frame, (uc - w_d * 0.5 + ft * 0.5, 0.0, zc), (ft, thick + 0.06, h_d), 0)
        _create_box_part(bm_frame, (uc + w_d * 0.5 - ft * 0.5, 0.0, zc), (ft, thick + 0.06, h_d), 0)
        _create_box_part(bm_frame, (uc, 0.0, r["z1"] - ft * 0.5), (w_d + 0.08, thick + 0.07, ft), 0)
        fr_obj = _finalize_bmesh(
            bm_frame,
            f"DoorFrame_{op['id']}",
            collection,
            [mats["trim"]],
            location=(p0.x, p0.y, 0.0),
            rotation_z=yaw,
            role="door_frame",
        )
        _tag_obj(fr_obj, op["entity_id"], "door_frame", part["floor_index"], wall_id=part["wall_id"])
        created.append(fr_obj)

        # Hinged door panel rotated by open_ratio * 82 deg
        leaf_w = max(0.4, w_d - ft * 2.0)
        bm_leaf = bmesh.new()
        _create_box_part(bm_leaf, (leaf_w * 0.5, 0.0, zc), (leaf_w, 0.045, h_d - ft), 0)
        if quality != "blockout":
            _create_box_part(bm_leaf, (leaf_w * 0.85, 0.0, z0 + 1.02), (0.05, 0.09, 0.14), 1)
        hinge_local = Vector((uc - w_d * 0.5 + ft, 0.0, 0.0))
        hinge_local.rotate_z(yaw) if hasattr(hinge_local, "rotate_z") else None
        hx = p0.x + (uc - w_d * 0.5 + ft) * cos(yaw)
        hy = p0.y + (uc - w_d * 0.5 + ft) * sin(yaw)
        swing = float(op.get("open_ratio", 0.65)) * radians(82.0)
        leaf_obj = _finalize_bmesh(
            bm_leaf,
            f"DoorLeaf_{op['id']}",
            collection,
            [mats["door"], mats["metal"]],
            location=(hx, hy, 0.0),
            rotation_z=yaw + swing,
            role="door_leaf",
        )
        leaf_obj["atelier_door_open_ratio"] = float(op.get("open_ratio", 0.65))
        _tag_obj(leaf_obj, stable_entity_id(part["entity_id"], f"leaf/{op['id']}"), "door_leaf", part["floor_index"], wall_id=part["wall_id"])
        created.append(leaf_obj)

    return created


def _build_perimeter_shell_walls(floor_plan, spec, style, mats, collection, is_shell_mode, quality):
    """Build interior enclosure walls (standalone full walls, or thin interior window casings when ArchitectureForge owns shell)."""
    f_idx = floor_plan["floor_index"]
    z0 = floor_plan["elevation_z"]
    ceil_h = floor_plan["ceiling_height"]
    z1 = z0 + ceil_h
    pts = floor_plan["footprint"]
    n_edges = len(pts)
    ext_t = float(spec.data["geometry"]["exterior_wall_thickness"])
    openings = [o for o in floor_plan["openings"] if o["wall_id"] == "perimeter"]
    iid = spec.data["identity"]["id"]
    created = []

    if is_shell_mode:
        # ArchitectureForge already created the structural shell walls & pierced exterior openings.
        # Add clean interior window sills & casings inside those synchronized exterior window apertures!
        if quality == "blockout":
            return created
        bm = bmesh.new()
        for op in openings:
            if op["kind"] != "window":
                continue
            wx, wy, wz = op["world_center"]
            nx, ny = op["normal"][0], op["normal"][1]
            # Sill shelf inside the room
            _create_box_part(bm, (wx - nx * 0.08, wy - ny * 0.08, op["sill_z"] + 0.03), (max(0.28, abs(ny) * op["width"] + 0.14), max(0.28, abs(nx) * op["width"] + 0.14), 0.06), 0)
        if len(bm.verts) > 0:
            sills = _finalize_bmesh(bm, f"IntWindowSills_F{f_idx:02d}", collection, [mats["trim"]], role="window_trim")
            _tag_obj(sills, stable_entity_id(iid, f"window_sills/f{f_idx:02d}"), "window_trim", f_idx)
            created.append(sills)
        else:
            bm.free()
        return created

    # Standalone interior mode: build complete pierced perimeter walls with windows, exterior entrance, and glass
    for e_idx in range(n_edges):
        p0 = Vector((pts[e_idx][0], pts[e_idx][1], 0.0))
        p1 = Vector((pts[(e_idx + 1) % n_edges][0], pts[(e_idx + 1) % n_edges][1], 0.0))
        delta = p1 - p0
        seg_len = delta.length
        if seg_len < 0.2:
            continue
        yaw = atan2(delta.y, delta.x)
        tangent = delta.normalized()

        edge_open_rects = []
        for op in openings:
            wx, wy, _ = op["world_center"]
            rel = Vector((wx - p0.x, wy - p0.y, 0.0))
            perp = abs(rel.x * (-tangent.y) + rel.y * tangent.x)
            u = rel.dot(tangent)
            if perp < 0.45 and 0.15 < u < seg_len - 0.15:
                hw = float(op["width"]) * 0.5
                uz0 = float(op["sill_z"])
                uz1 = min(z1 - 0.2, uz0 + float(op["height"]))
                edge_open_rects.append({"u0": max(0.15, u - hw), "u1": min(seg_len - 0.15, u + hw), "z0": uz0, "z1": uz1, "op": op})

        bm = _wall_with_openings_bmesh(seg_len, ext_t, z0, z1, edge_open_rects, mat_wall=0)
        wall_obj = _finalize_bmesh(
            bm,
            f"ExtShellWall_F{f_idx:02d}_E{e_idx:02d}",
            collection,
            [mats["wall"]],
            location=(p0.x, p0.y, 0.0),
            rotation_z=yaw,
            role="shell_wall",
        )
        _tag_obj(wall_obj, stable_entity_id(iid, f"shell_wall/f{f_idx:02d}/e{e_idx:02d}"), "shell_wall", f_idx)
        created.append(wall_obj)

        if edge_open_rects:
            bm_op = bmesh.new()
            for r in edge_open_rects:
                uc = 0.5 * (r["u0"] + r["u1"])
                ow = r["u1"] - r["u0"]
                oh = r["z1"] - r["z0"]
                zc = 0.5 * (r["z0"] + r["z1"])
                ft = 0.075
                _create_box_part(bm_op, (uc - ow * 0.5 + ft * 0.5, 0.0, zc), (ft, ext_t + 0.04, oh), 0)
                _create_box_part(bm_op, (uc + ow * 0.5 - ft * 0.5, 0.0, zc), (ft, ext_t + 0.04, oh), 0)
                _create_box_part(bm_op, (uc, 0.0, r["z1"] - ft * 0.5), (ow + 0.06, ext_t + 0.05, ft), 0)
                if r["op"]["kind"] == "window":
                    _create_box_part(bm_op, (uc, 0.0, r["z0"] + 0.03), (ow + 0.12, ext_t + 0.14, 0.06), 0)
                    _create_box_part(bm_op, (uc, 0.0, zc), (ow - ft * 1.6, 0.03, oh - ft * 1.4), 1)
                else:
                    _create_box_part(bm_op, (uc, 0.03, zc), (ow - ft * 1.6, 0.05, oh - ft), 2)
            op_obj = _finalize_bmesh(
                bm_op,
                f"ExtShellOpenings_F{f_idx:02d}_E{e_idx:02d}",
                collection,
                [mats["trim"], mats["glass"], mats["door"]],
                location=(p0.x, p0.y, 0.0),
                rotation_z=yaw,
                role="shell_openings",
            )
            _tag_obj(op_obj, stable_entity_id(iid, f"shell_openings/f{f_idx:02d}/e{e_idx:02d}"), "shell_openings", f_idx)
            created.append(op_obj)
    return created


def _build_interior_stairs(spec, floor_plans, mats, collection, is_shell_mode, quality):
    """Build vertical stairs/elevators (skipped in shell mode if ArchitectureForge already generated interior stairs)."""
    if is_shell_mode or len(floor_plans) < 2 or quality == "blockout":
        return []
    stairs_cfg = spec.data["layout"].get("stairs", [])
    if not stairs_cfg:
        # Synthesize interior staircase automatically for multi-story standalone interiors
        fp0 = floor_plans[0]
        sx = fp0["bounds"]["max_x"] - 1.3
        sy = fp0["bounds"]["min_y"] + 0.8
        stairs_cfg = [{"from_floor": i, "to_floor": i + 1, "world_base": [sx, sy, floor_plans[i]["elevation_z"]], "exterior": False} for i in range(len(floor_plans) - 1)]

    iid = spec.data["identity"]["id"]
    bm = bmesh.new()
    for st in stairs_cfg:
        if st.get("exterior"):
            continue
        f0 = int(st.get("from_floor", 0))
        f1 = int(st.get("to_floor", f0 + 1))
        if f0 >= len(floor_plans) or f1 >= len(floor_plans):
            continue
        z0 = floor_plans[f0]["elevation_z"]
        z1 = floor_plans[f1]["elevation_z"]
        fh = max(1.5, z1 - z0)
        wb = st.get("world_base", [0.0, 0.0, z0])
        if st.get("vertical_kind") == "elevator":
            _create_box_part(bm, (wb[0], wb[1], z0 + fh * 0.5), (1.35, 1.35, fh), 1)
            continue
        risers = max(6, int(round(fh / 0.21)))
        dz = fh / risers
        tread_d = 0.25
        for r in range(risers):
            _create_box_part(bm, (wb[0], wb[1] + r * tread_d, z0 + (r + 0.5) * dz), (0.95, tread_d, 0.09), 0)
        # Safety railing
        _create_box_part(bm, (wb[0] - 0.45, wb[1] + risers * tread_d * 0.5, z0 + fh * 0.5 + 0.45), (0.05, risers * tread_d, 0.05), 1)

    if not bm.verts:
        bm.free()
        return []
    obj = _finalize_bmesh(bm, f"IntStairs_{iid}", collection, [mats["trim"], mats["metal"]], role="stairs")
    _tag_obj(obj, stable_entity_id(iid, "stairs"), "stairs", 0)
    return [obj]


def build_interior_architecture(spec, floor_plans, collections, mats, room_mats):
    """Construct editable floors, dual-sided partition walls, shell/window casings, ceilings, and stairs."""
    ident = spec.data["identity"]
    iid = ident["id"]
    style = resolve_interior_style(ident["style_profile"])
    quality = spec.data["appearance"].get("quality_tier", "production")
    is_shell_mode = spec.data["layout"].get("mode") == "shell"
    created = {"floors": [], "walls": [], "ceilings": [], "openings": [], "stairs": []}

    for fp in floor_plans:
        f_idx = fp["floor_index"]
        z0 = fp["elevation_z"]
        z1 = z0 + fp["ceiling_height"]
        slab_t = fp["slab_thickness"]

        # 1. Per-room finished floor tiles/boards (respecting floor slab voids + room-specific materials!)
        for room in fp["rooms"]:
            bm_fl = bmesh.new()
            _build_floor_with_voids(bm_fl, room["bounds"], z0 - slab_t * 0.35, z0 + 0.02, fp["voids"], mat_index=0)
            fl_mat = _room_mat(mats, room_mats, room["id"], "floor")
            fl_obj = _finalize_bmesh(bm_fl, f"Floor_{room['id']}", collections["shell"], [fl_mat], role="room_floor")
            _tag_obj(fl_obj, stable_entity_id(iid, f"floor/{room['id']}"), "room_floor", f_idx, room_id=room["id"])
            created["floors"].append(fl_obj)

        # 2. Ceilings
        ceil_obj = _build_ceiling_mesh(fp, style, mats, collections["ceilings"], iid, quality)
        created["ceilings"].append(ceil_obj)

        # 3. Perimeter walls (or interior window trims if shell mode)
        shell_objs = _build_perimeter_shell_walls(fp, spec, style, mats, collections["shell"], is_shell_mode, quality)
        created["walls"].extend(shell_objs)

        # 4. Shared interior dual-sided partitions + doorways
        for part in fp["partitions"]:
            p_objs = _build_dual_material_partition(part, z0, z1, mats, room_mats, collections["partitions"], style["trim_style"], iid, quality)
            for po in p_objs:
                if po.get("atelier_interior_role") in ("door_frame", "door_leaf"):
                    created["openings"].append(po)
                else:
                    created["walls"].append(po)

        # 5. Architectural accent columns in large/monumental rooms
        if quality != "blockout" and (ident["category"] in ("monumental", "civic") or style.get("trim_style") == "cornice_gilt"):
            for room in fp["rooms"]:
                if room["area_m2"] >= 18.0:
                    rb = room["bounds"]
                    bm_col = bmesh.new()
                    inset = 0.55
                    for cx, cy in (
                        (rb["min_x"] + inset, rb["min_y"] + inset),
                        (rb["max_x"] - inset, rb["min_y"] + inset),
                        (rb["max_x"] - inset, rb["max_y"] - inset),
                        (rb["min_x"] + inset, rb["max_y"] - inset),
                    ):
                        _create_box_part(bm_col, (cx, cy, z0 + 0.12), (0.36, 0.36, 0.24), 0)
                        _create_box_part(bm_col, (cx, cy, z0 + fp["ceiling_height"] * 0.5), (0.24, 0.24, fp["ceiling_height"] - 0.36), 0)
                        _create_box_part(bm_col, (cx, cy, z1 - 0.12), (0.38, 0.38, 0.22), 1)
                    col_obj = _finalize_bmesh(bm_col, f"Columns_{room['id']}", collections["details"], [mats["wall"], mats["trim"]], role="columns")
                    _tag_obj(col_obj, stable_entity_id(iid, f"columns/{room['id']}"), "columns", f_idx, room_id=room["id"])
                    created["walls"].append(col_obj)

    created["stairs"].extend(_build_interior_stairs(spec, floor_plans, mats, collections["stairs"], is_shell_mode, quality))
    return created
