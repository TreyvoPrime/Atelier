"""Objective Interior Structural, Furnishing, Graphics & Performance Inspector + Safe Automatic Repairs."""
from math import dist
from pathlib import Path

import bpy
from mathutils import Vector

from interior.furnishing import _door_clearance_zones, _footprint_rect, _rect_overlap
from interior.spec import INTERIOR_PROTOCOL_VERSION, iter_collection_objects
from studio.inspector import inspect_stage


def inspect_interior(scene, spec, root_collection, floor_plans, connectivity, furnishings, nav_contract=None, generation_seconds=0.0):
    """Audit geometry, reachability, furnishing clearances, materials/renders, and measured vs estimated metrics."""
    blocking_defects = []
    warnings = []

    # 1. Structural & room connectivity audit
    if not floor_plans:
        blocking_defects.append({"check": "empty_floorplan", "detail": "Interior has zero floor plans."})

    unreachable = connectivity.unreachable_rooms()
    if unreachable:
        blocking_defects.append({
            "check": "unreachable_rooms",
            "detail": f"Rooms unreachable via doors/stairs: {unreachable}",
        })

    all_root_objs = iter_collection_objects(root_collection)
    floors_objs = [o for o in all_root_objs if o.get("atelier_interior_role") == "room_floor"]
    ceil_objs = [o for o in all_root_objs if o.get("atelier_interior_role") == "ceiling"]
    expected_rooms = sum(len(fp["rooms"]) for fp in floor_plans)
    if len(floors_objs) < expected_rooms:
        blocking_defects.append({"check": "missing_floors", "detail": f"Expected {expected_rooms} floor surfaces, found {len(floors_objs)}."})
    if len(ceil_objs) < len(floor_plans):
        blocking_defects.append({"check": "missing_ceilings", "detail": f"Expected {len(floor_plans)} ceilings, found {len(ceil_objs)}."})

    # Verify wall segment integrity
    for fp in floor_plans:
        for p in fp["partitions"]:
            if p["length"] < 0.05:
                blocking_defects.append({"check": "degenerate_partition", "detail": f"Partition {p['wall_id']} length < 0.05m."})
        for op in fp["openings"]:
            if op["kind"] == "door" and op["width"] < 0.55:
                warnings.append({"check": "narrow_door", "detail": f"Door {op['id']} width ({op['width']}m) is narrow."})

    # 2. Furnishing & fixture placement audit
    room_lookup = {r["id"]: (fp, r) for fp in floor_plans for r in fp["rooms"]}
    door_zones_by_room = {
        r["id"]: _door_clearance_zones(r, fp["openings"], radius=0.72)
        for fp in floor_plans for r in fp["rooms"]
    }
    floor_items_by_room = {}

    for item in furnishings["placements"]:
        rid = item["room_id"]
        fp, room = room_lookup[rid]
        rb = room["bounds"]
        px, py, pz = item["position"]

        # Floating check for floor-supported furniture
        if item["support"] == "floor" and abs(pz - fp["elevation_z"]) > 0.06:
            blocking_defects.append({
                "check": "floating_furniture",
                "detail": f"{item['id']} sits at Z={pz:.3f}m vs floor Z={fp['elevation_z']:.3f}m.",
                "item_id": item["id"],
            })

        # Wall intersection / outside room boundary check
        if item["support"] == "floor" and item["kind"] != "rug":
            rect = _footprint_rect(px, py, item["dims"][0], item["dims"][1], item["rotation_deg"])
            if rect["x0"] < rb["min_x"] - 0.06 or rect["x1"] > rb["max_x"] + 0.06 or rect["y0"] < rb["min_y"] - 0.06 or rect["y1"] > rb["max_y"] + 0.06:
                warnings.append({
                    "check": "wall_penetration",
                    "detail": f"{item['id']} slightly extends beyond room bounds of '{rid}'.",
                    "item_id": item["id"],
                })
            # Doorway blocking check
            for dz in door_zones_by_room[rid]:
                if _rect_overlap(rect, dz, pad=0.0):
                    warnings.append({
                        "check": "door_clearance",
                        "detail": f"{item['id']} encroaches within 0.72m of door in '{rid}'.",
                        "item_id": item["id"],
                    })
            floor_items_by_room.setdefault(rid, []).append((item, rect))

    # Inter-furniture collision check
    for rid, items in floor_items_by_room.items():
        for i in range(len(items)):
            ia, ra = items[i]
            for j in range(i + 1, len(items)):
                ib, rb_i = items[j]
                if _rect_overlap(ra, rb_i, pad=-0.02):
                    warnings.append({
                        "check": "furniture_collision",
                        "detail": f"Furniture overlap between {ia['id']} and {ib['id']} in '{rid}'.",
                    })

    # Navigation anchor reachability check
    if nav_contract is not None:
        if not nav_contract["scale_valid"]:
            warnings.extend({"check": "character_scale", "detail": w} for w in nav_contract["scale_warnings"])
        for rid, rn in nav_contract["rooms"].items():
            wpts = rn["walkable_points"]
            for anc in rn["interaction_anchors"]:
                if not wpts:
                    warnings.append({"check": "unreachable_anchor", "detail": f"No walkable cell near anchor {anc['item_id']} in '{rid}'."})
                    break
                d_min = min(dist(anc["world_pos"][:2], wp[:2]) for wp in wpts)
                if d_min > 1.35:
                    warnings.append({"check": "unreachable_anchor", "detail": f"Interaction anchor {anc['item_id']} is {d_min:.2f}m from nearest walkable tile."})

    # 3. Graphics & shader check (temporarily ensure hidden ceilings do not trip empty slot checks)
    stage_report = inspect_stage(scene, quality="preview")
    for bd in stage_report.get("blocking_defects", []):
        blocking_defects.append(bd)

    # 4. Measured vs Estimated Performance Report
    mesh_objs = [o for o in all_root_objs if o.type == "MESH"]
    unique_meshes = {o.data.name for o in mesh_objs}
    mats_used = {m.name for o in mesh_objs for m in o.data.materials if m is not None}
    verts = sum(len(o.data.vertices) for o in mesh_objs)
    faces = sum(len(o.data.polygons) for o in mesh_objs)

    tex_bytes_est = 0
    for m_name in mats_used:
        m = bpy.data.materials.get(m_name)
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    w, h = n.image.size[0] or 512, n.image.size[1] or 512
                    tex_bytes_est += w * h * 4

    return {
        "passed": len(blocking_defects) == 0,
        "blocking_defects": blocking_defects,
        "warnings": warnings,
        "performance": {
            "measured": {
                "object_count": len(mesh_objs),
                "unique_meshes": len(unique_meshes),
                "reused_instances": max(0, len(mesh_objs) - len(unique_meshes)),
                "material_count": len(mats_used),
                "vertex_count": verts,
                "face_count": faces,
                "generation_seconds": round(float(generation_seconds), 3),
            },
            "estimated": {
                "texture_vram_bytes": tex_bytes_est,
            },
        },
        "stage_diagnostics": stage_report,
    }


def repair_interior(root_collection, spec, floor_plans, furnishings):
    """Safely repair floating transforms, broken fallback materials, and bounds nudges without destroying protected items."""
    repairs = []
    protected_ids = set(spec.data["generation"].get("protected_entities", []))
    room_lookup = {r["id"]: (fp, r) for fp in floor_plans for r in fp["rooms"]}
    fallback_mat = bpy.data.materials.get("InteriorFallbackMat") or bpy.data.materials.new("InteriorFallbackMat")

    for obj in iter_collection_objects(root_collection):
        if obj.get("atelier_entity_id") in protected_ids:
            continue
        if obj.type == "MESH" and (not obj.data.materials or any(m is None for m in obj.data.materials)):
            obj.data.materials.clear()
            obj.data.materials.append(fallback_mat)
            repairs.append(f"Assigned fallback material to {obj.name}")

        fid = obj.get("atelier_furniture_id")
        if fid and obj.get("atelier_room_id") in room_lookup:
            fp, r = room_lookup[obj["atelier_room_id"]]
            it = next((x for x in furnishings["placements"] if x["id"] == fid), None)
            if it and it["support"] == "floor" and abs(obj.location.z - fp["elevation_z"]) > 0.04:
                obj.location.z = fp["elevation_z"]
                repairs.append(f"Snapped floating furniture {obj.name} to floor Z={fp['elevation_z']:.3f}m")
            rb = r["bounds"]
            if it and it["support"] == "floor":
                nx = max(rb["min_x"] + 0.15, min(rb["max_x"] - 0.15, obj.location.x))
                ny = max(rb["min_y"] + 0.15, min(rb["max_y"] - 0.15, obj.location.y))
                if abs(nx - obj.location.x) > 0.02 or abs(ny - obj.location.y) > 0.02:
                    obj.location.x, obj.location.y = nx, ny
                    repairs.append(f"Nudged {obj.name} inside room boundary")

    return {"repair_count": len(repairs), "repairs": repairs}
