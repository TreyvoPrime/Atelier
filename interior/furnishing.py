"""Functional furniture arrangement solver, semantic relationship graph, and layered interior dressing."""
from copy import deepcopy
from math import cos, dist, pi, radians, sin
from random import Random

import bpy
from mathutils import Vector

from interior.assets import FURNITURE_CATALOG
from interior.spec import stable_entity_id
from interior.styles import NARRATIVE_CONTEXTS, resolve_interior_style


# Role -> functional furniture groups + optional accents (order reflects priority)
ROOM_ROLE_PROGRAMS = {
    "living_room": [("sofa", "primary"), ("table_coffee", "secondary"), ("rug", "decor"), ("bookshelf", "primary"), ("chair", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "bedroom": [("bed", "primary"), ("nightstand", "secondary"), ("cabinet", "primary"), ("rug", "decor"), ("chair", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "kitchen": [("kitchen_counter", "primary"), ("table_dining", "primary"), ("chair", "secondary"), ("chair", "secondary"), ("cabinet", "secondary"), ("chandelier", "light")],
    "dining_hall": [("table_dining", "primary"), ("chair", "secondary"), ("chair", "secondary"), ("chair", "secondary"), ("chair", "secondary"), ("rug", "decor"), ("chandelier", "light"), ("painting", "decor")],
    "shop_hall": [("tavern_bar", "primary"), ("table_dining", "primary"), ("stool", "secondary"), ("stool", "secondary"), ("crate_stack", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "study": [("desk", "primary"), ("chair", "secondary"), ("bookshelf", "primary"), ("rug", "decor"), ("chandelier", "light"), ("painting", "decor")],
    "office": [("desk", "primary"), ("chair", "secondary"), ("cabinet", "primary"), ("chair", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "conference": [("table_dining", "primary"), ("chair", "secondary"), ("chair", "secondary"), ("chair", "secondary"), ("chair", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "ward": [("bed_hospital", "primary"), ("bed_hospital", "primary"), ("nightstand", "secondary"), ("cabinet", "secondary"), ("chandelier", "light")],
    "classroom": [("desk", "primary"), ("chair", "secondary"), ("desk", "secondary"), ("chair", "secondary"), ("bookshelf", "primary"), ("chandelier", "light")],
    "library": [("bookshelf", "primary"), ("bookshelf", "primary"), ("table_dining", "primary"), ("chair", "secondary"), ("rug", "decor"), ("chandelier", "light")],
    "great_hall": [("table_dining", "primary"), ("chair", "secondary"), ("chair", "secondary"), ("rug", "decor"), ("chandelier", "light"), ("painting", "decor")],
    "throne_hall": [("throne", "primary"), ("rug", "decor"), ("chair", "secondary"), ("chandelier", "light"), ("painting", "decor")],
    "anteroom": [("cabinet", "primary"), ("chair", "secondary"), ("crate_stack", "secondary"), ("painting", "decor")],
    "workshop": [("workbench", "primary"), ("crate_stack", "secondary"), ("stool", "secondary"), ("cabinet", "primary"), ("chandelier", "light")],
    "storage": [("crate_stack", "primary"), ("crate_stack", "secondary"), ("cabinet", "secondary")],
    "bridge": [("scifi_console", "primary"), ("chair", "secondary"), ("scifi_console", "secondary"), ("chandelier", "light")],
    "lab": [("scifi_console", "primary"), ("workbench", "primary"), ("chair", "secondary"), ("chandelier", "light")],
    "cabin": [("bed", "primary"), ("desk", "primary"), ("chair", "secondary"), ("cabinet", "secondary"), ("chandelier", "light")],
    "reception": [("desk", "primary"), ("sofa", "primary"), ("chair", "secondary"), ("rug", "decor"), ("chandelier", "light")],
    "foyer": [("cabinet", "secondary"), ("rug", "decor"), ("vase_plant", "decor"), ("chandelier", "light"), ("painting", "decor")],
    "corridor": [("painting", "decor"), ("vase_plant", "decor"), ("chandelier", "light")],
    "hallway": [("painting", "decor"), ("chandelier", "light")],
}


def _rect_overlap(a, b, pad=0.06):
    return not (
        a["x1"] + pad <= b["x0"]
        or a["x0"] >= b["x1"] + pad
        or a["y1"] + pad <= b["y0"]
        or a["y0"] >= b["y1"] + pad
    )


def _footprint_rect(cx, cy, w, d, yaw_deg, pad=0.0):
    c = abs(cos(radians(yaw_deg)))
    s = abs(sin(radians(yaw_deg)))
    ew = w * c + d * s
    ed = w * s + d * c
    return {"x0": cx - ew * 0.5 - pad, "x1": cx + ew * 0.5 + pad, "y0": cy - ed * 0.5 - pad, "y1": cy + ed * 0.5 + pad}


def _door_clearance_zones(room, floor_openings, radius=1.05):
    zones = []
    rid = room["id"]
    rb = room["bounds"]
    for op in floor_openings:
        if op["kind"] != "door":
            continue
        if rid in op.get("rooms", []) or (
            rb["min_x"] - 0.35 <= op["world_center"][0] <= rb["max_x"] + 0.35
            and rb["min_y"] - 0.35 <= op["world_center"][1] <= rb["max_y"] + 0.35
        ):
            ox, oy = float(op["world_center"][0]), float(op["world_center"][1])
            zones.append({"x0": ox - radius, "x1": ox + radius, "y0": oy - radius, "y1": oy + radius, "x": ox, "y": oy})
    return zones


def _wall_anchor_candidates(room, dims, margin=0.14):
    """Return candidate inward-facing wall positions along N/S/E/W perimeter (local +Y = back against wall, -Y = front)."""
    rb = room["bounds"]
    w, d, _ = dims
    return [
        ("north", (rb["min_x"] + w * 0.5 + margin, rb["max_x"] - w * 0.5 - margin), rb["max_y"] - d * 0.5 - margin, 0.0, "x"),
        ("south", (rb["min_x"] + w * 0.5 + margin, rb["max_x"] - w * 0.5 - margin), rb["min_y"] + d * 0.5 + margin, 180.0, "x"),
        ("east", (rb["min_y"] + w * 0.5 + margin, rb["max_y"] - w * 0.5 - margin), rb["max_x"] - d * 0.5 - margin, -90.0, "y"),
        ("west", (rb["min_y"] + w * 0.5 + margin, rb["max_y"] - w * 0.5 - margin), rb["min_x"] + d * 0.5 + margin, 90.0, "y"),
    ]


def _make_interaction_anchor(kind, cx, cy, z0, dims, yaw_deg):
    meta = FURNITURE_CATALOG.get(kind, FURNITURE_CATALOG["crate_stack"])
    interact = meta.get("interact", "none")
    if interact == "none":
        return None
    fwd_angle = radians(yaw_deg - 90.0) if interact in ("work", "operate", "craft", "open", "read") else radians(yaw_deg + 90.0)
    # Place character standing/sitting approach spot 0.52m in front (+local -Y when yaw=0 -> -Y is front of shelf/desk)
    front_yaw = radians(yaw_deg)
    fx, fy = sin(front_yaw), -cos(front_yaw)  # local -Y rotated by yaw_deg
    offset = dims[1] * 0.5 + (0.05 if interact == "sit" else 0.48)
    ax = cx + fx * offset
    ay = cy + fy * offset
    return {
        "interaction": interact,
        "world_pos": [round(ax, 3), round(ay, 3), round(z0, 3)],
        "look_at": [round(cx, 3), round(cy, 3), round(z0 + min(1.2, dims[2] * 0.7), 3)],
        "facing_deg": round((yaw_deg + (0.0 if interact == "sit" else 180.0)) % 360.0, 1),
    }


def _place_room_candidate(room, floor_plan, spec, registry, seed_offset=0):
    """Run one deterministic candidate furnishing pass for a room and compute explicit objective metrics."""
    rng = Random(spec.data["identity"]["seed"] + hash(room["id"]) % 9973 + seed_offset * 101)
    rb = room["bounds"]
    z0 = floor_plan["elevation_z"]
    ceil_h = floor_plan["ceiling_height"]
    ctx_name = spec.data["identity"].get("narrative_context", "neutral")
    ctx_cfg = NARRATIVE_CONTEXTS.get(ctx_name, NARRATIVE_CONTEXTS["neutral"])
    density = max(0.2, min(1.0, spec.data["appearance"]["detail_density"] * ctx_cfg["density_mult"]))
    layer_states = spec.data["generation"].get("layer_states", {})

    program = list(ROOM_ROLE_PROGRAMS.get(room["role"], ROOM_ROLE_PROGRAMS["living_room"]))
    # Add extra chairs/seating for spacious rooms without crowding small rooms
    if room["area_m2"] > 14.0 and room["role"] in ("living_room", "shop_hall", "great_hall"):
        program.append(("chair", "secondary"))

    door_zones = _door_clearance_zones(room, floor_plan["openings"], radius=0.95)
    void_zones = [{"x0": v["min_x"], "x1": v["max_x"], "y0": v["min_y"], "y1": v["max_y"]} for v in floor_plan["voids"]]
    occupied = []
    placements = []
    relations = []
    placed_by_kind = {}
    penalties = 0.0

    wall_clearance_min_x = rb["min_x"] + 0.14
    wall_clearance_max_x = rb["max_x"] - 0.14
    wall_clearance_min_y = rb["min_y"] + 0.14
    wall_clearance_max_y = rb["max_y"] - 0.14

    for idx, (kind, tier) in enumerate(program):
        tpl = registry.get_template(kind)
        meta = tpl["meta"]
        layer = meta["layer"]
        if not layer_states.get(layer, {}).get("enabled", True):
            continue
        if tier == "decor" and density < 0.42 and kind != "rug":
            continue
        if tier == "secondary" and density < 0.30 and idx > 2:
            continue

        w, d, h = tpl["dims"]
        placed_pos = None
        yaw = 0.0
        pz = z0
        parent_item_id = None
        rel_type = None

        # 1. Ceiling fixtures hang cleanly at room center (outside voids)
        if meta["support"] == "ceiling":
            cx, cy = room["center"]
            cand_rect = _footprint_rect(cx, cy, 0.3, 0.3, 0.0)
            if not any(_rect_overlap(cand_rect, vz) for vz in void_zones):
                placed_pos = (cx, cy, z0 + ceil_h - h * 0.95)
                yaw = rng.choice((0.0, 45.0))
        # 2. Rugs anchor floor center under focal furniture without counting as floor collision obstacle
        elif kind == "rug":
            if rb["width"] >= rb["length"]:
                rw, rd, yaw = min(w, rb["width"] * 0.62), min(d, rb["length"] * 0.58), 0.0
            else:
                rw, rd, yaw = min(w, rb["length"] * 0.62), min(d, rb["width"] * 0.58), 90.0
            if rw > 0.8 and rd > 0.8:
                placed_pos = (room["center"][0], room["center"][1], z0 + 0.005)
        # 3. Wall-mounted paintings/banners hang cleanly on solid wall mid-span
        elif meta["support"] == "wall":
            walls = _wall_anchor_candidates(room, (w, 0.10, h), margin=0.05)
            rng.shuffle(walls)
            for _, span, fixed_c, wyaw, axis in walls:
                if span[1] - span[0] < 0.5:
                    continue
                u = rng.uniform(span[0], span[1])
                wx, wy = (u, fixed_c) if axis == "x" else (fixed_c, u)
                cbox = _footprint_rect(wx, wy, 0.6, 0.6, 0.0)
                if not any(_rect_overlap(cbox, dz, pad=-0.1) for dz in door_zones):
                    placed_pos = (wx, wy, z0 + min(ceil_h - h - 0.15, 1.35))
                    yaw = wyaw
                    break
        # 4. Chairs tuck around dining table or desk if present!
        elif kind in ("chair", "stool") and ("table_dining" in placed_by_kind or "desk" in placed_by_kind or "tavern_bar" in placed_by_kind):
            anchor = (placed_by_kind.get("table_dining") or placed_by_kind.get("desk") or placed_by_kind.get("tavern_bar"))[0]
            acx, acy = anchor["position"][0], anchor["position"][1]
            aw, ad = anchor["dims"][0], anchor["dims"][1]
            chair_slots = [
                (acx, acy - ad * 0.5 - d * 0.48, 180.0),
                (acx, acy + ad * 0.5 + d * 0.48, 0.0),
                (acx - aw * 0.5 - d * 0.48, acy, 90.0),
                (acx + aw * 0.5 + d * 0.48, acy, -90.0),
            ]
            if seed_offset % 2 == 1:
                chair_slots.reverse()
            for sx, sy, syaw in chair_slots:
                rect = _footprint_rect(sx, sy, w, d, syaw)
                if (
                    rect["x0"] >= wall_clearance_min_x and rect["x1"] <= wall_clearance_max_x
                    and rect["y0"] >= wall_clearance_min_y and rect["y1"] <= wall_clearance_max_y
                    and not any(_rect_overlap(rect, dz) for dz in door_zones)
                    and not any(_rect_overlap(rect, vz) for vz in void_zones)
                    and not any(_rect_overlap(rect, ob) for ob in occupied)
                ):
                    placed_pos = (sx, sy, z0)
                    yaw = syaw
                    parent_item_id = anchor["id"]
                    rel_type = "belongs_to"
                    break
        # 5. Wall-backed furniture (beds, bookshelves, desks, counters, cabinets, nightstands, thrones)
        if placed_pos is None and meta["wall_back"]:
            # Nightstand snaps beside bed if one exists!
            if kind == "nightstand" and "bed" in placed_by_kind:
                bed = placed_by_kind["bed"][0]
                bx, by = bed["position"][0], bed["position"][1]
                bw = bed["dims"][0]
                for side in (-1, 1):
                    nx = bx + side * (bw * 0.5 + w * 0.5 + 0.10)
                    ny = by
                    rect = _footprint_rect(nx, ny, w, d, bed["rotation_deg"])
                    if (
                        rect["x0"] >= wall_clearance_min_x and rect["x1"] <= wall_clearance_max_x
                        and rect["y0"] >= wall_clearance_min_y and rect["y1"] <= wall_clearance_max_y
                        and not any(_rect_overlap(rect, ob) for ob in occupied)
                    ):
                        placed_pos = (nx, ny, z0)
                        yaw = bed["rotation_deg"]
                        parent_item_id = bed["id"]
                        rel_type = "paired_with"
                        break
            if placed_pos is None:
                walls = _wall_anchor_candidates(room, (w, d, h), margin=0.14)
                rng.shuffle(walls)
                for _, span, fixed_c, wyaw, axis in walls:
                    if span[1] < span[0]:
                        continue
                    samples = [0.5 * (span[0] + span[1]), span[0] + 0.1, span[1] - 0.1] + [rng.uniform(span[0], span[1]) for _ in range(4)]
                    for u in samples:
                        u_clamped = max(span[0], min(span[1], u))
                        px, py = (u_clamped, fixed_c) if axis == "x" else (fixed_c, u_clamped)
                        rect = _footprint_rect(px, py, w, d, wyaw)
                        if (
                            rect["x0"] >= wall_clearance_min_x - 0.05 and rect["x1"] <= wall_clearance_max_x + 0.05
                            and rect["y0"] >= wall_clearance_min_y - 0.05 and rect["y1"] <= wall_clearance_max_y + 0.05
                            and not any(_rect_overlap(rect, dz) for dz in door_zones)
                            and not any(_rect_overlap(rect, vz) for vz in void_zones)
                            and not any(_rect_overlap(rect, ob) for ob in occupied)
                        ):
                            placed_pos = (px, py, z0)
                            yaw = wyaw
                            break
                    if placed_pos is not None:
                        break
        # 6. Center/open floor pieces (sofa, tables, bar, free chairs)
        if placed_pos is None and meta["support"] == "floor" and kind != "rug":
            if kind == "table_coffee" and "sofa" in placed_by_kind:
                sofa = placed_by_kind["sofa"][0]
                syaw = sofa["rotation_deg"]
                fy = -cos(radians(syaw))
                fx = sin(radians(syaw))
                tx = sofa["position"][0] + fx * (sofa["dims"][1] * 0.5 + d * 0.5 + 0.35)
                ty = sofa["position"][1] + fy * (sofa["dims"][1] * 0.5 + d * 0.5 + 0.35)
                rect = _footprint_rect(tx, ty, w, d, syaw)
                if (
                    rect["x0"] >= wall_clearance_min_x and rect["x1"] <= wall_clearance_max_x
                    and rect["y0"] >= wall_clearance_min_y and rect["y1"] <= wall_clearance_max_y
                    and not any(_rect_overlap(rect, ob) for ob in occupied)
                ):
                    placed_pos = (tx, ty, z0)
                    yaw = syaw
                    parent_item_id = sofa["id"]
                    rel_type = "grouped_with"
            if placed_pos is None:
                cands = [room["center"]] + [
                    (
                        rng.uniform(rb["min_x"] + w * 0.5 + 0.2, max(rb["min_x"] + w * 0.5 + 0.25, rb["max_x"] - w * 0.5 - 0.2)),
                        rng.uniform(rb["min_y"] + d * 0.5 + 0.2, max(rb["min_y"] + d * 0.5 + 0.25, rb["max_y"] - d * 0.5 - 0.2)),
                    )
                    for _ in range(10)
                ]
                for cx_try, cy_try in cands:
                    wyaw = rng.choice((0.0, 90.0, 180.0, 270.0))
                    rect = _footprint_rect(cx_try, cy_try, w, d, wyaw)
                    if (
                        rect["x0"] >= wall_clearance_min_x and rect["x1"] <= wall_clearance_max_x
                        and rect["y0"] >= wall_clearance_min_y and rect["y1"] <= wall_clearance_max_y
                        and not any(_rect_overlap(rect, dz) for dz in door_zones)
                        and not any(_rect_overlap(rect, vz) for vz in void_zones)
                        and not any(_rect_overlap(rect, ob) for ob in occupied)
                    ):
                        placed_pos = (cx_try, cy_try, z0)
                        yaw = wyaw
                        break

        if placed_pos is None:
            penalties += 1.0
            continue

        # Subtle narrative jitter for abandoned/heavily_used/recently_occupied rooms
        if meta["support"] == "floor" and kind != "rug":
            jx = rng.uniform(-ctx_cfg["jitter_xy"], ctx_cfg["jitter_xy"]) * 0.5
            jy = rng.uniform(-ctx_cfg["jitter_xy"], ctx_cfg["jitter_xy"]) * 0.5
            jrot = rng.uniform(-ctx_cfg["jitter_rot_deg"], ctx_cfg["jitter_rot_deg"])
            placed_pos = (placed_pos[0] + jx, placed_pos[1] + jy, placed_pos[2])
            yaw = (yaw + jrot) % 360.0
            occupied.append(_footprint_rect(placed_pos[0], placed_pos[1], w, d, yaw))

        item_id = f"{room['id']}_{kind}_{idx:02d}"
        item = {
            "id": item_id,
            "entity_id": stable_entity_id(spec.data["identity"]["id"], f"furniture/{item_id}"),
            "kind": kind,
            "room_id": room["id"],
            "floor_index": floor_plan["floor_index"],
            "layer": layer,
            "support": meta["support"],
            "position": [round(v, 4) for v in placed_pos],
            "rotation_deg": round(yaw, 2),
            "scale": [round(min(1.0, rw / w), 3), round(min(1.0, rd / d), 3), 1.0] if kind == "rug" else [1.0, 1.0, 1.0],
            "dims": list(tpl["dims"]),
            "practical": tpl["practical"],
            "interaction_anchor": _make_interaction_anchor(kind, placed_pos[0], placed_pos[1], z0, tpl["dims"], yaw),
            "parent_item_id": parent_item_id,
        }
        placements.append(item)
        placed_by_kind.setdefault(kind, []).append(item)
        if parent_item_id:
            relations.append({"child": item_id, "relation": rel_type or "grouped_with", "parent": parent_item_id})

    # Add tabletop functional & decorative props resting on tables, desks, nightstands, counters!
    for host_kind, prop_kinds in (
        ("desk", ("table_lamp", "book_stack", "mug_set")),
        ("table_dining", ("mug_set", "book_stack", "table_lamp")),
        ("nightstand", ("table_lamp",)),
        ("kitchen_counter", ("mug_set",)),
        ("tavern_bar", ("mug_set", "mug_set")),
    ):
        for host in placed_by_kind.get(host_kind, []):
            hx, hy, hz = host["position"]
            top_z = hz + host["dims"][2]
            for p_idx, pkind in enumerate(prop_kinds):
                ptpl = registry.get_template(pkind)
                if not layer_states.get(ptpl["meta"]["layer"], {}).get("enabled", True):
                    continue
                if density < 0.45 and pkind != "table_lamp":
                    continue
                ox = (-0.26 + p_idx * 0.28) * min(1.0, host["dims"][0] * 0.5)
                oy = rng.uniform(-0.10, 0.10)
                pid = f"{host['id']}_{pkind}_{p_idx:02d}"
                prop_item = {
                    "id": pid,
                    "entity_id": stable_entity_id(spec.data["identity"]["id"], f"prop/{pid}"),
                    "kind": pkind,
                    "room_id": room["id"],
                    "floor_index": floor_plan["floor_index"],
                    "layer": ptpl["meta"]["layer"],
                    "support": "tabletop",
                    "position": [round(hx + ox, 4), round(hy + oy, 4), round(top_z, 4)],
                    "rotation_deg": round(rng.uniform(0.0, 35.0), 2),
                    "scale": [1.0, 1.0, 1.0],
                    "dims": list(ptpl["dims"]),
                    "practical": ptpl["practical"],
                    "interaction_anchor": None,
                    "parent_item_id": host["id"],
                }
                placements.append(prop_item)
                relations.append({"child": pid, "relation": "rests_on", "parent": host["id"]})

    # Compute transparent candidate quality metrics (never fake global optimality)
    free_area = max(0.0, room["area_m2"] - sum((r["x1"] - r["x0"]) * (r["y1"] - r["y0"]) for r in occupied))
    score = round(len(placements) * 1.5 - penalties * 2.0 + min(4.0, free_area * 0.25), 3)
    return {
        "candidate_index": seed_offset,
        "room_id": room["id"],
        "score": score,
        "placed_count": len(placements),
        "skipped_count": int(penalties),
        "walkable_area_m2": round(free_area, 3),
        "placements": placements,
        "relations": relations,
        "collision_rects": occupied,
    }


def solve_and_furnish_interior(spec, floor_plans, collections, registry, spatial_graph, *, variant_index=None, num_candidates=3):
    """Evaluate candidate furniture arrangements per room, instantiate shared Blender meshes, and update SpatialGraph."""
    all_placements = []
    all_relations = []
    room_candidates = {}
    furniture_objs = {}
    room_collision_rects = {}
    chosen_variant = int(spec.data["appearance"].get("variant_index", 0) if variant_index is None else variant_index)
    manual_overrides = spec.data["generation"].get("manual_overrides", {}).get("furniture", {})
    layer_states = spec.data["generation"].get("layer_states", {})

    for fp in floor_plans:
        for room in fp["rooms"]:
            room_eid = room["entity_id"]
            spatial_graph.register(room_eid, "room", room["name"], parent_id=spec.data["identity"]["id"], room_id=room["id"], floor_index=fp["floor_index"])

            candidates = [_place_room_candidate(room, fp, spec, registry, seed_offset=k) for k in range(max(1, num_candidates))]
            ranked = sorted(candidates, key=lambda c: c["score"], reverse=True)
            picked = ranked[chosen_variant % len(ranked)]
            room_candidates[room["id"]] = [{"candidate": c["candidate_index"], "score": c["score"], "placed": c["placed_count"]} for c in ranked]
            room_collision_rects[room["id"]] = picked["collision_rects"]

            for item in picked["placements"]:
                if item["id"] in manual_overrides:
                    ov = manual_overrides[item["id"]]
                    item = {**item, **ov}
                all_placements.append(item)
                tpl = registry.get_template(item["kind"])
                target_col = collections["decor"] if item["layer"] in ("decorative_props", "functional_props", "surface_wear") else collections["furniture"]
                obj = bpy.data.objects.new(f"Furn_{item['id']}", tpl["mesh"])
                target_col.objects.link(obj)
                obj.location = tuple(item["position"])
                obj.rotation_euler.z = radians(item["rotation_deg"])
                obj.scale = tuple(item["scale"])
                obj["atelier_entity_id"] = item["entity_id"]
                obj["atelier_furniture_id"] = item["id"]
                obj["atelier_furniture_kind"] = item["kind"]
                obj["atelier_interior_role"] = "furniture"
                obj["atelier_room_id"] = room["id"]
                obj["atelier_floor_index"] = item["floor_index"]
                obj["atelier_layer"] = item["layer"]
                if item["parent_item_id"]:
                    obj["atelier_parent_item"] = item["parent_item_id"]
                if item["practical"]:
                    obj["atelier_practical"] = True
                obj.hide_viewport = not layer_states.get(item["layer"], {}).get("visible", True)
                obj.hide_render = not layer_states.get(item["layer"], {}).get("visible", True)
                furniture_objs[item["id"]] = obj

                parent_eid = stable_entity_id(spec.data["identity"]["id"], f"furniture/{item['parent_item_id']}") if item["parent_item_id"] else room_eid
                spatial_graph.register(item["entity_id"], "furniture", item["kind"], parent_id=parent_eid, furniture_id=item["id"], room_id=room["id"])

            all_relations.extend(picked["relations"])

    return {
        "placements": all_placements,
        "relations": all_relations,
        "candidates_by_room": room_candidates,
        "objects": furniture_objs,
        "collision_rects": room_collision_rects,
    }
