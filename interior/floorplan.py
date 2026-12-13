"""Procedural & Constraint-Based Floor Plan Engine, Shared Partition Merging, Connectivity, and Manual Editor."""
from copy import deepcopy
from math import dist
from random import Random

from interior.spec import RoomConnectivityGraph, stable_entity_id
from interior.styles import resolve_interior_style


CATEGORY_ROOM_PROGRAMS = {
    "residential": [
        {"role": "living_room", "name": "Living Hall", "weight": 0.42, "public": True, "needs_window": True, "acoustic": "balanced"},
        {"role": "kitchen", "name": "Kitchen", "weight": 0.26, "public": True, "needs_window": True, "acoustic": "reflective"},
        {"role": "bedroom", "name": "Bedroom", "weight": 0.32, "public": False, "needs_window": True, "acoustic": "absorptive"},
    ],
    "commercial": [
        {"role": "shop_hall", "name": "Main Hall & Counter", "weight": 0.62, "public": True, "needs_window": True, "acoustic": "reflective"},
        {"role": "storage", "name": "Cellar Storeroom", "weight": 0.22, "public": False, "needs_window": False, "acoustic": "enclosed_small"},
        {"role": "office", "name": "Proprietor Study", "weight": 0.16, "public": False, "needs_window": True, "acoustic": "balanced"},
    ],
    "hospital": [
        {"role": "reception", "name": "Triage Lobby", "weight": 0.28, "public": True, "needs_window": True, "acoustic": "reflective"},
        {"role": "corridor", "name": "Central Ward Corridor", "weight": 0.18, "public": True, "needs_window": False, "acoustic": "reflective"},
        {"role": "ward", "name": "Patient Ward A", "weight": 0.27, "public": False, "needs_window": True, "acoustic": "absorptive"},
        {"role": "ward", "name": "Treatment Bay B", "weight": 0.27, "public": False, "needs_window": True, "acoustic": "absorptive"},
    ],
    "school": [
        {"role": "foyer", "name": "Entry Commons", "weight": 0.22, "public": True, "needs_window": True, "acoustic": "reflective"},
        {"role": "corridor", "name": "Academic Corridor", "weight": 0.18, "public": True, "needs_window": False, "acoustic": "reflective"},
        {"role": "classroom", "name": "Lecture Room A", "weight": 0.30, "public": True, "needs_window": True, "acoustic": "balanced"},
        {"role": "library", "name": "Study Archive", "weight": 0.30, "public": True, "needs_window": True, "acoustic": "dry"},
    ],
    "office": [
        {"role": "reception", "name": "Reception", "weight": 0.22, "public": True, "needs_window": True, "acoustic": "balanced"},
        {"role": "corridor", "name": "Hallway", "weight": 0.16, "public": True, "needs_window": False, "acoustic": "absorptive"},
        {"role": "office", "name": "Executive Office", "weight": 0.30, "public": False, "needs_window": True, "acoustic": "dry"},
        {"role": "conference", "name": "Meeting Room", "weight": 0.32, "public": True, "needs_window": True, "acoustic": "absorptive"},
    ],
    "civic": [
        {"role": "great_hall", "name": "Assembly Hall", "weight": 0.56, "public": True, "needs_window": True, "acoustic": "open_hall"},
        {"role": "archive", "name": "Records Chamber", "weight": 0.24, "public": False, "needs_window": True, "acoustic": "dry"},
        {"role": "office", "name": "Magistrate Office", "weight": 0.20, "public": False, "needs_window": True, "acoustic": "balanced"},
    ],
    "monumental": [
        {"role": "throne_hall", "name": "Grand Audience Hall", "weight": 0.58, "public": True, "needs_window": True, "acoustic": "reverberant"},
        {"role": "dining_hall", "name": "Banquet Wing", "weight": 0.24, "public": True, "needs_window": True, "acoustic": "reverberant"},
        {"role": "anteroom", "name": "Royal Guard Anteroom", "weight": 0.18, "public": False, "needs_window": False, "acoustic": "reflective"},
    ],
    "industrial": [
        {"role": "workshop", "name": "Production Floor", "weight": 0.65, "public": True, "needs_window": True, "acoustic": "reflective"},
        {"role": "storage", "name": "Parts Bay", "weight": 0.20, "public": False, "needs_window": False, "acoustic": "reflective"},
        {"role": "office", "name": "Foreman Booth", "weight": 0.15, "public": False, "needs_window": True, "acoustic": "enclosed_small"},
    ],
    "scifi": [
        {"role": "bridge", "name": "Command Bridge", "weight": 0.36, "public": True, "needs_window": True, "acoustic": "enclosed_small"},
        {"role": "corridor", "name": "Bulkhead Spine", "weight": 0.18, "public": True, "needs_window": False, "acoustic": "reflective"},
        {"role": "lab", "name": "Engineering Bay", "weight": 0.24, "public": False, "needs_window": False, "acoustic": "reflective"},
        {"role": "cabin", "name": "Crew Quarters", "weight": 0.22, "public": False, "needs_window": True, "acoustic": "dry"},
    ],
    "custom": [
        {"role": "living_room", "name": "Main Space", "weight": 1.0, "public": True, "needs_window": True, "acoustic": "balanced"},
    ],
}

UPPER_FLOOR_PROGRAMS = {
    "residential": [
        {"role": "hallway", "name": "Upper Landing", "weight": 0.22, "public": True, "needs_window": False, "acoustic": "balanced"},
        {"role": "bedroom", "name": "Master Bedroom", "weight": 0.42, "public": False, "needs_window": True, "acoustic": "absorptive"},
        {"role": "study", "name": "Private Study", "weight": 0.36, "public": False, "needs_window": True, "acoustic": "dry"},
    ],
    "commercial": [
        {"role": "hallway", "name": "Inn Corridor", "weight": 0.22, "public": True, "needs_window": False, "acoustic": "balanced"},
        {"role": "bedroom", "name": "Guest Suite A", "weight": 0.39, "public": False, "needs_window": True, "acoustic": "absorptive"},
        {"role": "bedroom", "name": "Guest Suite B", "weight": 0.39, "public": False, "needs_window": True, "acoustic": "absorptive"},
    ],
}


def _footprint_bounds(points):
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    return {"min_x": min(xs), "max_x": max(xs), "min_y": min(ys), "max_y": max(ys), "width": max(xs) - min(xs), "length": max(ys) - min(ys)}


def _room_from_rect(interior_id, floor_index, room_idx, role, name, x0, y0, x1, y1, acoustic="balanced", ceiling_height=3.0, intentionally_disconnected=False):
    rid = f"f{floor_index:02d}_r{room_idx:02d}_{role}"
    area = max(0.0, (x1 - x0) * (y1 - y0))
    return {
        "id": rid,
        "entity_id": stable_entity_id(interior_id, f"room/{rid}"),
        "floor_index": floor_index,
        "role": role,
        "name": name,
        "bounds": {
            "min_x": round(x0, 4),
            "max_x": round(x1, 4),
            "min_y": round(y0, 4),
            "max_y": round(y1, 4),
            "width": round(x1 - x0, 4),
            "length": round(y1 - y0, 4),
        },
        "polygon": [[round(x0, 4), round(y0, 4)], [round(x1, 4), round(y0, 4)], [round(x1, 4), round(y1, 4)], [round(x0, 4), round(y1, 4)]],
        "center": [round(0.5 * (x0 + x1), 4), round(0.5 * (y0 + y1), 4)],
        "area_m2": round(area, 3),
        "ceiling_height": round(float(ceiling_height), 3),
        "acoustic_profile": acoustic,
        "intentionally_disconnected": bool(intentionally_disconnected),
    }


def _subdivide_spatial_layout(bounds, specs_list, category, floor_index, interior_id, ceiling_height, corridor_w=1.45):
    """Subdivide interior bounds structurally by building topology (corridor spine vs open/clustered)."""
    x0, x1 = bounds["min_x"], bounds["max_x"]
    y0, y1 = bounds["min_y"], bounds["max_y"]
    w, l = x1 - x0, y1 - y0
    rooms = []

    if len(specs_list) == 1 or w < 3.6 or l < 3.4:
        r_cfg = specs_list[0]
        rooms.append(_room_from_rect(interior_id, floor_index, 0, r_cfg["role"], r_cfg["name"], x0, y0, x1, y1, r_cfg.get("acoustic", "balanced"), ceiling_height))
        return rooms

    # Institutional, hospital, school, office, scifi, and upper residential/inn floors use a clear circulation spine!
    has_spine = any(r["role"] in ("corridor", "hallway") for r in specs_list) or category in ("hospital", "school", "office", "scifi")
    if has_spine and w >= 5.2 and l >= 4.4:
        front_spec = next((r for r in specs_list if r["role"] in ("reception", "foyer", "bridge")), None)
        spine_spec = next((r for r in specs_list if r["role"] in ("corridor", "hallway")), specs_list[0])
        wing_specs = [r for r in specs_list if r not in (front_spec, spine_spec)]

        idx = 0
        body_y0 = y0
        if front_spec is not None:
            f_depth = max(2.1, min(l * 0.34, l * front_spec.get("weight", 0.25)))
            rooms.append(_room_from_rect(interior_id, floor_index, idx, front_spec["role"], front_spec["name"], x0, y0, x1, y0 + f_depth, front_spec.get("acoustic", "balanced"), ceiling_height))
            idx += 1
            body_y0 = y0 + f_depth

        cw = min(max(1.25, corridor_w), w * 0.28)
        cx0 = 0.5 * (x0 + x1) - cw * 0.5
        cx1 = 0.5 * (x0 + x1) + cw * 0.5
        if spine_spec is not None and len(wing_specs) >= 2:
            rooms.append(_room_from_rect(interior_id, floor_index, idx, spine_spec["role"], spine_spec["name"], cx0, body_y0, cx1, y1, spine_spec.get("acoustic", "reflective"), ceiling_height))
            idx += 1
            left_specs = wing_specs[0::2]
            right_specs = wing_specs[1::2]
            for side_x0, side_x1, side_list in ((x0, cx0, left_specs), (cx1, x1, right_specs)):
                if not side_list:
                    continue
                total_w = sum(max(0.1, s.get("weight", 0.3)) for s in side_list)
                cy = body_y0
                for k, s in enumerate(side_list):
                    frac = max(0.1, s.get("weight", 0.3)) / total_w
                    ny = y1 if k == len(side_list) - 1 else cy + (y1 - body_y0) * frac
                    rooms.append(_room_from_rect(interior_id, floor_index, idx, s["role"], s["name"], side_x0, cy, side_x1, ny, s.get("acoustic", "balanced"), ceiling_height))
                    idx += 1
                    cy = ny
            return rooms

    # Primary hall + split back/side bays (residential, commercial tavern, monumental palace, industrial workshop)
    primary = specs_list[0]
    others = specs_list[1:]
    split_along_y = l >= w * 0.85
    if split_along_y:
        split_y = y0 + max(2.4, min(l - 2.1, l * max(0.38, min(0.66, primary.get("weight", 0.5)))))
        rooms.append(_room_from_rect(interior_id, floor_index, 0, primary["role"], primary["name"], x0, y0, x1, split_y, primary.get("acoustic", "balanced"), ceiling_height))
        total_w = sum(max(0.1, s.get("weight", 0.25)) for s in others)
        cx = x0
        for idx, s in enumerate(others, start=1):
            frac = max(0.1, s.get("weight", 0.25)) / total_w
            nx = x1 if idx == len(others) else cx + w * frac
            rooms.append(_room_from_rect(interior_id, floor_index, idx, s["role"], s["name"], cx, split_y, nx, y1, s.get("acoustic", "balanced"), ceiling_height))
            cx = nx
    else:
        split_x = x0 + max(2.4, min(w - 2.1, w * max(0.38, min(0.66, primary.get("weight", 0.5)))))
        rooms.append(_room_from_rect(interior_id, floor_index, 0, primary["role"], primary["name"], x0, y0, split_x, y1, primary.get("acoustic", "balanced"), ceiling_height))
        total_w = sum(max(0.1, s.get("weight", 0.25)) for s in others)
        cy = y0
        for idx, s in enumerate(others, start=1):
            frac = max(0.1, s.get("weight", 0.25)) / total_w
            ny = y1 if idx == len(others) else cy + l * frac
            rooms.append(_room_from_rect(interior_id, floor_index, idx, s["role"], s["name"], split_x, cy, x1, ny, s.get("acoustic", "balanced"), ceiling_height))
            cy = ny
    return rooms


def _overlap_1d(a0, a1, b0, b1, eps=1e-3):
    lo = max(min(a0, a1), min(b0, b1))
    hi = min(max(a0, a1), max(b0, b1))
    return (lo, hi) if (hi - lo) > eps else None


def _extract_shared_partitions(rooms, exterior_bounds, wall_thickness, style_materials, room_overrides, interior_id, floor_index):
    """Build deduplicated interior partitions separating adjacent room boxes plus exterior face mapping."""
    partitions = []
    seen = set()
    eps = 0.04
    p_idx = 0

    for i, ra in enumerate(rooms):
        ba = ra["bounds"]
        for j in range(i + 1, len(rooms)):
            rb = rooms[j]
            bb = rb["bounds"]
            # Vertical shared edge (constant X)
            if abs(ba["max_x"] - bb["min_x"]) < eps or abs(bb["max_x"] - ba["min_x"]) < eps:
                x = 0.5 * (ba["max_x"] + bb["min_x"]) if abs(ba["max_x"] - bb["min_x"]) < eps else 0.5 * (bb["max_x"] + ba["min_x"])
                ov = _overlap_1d(ba["min_y"], ba["max_y"], bb["min_y"], bb["max_y"], eps=0.25)
                if ov:
                    left_r = ra if ba["max_x"] < bb["max_x"] else rb
                    right_r = rb if left_r is ra else ra
                    key = ("x", round(x, 2), round(ov[0], 2), round(ov[1], 2))
                    if key not in seen:
                        seen.add(key)
                        wid = f"f{floor_index:02d}_part_{p_idx:02d}"
                        p_idx += 1
                        partitions.append({
                            "wall_id": wid,
                            "entity_id": stable_entity_id(interior_id, f"wall/{wid}"),
                            "floor_index": floor_index,
                            "axis": "y",
                            "p0": [round(x, 4), round(ov[0], 4)],
                            "p1": [round(x, 4), round(ov[1], 4)],
                            "length": round(ov[1] - ov[0], 4),
                            "thickness": wall_thickness,
                            "left_room": left_r["id"],
                            "right_room": right_r["id"],
                            "openings": [],
                        })
            # Horizontal shared edge (constant Y)
            if abs(ba["max_y"] - bb["min_y"]) < eps or abs(bb["max_y"] - ba["min_y"]) < eps:
                y = 0.5 * (ba["max_y"] + bb["min_y"]) if abs(ba["max_y"] - bb["min_y"]) < eps else 0.5 * (bb["max_y"] + ba["min_y"])
                ov = _overlap_1d(ba["min_x"], ba["max_x"], bb["min_x"], bb["max_x"], eps=0.25)
                if ov:
                    bot_r = ra if ba["max_y"] < bb["max_y"] else rb
                    top_r = rb if bot_r is ra else ra
                    key = ("y", round(y, 2), round(ov[0], 2), round(ov[1], 2))
                    if key not in seen:
                        seen.add(key)
                        wid = f"f{floor_index:02d}_part_{p_idx:02d}"
                        p_idx += 1
                        partitions.append({
                            "wall_id": wid,
                            "entity_id": stable_entity_id(interior_id, f"wall/{wid}"),
                            "floor_index": floor_index,
                            "axis": "x",
                            "p0": [round(ov[0], 4), round(y, 4)],
                            "p1": [round(ov[1], 4), round(y, 4)],
                            "length": round(ov[1] - ov[0], 4),
                            "thickness": wall_thickness,
                            "left_room": bot_r["id"],
                            "right_room": top_r["id"],
                            "openings": [],
                        })
    return partitions


def _connect_rooms_and_openings(rooms, partitions, exterior_bounds, floor_index, elevation_z, ceiling_height, char_scale, manual_openings, interior_id, connectivity):
    """Create interior doorways connecting adjacent rooms and map exterior entrances/windows cleanly."""
    openings = []
    door_w = max(0.92, float(char_scale.get("min_door_width_m", 0.85)) + 0.12)
    door_h = min(ceiling_height - 0.35, max(2.05, float(char_scale.get("height_m", 1.72)) + 0.42))

    # Build spanning tree + optional adjacency loops over partition segments
    room_by_id = {r["id"]: r for r in rooms}
    disconn = {r["id"] for r in rooms if r.get("intentionally_disconnected")}

    # Prioritize connecting corridor/living_room/foyer first so circulation is coherent
    connected_pairs = set()
    for part in sorted(partitions, key=lambda p: p["length"], reverse=True):
        la, lb = part["left_room"], part["right_room"]
        if la in disconn or lb in disconn:
            continue
        if part["length"] < door_w + 0.35:
            continue
        pair = tuple(sorted((la, lb)))
        # Avoid redundant multiple doors between same pair unless one is a corridor
        if pair in connected_pairs:
            continue
        ra_role, rb_role = room_by_id[la]["role"], room_by_id[lb]["role"]
        # Prefer doors into public hubs / corridors, or ensure overall graph stays connected
        already_reached = lb in connectivity.reachable_from(la)
        is_hub = any(r in ("corridor", "hallway", "living_room", "foyer", "reception", "great_hall", "shop_hall", "throne_hall") for r in (ra_role, rb_role))
        if not already_reached or is_hub:
            uc = part["length"] * 0.5
            px = part["p0"][0] + (0.0 if part["axis"] == "y" else uc)
            py = part["p0"][1] + (uc if part["axis"] == "y" else 0.0)
            op_id = f"int_door_f{floor_index:02d}_{len(openings):02d}"
            op = {
                "id": op_id,
                "entity_id": stable_entity_id(interior_id, f"opening/{op_id}"),
                "floor_index": floor_index,
                "kind": "door",
                "exterior_synced": False,
                "wall_id": part["wall_id"],
                "u_center": round(uc, 4),
                "width": round(door_w, 3),
                "height": round(door_h, 3),
                "sill_z": round(elevation_z, 3),
                "world_center": [round(px, 4), round(py, 4), round(elevation_z + door_h * 0.5, 4)],
                "normal": [1.0, 0.0, 0.0] if part["axis"] == "y" else [0.0, 1.0, 0.0],
                "open_ratio": 0.65,
                "rooms": [la, lb],
            }
            part["openings"].append(op)
            openings.append(op)
            connected_pairs.add(pair)
            connectivity.add_connection(la, lb, kind="door", opening_id=op_id, passable=True, open_ratio=0.65)

    # Guarantee 100% connectivity if two non-disconnected rooms lack direct long-partition edge via small pass
    for part in partitions:
        la, lb = part["left_room"], part["right_room"]
        if la in disconn or lb in disconn or lb in connectivity.reachable_from(la):
            continue
        w_adj = min(door_w, max(0.75, part["length"] - 0.16))
        uc = part["length"] * 0.5
        px = part["p0"][0] + (0.0 if part["axis"] == "y" else uc)
        py = part["p0"][1] + (uc if part["axis"] == "y" else 0.0)
        op_id = f"int_door_f{floor_index:02d}_{len(openings):02d}"
        op = {
            "id": op_id,
            "entity_id": stable_entity_id(interior_id, f"opening/{op_id}"),
            "floor_index": floor_index,
            "kind": "door",
            "exterior_synced": False,
            "wall_id": part["wall_id"],
            "u_center": round(uc, 4),
            "width": round(w_adj, 3),
            "height": round(door_h, 3),
            "sill_z": round(elevation_z, 3),
            "world_center": [round(px, 4), round(py, 4), round(elevation_z + door_h * 0.5, 4)],
            "normal": [1.0, 0.0, 0.0] if part["axis"] == "y" else [0.0, 1.0, 0.0],
            "open_ratio": 0.65,
            "rooms": [la, lb],
        }
        part["openings"].append(op)
        openings.append(op)
        connectivity.add_connection(la, lb, kind="door", opening_id=op_id, passable=True, open_ratio=0.65)

    # Map exterior/manual openings belonging to this floor onto enclosing room
    floor_manual = [o for o in manual_openings if int(o.get("floor_index", 0)) == floor_index]
    if not floor_manual:
        # Synthesize default ground-floor entry door (-Y wall) + sunlit windows
        cx = 0.5 * (exterior_bounds["min_x"] + exterior_bounds["max_x"])
        cy = 0.5 * (exterior_bounds["min_y"] + exterior_bounds["max_y"])
        if floor_index == 0:
            floor_manual.append({
                "id": f"ext_entry_f{floor_index:02d}",
                "floor_index": floor_index,
                "kind": "door",
                "world_center": [round(cx, 3), round(exterior_bounds["min_y"], 3), round(elevation_z + door_h * 0.5, 3)],
                "outward_normal": [0.0, -1.0, 0.0],
                "width": round(door_w + 0.15, 3),
                "height": round(door_h, 3),
                "sill_z": round(elevation_z, 3),
                "exterior_synced": False,
            })
        # Add perimeter windows along south (+X/-X/+Y) faces where walls have space
        win_h = min(1.35, max(0.8, ceiling_height - 1.25))
        sill_z = elevation_z + 0.90
        for wx, wy, wn in (
            (exterior_bounds["max_x"], cy, [1.0, 0.0, 0.0]),
            (exterior_bounds["min_x"], cy, [-1.0, 0.0, 0.0]),
            (cx, exterior_bounds["max_y"], [0.0, 1.0, 0.0]),
        ):
            floor_manual.append({
                "id": f"ext_win_f{floor_index:02d}_{len(floor_manual):02d}",
                "floor_index": floor_index,
                "kind": "window",
                "world_center": [round(wx, 3), round(wy, 3), round(sill_z + win_h * 0.5, 3)],
                "outward_normal": wn,
                "width": 1.2,
                "height": round(win_h, 3),
                "sill_z": round(sill_z, 3),
                "exterior_synced": False,
            })

    for m_idx, mop in enumerate(floor_manual):
        wx, wy = float(mop["world_center"][0]), float(mop["world_center"][1])
        # Check if an explicit non-exterior-synced doorway lies strictly along an interior partition segment
        matched_part = None
        if mop.get("kind", "door") == "door" and not mop.get("exterior_synced", False):
            best_d = 0.45
            for part in partitions:
                x0, y0 = part["p0"]
                x1, y1 = part["p1"]
                if part["axis"] == "y":
                    lo, hi = min(y0, y1), max(y0, y1)
                    if lo + 0.30 <= wy <= hi - 0.30 and abs(wx - x0) < best_d:
                        best_d = abs(wx - x0)
                        matched_part = (part, wy - lo)
                else:
                    lo, hi = min(x0, x1), max(x0, x1)
                    if lo + 0.30 <= wx <= hi - 0.30 and abs(wy - y0) < best_d:
                        best_d = abs(wy - y0)
                        matched_part = (part, wx - lo)

        if matched_part is not None:
            part, uc = matched_part
            op_id = mop.get("id", f"manual_part_op_{floor_index:02d}_{m_idx:02d}")
            uc_clamped = max(0.55, min(part["length"] - 0.55, uc))
            op = {
                "id": op_id,
                "entity_id": stable_entity_id(interior_id, f"opening/{op_id}"),
                "floor_index": floor_index,
                "kind": mop.get("kind", "door"),
                "exterior_synced": False,
                "wall_id": part["wall_id"],
                "u_center": round(uc_clamped, 4),
                "width": float(mop.get("width", door_w)),
                "height": min(ceiling_height - 0.3, float(mop.get("height", door_h))),
                "sill_z": float(mop.get("sill_z", elevation_z)),
                "world_center": list(mop["world_center"]),
                "normal": list(mop.get("outward_normal", mop.get("normal", [1.0, 0.0, 0.0]))),
                "open_ratio": 0.65,
                "rooms": [part["left_room"], part["right_room"]],
            }
            part["openings"].append(op)
            openings.append(op)
            if op["kind"] == "door":
                connectivity.add_connection(part["left_room"], part["right_room"], kind="door", opening_id=op_id, passable=True, open_ratio=0.65)
            continue

        nearest = min(
            rooms,
            key=lambda r: max(0.0, r["bounds"]["min_x"] - wx, wx - r["bounds"]["max_x"]) ** 2 + max(0.0, r["bounds"]["min_y"] - wy, wy - r["bounds"]["max_y"]) ** 2,
        )
        op_id = mop.get("id", f"ext_op_f{floor_index:02d}_{m_idx:02d}")
        entry = {
            "id": op_id,
            "entity_id": stable_entity_id(interior_id, f"opening/{op_id}"),
            "floor_index": floor_index,
            "kind": mop.get("kind", "window"),
            "exterior_synced": bool(mop.get("exterior_synced", False)),
            "wall_id": mop.get("wall_id", "perimeter"),
            "width": float(mop.get("width", 1.15)),
            "height": float(mop.get("height", 1.35)),
            "sill_z": float(mop.get("sill_z", elevation_z + 0.9)),
            "world_center": list(mop["world_center"]),
            "normal": list(mop.get("outward_normal", mop.get("normal", [0.0, -1.0, 0.0]))),
            "open_ratio": 0.45 if mop.get("kind") == "door" else 0.1,
            "rooms": [nearest["id"], "exterior"],
        }
        openings.append(entry)
        if entry["kind"] == "door":
            connectivity.add_connection("exterior", nearest["id"], kind="door", opening_id=op_id, passable=True, open_ratio=0.45)

    return openings


def build_floor_plans(spec):
    """Build multi-story room layouts, shared partitions, openings, voids, and RoomConnectivityGraph."""
    ident = spec.data["identity"]
    geo = spec.data["geometry"]
    layout = spec.data["layout"]
    style = resolve_interior_style(ident["style_profile"])
    interior_id = ident["id"]
    cat = ident["category"]
    wall_t = float(geo["wall_thickness"])
    char_scale = ident.get("character_scale", {})

    connectivity = RoomConnectivityGraph()
    floor_plans = []
    rooms_by_floor = {}

    for fl in geo["floors"]:
        f_idx = int(fl["floor_index"])
        elev_z = float(fl["elevation_z"])
        ceil_h = float(fl["ceiling_height"])
        fp_pts = fl["footprint"]
        bounds = _footprint_bounds(fp_pts)

        manual_floor_rooms = [r for r in layout.get("manual_rooms", []) if int(r.get("floor_index", 0)) == f_idx]
        if manual_floor_rooms:
            rooms = [
                _room_from_rect(
                    interior_id,
                    f_idx,
                    idx,
                    mr.get("role", "living_room"),
                    mr.get("name", f"Room {idx + 1}"),
                    mr["min_x"],
                    mr["min_y"],
                    mr["max_x"],
                    mr["max_y"],
                    acoustic=mr.get("acoustic_profile", style["acoustic_default"]),
                    ceiling_height=mr.get("ceiling_height", ceil_h),
                    intentionally_disconnected=mr.get("intentionally_disconnected", False),
                )
                for idx, mr in enumerate(manual_floor_rooms)
            ]
        else:
            custom_prog = [r for r in layout.get("room_program", []) if int(r.get("floor_index", 0)) == f_idx]
            if custom_prog:
                program = custom_prog
            elif f_idx > 0 and cat in UPPER_FLOOR_PROGRAMS:
                program = UPPER_FLOOR_PROGRAMS[cat]
            else:
                program = CATEGORY_ROOM_PROGRAMS.get(cat, CATEGORY_ROOM_PROGRAMS["residential"])
            rooms = _subdivide_spatial_layout(
                bounds,
                program,
                cat,
                f_idx,
                interior_id,
                ceil_h,
                corridor_w=float(layout.get("corridor_width", 1.45)),
            )

        for r in rooms:
            connectivity.add_room(r)
        rooms_by_floor[f_idx] = rooms

        partitions = _extract_shared_partitions(
            rooms, bounds, wall_t, style["materials"], spec.data["appearance"]["material_overrides"], interior_id, f_idx
        )
        openings = _connect_rooms_and_openings(
            rooms,
            partitions,
            bounds,
            f_idx,
            elev_z,
            ceil_h,
            char_scale,
            layout.get("manual_openings", []),
            interior_id,
            connectivity,
        )

        floor_voids = [deepcopy(v) for v in layout.get("voids", []) if int(v.get("floor_index", -1)) == f_idx]
        floor_plans.append({
            "floor_index": f_idx,
            "elevation_z": elev_z,
            "ceiling_height": ceil_h,
            "ceiling_type": fl.get("ceiling_type", style["ceiling_type"]),
            "slab_thickness": float(fl.get("slab_thickness", 0.16)),
            "footprint": fp_pts,
            "bounds": bounds,
            "rooms": rooms,
            "partitions": partitions,
            "openings": openings,
            "voids": floor_voids,
        })

    # Connect multi-story stairs / elevators across floor levels inside RoomConnectivityGraph
    for s_idx, st in enumerate(layout.get("stairs", [])):
        f0 = int(st.get("from_floor", 0))
        f1 = int(st.get("to_floor", f0 + 1))
        r0_list = rooms_by_floor.get(f0, [])
        r1_list = rooms_by_floor.get(f1, [])
        if not r0_list or not r1_list:
            continue
        wb = st.get("world_base", [0.0, 0.0, 0.0])
        r0 = min(r0_list, key=lambda r: dist(r["center"], wb[:2]))
        r1 = min(r1_list, key=lambda r: dist(r["center"], wb[:2]))
        kind = st.get("vertical_kind", "stairs")
        connectivity.add_connection(r0["id"], r1["id"], kind=kind, opening_id=f"stair_{s_idx:02d}", passable=True, open_ratio=1.0)
        # Auto-add stairwell slab void on upper floor if interior stair and not already punched
        if not st.get("exterior", False) and f1 < len(floor_plans):
            existing = floor_plans[f1]["voids"]
            if not existing:
                floor_plans[f1]["voids"].append({
                    "id": f"stairwell_f{f1:02d}_{s_idx:02d}",
                    "floor_index": f1,
                    "min_x": round(wb[0] - 0.65, 3),
                    "max_x": round(wb[0] + 0.65, 3),
                    "min_y": round(wb[1] - 0.25, 3),
                    "max_y": round(wb[1] + 2.35, 3),
                })

    return floor_plans, connectivity


class ManualFloorPlanEditor:
    """Direct 2D/3D spatial layout editor updating real InteriorSpec room/opening data."""

    def __init__(self, spec):
        self.spec = spec
        self._stack = []

    def _snapshot(self):
        self._stack.append(self.spec.clone())

    def undo(self):
        if not self._stack:
            raise ValueError("Nothing to undo in floor plan editor")
        self.spec = self._stack.pop()
        return self.spec

    def _ensure_manual_rooms(self, floor_index=0):
        existing = [r for r in self.spec.data["layout"].get("manual_rooms", []) if int(r.get("floor_index", 0)) == floor_index]
        if existing:
            return
        plans, _ = build_floor_plans(self.spec)
        fp = next((p for p in plans if p["floor_index"] == floor_index), plans[0])
        converted = []
        for r in fp["rooms"]:
            converted.append({
                "id": r["id"],
                "floor_index": floor_index,
                "role": r["role"],
                "name": r["name"],
                "min_x": r["bounds"]["min_x"],
                "max_x": r["bounds"]["max_x"],
                "min_y": r["bounds"]["min_y"],
                "max_y": r["bounds"]["max_y"],
                "acoustic_profile": r["acoustic_profile"],
                "ceiling_height": r["ceiling_height"],
                "intentionally_disconnected": r["intentionally_disconnected"],
            })
        other_floors = [r for r in self.spec.data["layout"].get("manual_rooms", []) if int(r.get("floor_index", 0)) != floor_index]
        self.spec = self.spec.clone({"layout": {"mode": "manual", "manual_rooms": other_floors + converted}})

    def move_partition(self, axis, coord_old, delta, floor_index=0, snap_m=0.05):
        """Shift a shared interior wall along 'x' or 'y', resizing both adjacent rooms cleanly."""
        self._snapshot()
        self._ensure_manual_rooms(floor_index)
        delta_snapped = round(round(delta / snap_m) * snap_m, 4) if snap_m else delta
        rooms = deepcopy(self.spec.data["layout"]["manual_rooms"])
        tol = 0.08
        for r in rooms:
            if int(r.get("floor_index", 0)) != floor_index:
                continue
            if axis == "x":
                if abs(r["min_x"] - coord_old) < tol:
                    r["min_x"] = round(r["min_x"] + delta_snapped, 4)
                if abs(r["max_x"] - coord_old) < tol:
                    r["max_x"] = round(r["max_x"] + delta_snapped, 4)
            else:
                if abs(r["min_y"] - coord_old) < tol:
                    r["min_y"] = round(r["min_y"] + delta_snapped, 4)
                if abs(r["max_y"] - coord_old) < tol:
                    r["max_y"] = round(r["max_y"] + delta_snapped, 4)
            if r["max_x"] - r["min_x"] < 1.2 or r["max_y"] - r["min_y"] < 1.2:
                raise ValueError(f"Partition move violates minimum 1.2m dimension on room '{r['name']}'")
        self.spec = self.spec.clone({"layout": {"mode": "manual", "manual_rooms": rooms}})
        return self.spec

    def add_room(self, role, name, min_x, min_y, max_x, max_y, floor_index=0):
        self._snapshot()
        self._ensure_manual_rooms(floor_index)
        rooms = deepcopy(self.spec.data["layout"]["manual_rooms"])
        rooms.append({
            "floor_index": floor_index,
            "role": role,
            "name": name,
            "min_x": round(float(min_x), 4),
            "min_y": round(float(min_y), 4),
            "max_x": round(float(max_x), 4),
            "max_y": round(float(max_y), 4),
        })
        # Expand floor outer footprint to enclose new room if necessary
        floors = deepcopy(self.spec.data["geometry"]["floors"])
        fl = floors[floor_index]
        b = _footprint_bounds(fl["footprint"])
        nx0, nx1 = min(b["min_x"], min_x), max(b["max_x"], max_x)
        ny0, ny1 = min(b["min_y"], min_y), max(b["max_y"], max_y)
        fl["footprint"] = [[nx0, ny0], [nx1, ny0], [nx1, ny1], [nx0, ny1]]
        self.spec = self.spec.clone({"geometry": {"floors": floors}, "layout": {"mode": "manual", "manual_rooms": rooms}})
        return self.spec

    def add_opening(self, kind, world_center, normal=(0.0, -1.0, 0.0), width=1.1, height=2.1, floor_index=0):
        self._snapshot()
        openings = deepcopy(self.spec.data["layout"].get("manual_openings", []))
        openings.append({
            "id": f"manual_{kind}_{len(openings):03d}",
            "floor_index": floor_index,
            "kind": kind,
            "world_center": [round(float(v), 3) for v in world_center],
            "outward_normal": list(normal),
            "width": round(float(width), 3),
            "height": round(float(height), 3),
            "sill_z": self.spec.data["geometry"]["floors"][floor_index]["elevation_z"] + (0.0 if kind == "door" else 0.9),
            "exterior_synced": False,
        })
        self.spec = self.spec.clone({"layout": {"manual_openings": openings}})
        return self.spec

    def set_ceiling_height(self, floor_index, new_height):
        self._snapshot()
        floors = deepcopy(self.spec.data["geometry"]["floors"])
        floors[floor_index]["ceiling_height"] = round(float(new_height), 3)
        for j in range(floor_index + 1, len(floors)):
            floors[j]["elevation_z"] = round(floors[j - 1]["elevation_z"] + floors[j - 1]["ceiling_height"], 3)
        self.spec = self.spec.clone({"geometry": {"floors": floors}})
        return self.spec
