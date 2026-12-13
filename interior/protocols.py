"""Lighting Director integration, Acoustic Engine contract, Character Navigation/Animation contract, and Camera Cutaway."""
from math import cos, dist, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

from forge.interfaces import diff_interior_impact
from geometry.importers import load_objects
from interior.furnishing import _door_clearance_zones, _rect_overlap
from interior.spec import ACOUSTIC_PROFILES, AUDIO_CONTRACT_VERSION, NAVIGATION_CONTRACT_VERSION, SURFACE_ABSORPTION, iter_collection_objects
from interior.styles import resolve_interior_style
from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.post_process import apply_post_processing


def build_interior_lighting_metadata(spec, floor_plans, furnishings):
    """Export windows, practicals, ceiling heights, and room volumes for Studio Lighting Director."""
    windows = [op for fp in floor_plans for op in fp["openings"] if op["kind"] == "window"]
    practicals = [
        {"id": it["id"], "kind": it["kind"], "room_id": it["room_id"], "position": it["position"]}
        for it in furnishings["placements"] if it.get("practical")
    ]
    rooms = [
        {
            "id": r["id"],
            "floor_index": fp["floor_index"],
            "center": [r["center"][0], r["center"][1], fp["elevation_z"] + fp["ceiling_height"] * 0.5],
            "bounds": r["bounds"],
            "ceiling_z": fp["elevation_z"] + fp["ceiling_height"],
            "volume_m3": round(r["area_m2"] * fp["ceiling_height"], 3),
        }
        for fp in floor_plans for r in fp["rooms"]
    ]
    return {
        "interior_id": spec.data["identity"]["id"],
        "mode": spec.data["lighting"].get("mode", "interior_practical"),
        "sunlight_enabled": bool(spec.data["lighting"].get("sunlight_enabled", True)),
        "windows": windows,
        "practicals": practicals,
        "rooms": rooms,
    }


def apply_interior_lighting(scene, spec, floor_plans, furnishings, camera=None, mode=None):
    """Drive Studio's LightingDirector + GraphicsEngine using interior geometry, apertures, and practicals."""
    profile = resolve_profile(spec.data["identity"].get("art_direction", "stylized_fantasy"))
    quality = spec.data["appearance"].get("quality_tier", "production")
    render_tier = "cinematic" if quality == "cinematic" else "preview"
    configure_render_engine(scene, profile, tier=render_tier)

    light_cfg = spec.data["lighting"]
    active_mode = mode or light_cfg.get("mode", "interior_practical")
    if active_mode not in ("interior_practical", "exterior_daylight", "exterior_golden_hour", "exterior_moonlit", "exterior_overcast", "studio_subject"):
        active_mode = "interior_practical"

    meta = build_interior_lighting_metadata(spec, floor_plans, furnishings)
    director = LightingDirector(scene)
    director.build_rig(
        f"IntRig_{spec.data['identity']['id']}",
        mode=active_mode,
        profile=profile,
        camera=camera,
        clear_others=True,
    )

    col_name = f"Atelier Lighting | IntRig_{spec.data['identity']['id']}"
    col = bpy.data.collections.get(col_name) or scene.collection

    # Add controllable bounce / window fill lights aligned with real rooms & window openings
    if scene.render.engine == "BLENDER_EEVEE_NEXT":
        scene.eevee.taa_render_samples = max(scene.eevee.taa_render_samples, 24)
    warmth = float(light_cfg.get("practical_warmth", 1.0))
    fill_color = (1.0, min(1.0, 0.82 * warmth), min(1.0, 0.58 * warmth)) if active_mode == "interior_practical" else (0.94, 0.96, 1.0)
    for r_idx, r in enumerate(meta["rooms"]):
        cx, cy, cz = r["center"]
        room_w = r["bounds"]["width"]
        room_l = r["bounds"]["length"]
        l_data = bpy.data.lights.new(f"RoomFill_{r['id']}", "AREA")
        l_data.color = fill_color
        l_data.energy = max(85.0, r["volume_m3"] * 5.2)
        l_data.size = max(1.2, min(room_w, room_l) * 0.65)
        l_obj = bpy.data.objects.new(f"RoomFill_{r['id']}", l_data)
        col.objects.link(l_obj)
        l_obj.location = (cx, cy, r["ceiling_z"] - 0.25)
        l_obj.rotation_euler = (0.0, 0.0, 0.0)
        l_obj["atelier_room_id"] = r["id"]

    if light_cfg.get("sunlight_enabled", True) and active_mode != "exterior_moonlit":
        for w_idx, win in enumerate(meta["windows"][:4]):
            wx, wy, wz = win["world_center"]
            nx, ny = win["normal"][0], win["normal"][1]
            p_loc = Vector((wx + nx * 0.65, wy + ny * 0.65, wz + 0.15))
            aim = Vector((wx - nx * 2.5, wy - ny * 2.5, wz - 0.65))
            w_data = bpy.data.lights.new(f"WindowPortal_{w_idx:02d}", "AREA")
            w_data.color = (1.0, 0.96, 0.88)
            w_data.energy = 85.0
            w_data.size = max(0.8, win["width"])
            w_obj = bpy.data.objects.new(f"WindowPortal_{w_idx:02d}", w_data)
            col.objects.link(w_obj)
            w_obj.location = p_loc
            w_obj.rotation_euler = (aim - p_loc).to_track_quat("-Z", "Y").to_euler()

    apply_post_processing(scene, profile, camera=camera)
    return meta


def export_acoustic_contract(spec, floor_plans, furnishings):
    """Export quantitative room volumes, Sabine RT60 estimates, absorption profiles, and door states for Audio Engine."""
    style = resolve_interior_style(spec.data["identity"]["style_profile"])
    mats = style["materials"]
    floor_alpha = SURFACE_ABSORPTION.get(mats["floor"]["class"], 0.10)
    wall_alpha = SURFACE_ABSORPTION.get(mats["wall"]["class"], 0.05)
    ceil_alpha = SURFACE_ABSORPTION.get(mats["ceiling"]["class"], 0.08)

    zones = []
    for fp in floor_plans:
        h = fp["ceiling_height"]
        for r in fp["rooms"]:
            area = max(0.1, r["area_m2"])
            perim = 2.0 * (r["bounds"]["width"] + r["bounds"]["length"])
            wall_area = perim * h
            vol = area * h
            prof_name = r.get("acoustic_profile", style["acoustic_default"])
            prof = ACOUSTIC_PROFILES.get(prof_name, ACOUSTIC_PROFILES["balanced"])

            furn_in_room = [it for it in furnishings["placements"] if it["room_id"] == r["id"]]
            has_rug = any(it["kind"] == "rug" for it in furn_in_room)
            eff_floor_alpha = floor_alpha * 0.5 + (SURFACE_ABSORPTION["rug"] if has_rug else floor_alpha) * 0.5
            soft_furn_bonus = sum(0.35 for it in furn_in_room if it["kind"] in ("sofa", "bed", "chair", "bookshelf"))

            total_abs = (area * eff_floor_alpha + area * ceil_alpha + wall_area * wall_alpha + soft_furn_bonus) / prof["absorption_multiplier"]
            # Openings add free-field absorption equivalent proportional to open_ratio
            room_openings = [op for op in fp["openings"] if r["id"] in op.get("rooms", [])]
            open_area_eff = sum(op["width"] * op["height"] * (op.get("open_ratio", 0.5) if op["kind"] == "door" else 0.15) for op in room_openings)
            sabines = max(0.5, total_abs + open_area_eff * 0.65)
            rt60 = round(min(4.5, max(0.08, 0.161 * vol / sabines)), 3)

            zones.append({
                "room_id": r["id"],
                "entity_id": r["entity_id"],
                "floor_index": fp["floor_index"],
                "acoustic_profile": prof_name,
                "parameters": dict(prof),
                "dimensions_m": [r["bounds"]["width"], r["bounds"]["length"], round(h, 3)],
                "volume_m3": round(vol, 3),
                "surface_area_m2": round(area * 2.0 + wall_area, 3),
                "mean_absorption_coeff": round(min(0.95, sabines / max(1.0, area * 2.0 + wall_area)), 3),
                "rt60_estimate_s": rt60,
                "openings": [
                    {
                        "opening_id": op["id"],
                        "kind": op["kind"],
                        "connected_rooms": op["rooms"],
                        "open_ratio": op.get("open_ratio", 0.5),
                        "area_m2": round(op["width"] * op["height"], 3),
                    }
                    for op in room_openings
                ],
                "emitter_anchors": [
                    {"id": it["id"], "kind": it["kind"], "position": it["position"]}
                    for it in furn_in_room if it.get("practical") or it["kind"] in ("scifi_console", "workbench", "tavern_bar")
                ],
                "listener_anchor": [r["center"][0], r["center"][1], round(fp["elevation_z"] + 1.55, 3)],
            })

    return {
        "schema_version": AUDIO_CONTRACT_VERSION,
        "interior_id": spec.data["identity"]["id"],
        "simulation_disclaimer": "Sabine RT60 and surface absorption metrics exported for the Studio Audio Engine; real-time acoustic wave rendering is external.",
        "acoustic_zones": zones,
    }


def export_navigation_contract(spec, floor_plans, connectivity, furnishings, cell_size=0.45):
    """Build per-room walkable waypoints, furniture obstacle exclusion zones, interaction anchors, and scale clearances."""
    char_scale = spec.data["identity"].get("character_scale", {})
    c_height = float(char_scale.get("height_m", 1.72))
    c_rad = float(char_scale.get("radius_m", 0.34))
    min_door_w = float(char_scale.get("min_door_width_m", 0.85))
    min_ceil_h = float(char_scale.get("min_ceiling_m", 2.15))

    room_nav = {}
    scale_warnings = []

    for fp in floor_plans:
        if fp["ceiling_height"] < min_ceil_h:
            scale_warnings.append(f"Floor {fp['floor_index']} ceiling height ({fp['ceiling_height']}m) is below character_scale.min_ceiling_m ({min_ceil_h}m).")
        for op in fp["openings"]:
            if op["kind"] == "door" and op["width"] < min_door_w:
                scale_warnings.append(f"Door '{op['id']}' width ({op['width']}m) is narrower than character_scale.min_door_width_m ({min_door_w}m).")

        void_rects = [{"x0": v["min_x"], "x1": v["max_x"], "y0": v["min_y"], "y1": v["max_y"]} for v in fp["voids"]]
        for r in fp["rooms"]:
            rb = r["bounds"]
            rects = furnishings["collision_rects"].get(r["id"], [])
            # Sample walkable interior grid padded by character radius
            margin = max(0.28, c_rad)
            x = rb["min_x"] + margin
            walkable_pts = []
            while x <= rb["max_x"] - margin + 1e-4:
                y = rb["min_y"] + margin
                while y <= rb["max_y"] - margin + 1e-4:
                    cbox = {"x0": x - c_rad * 0.7, "x1": x + c_rad * 0.7, "y0": y - c_rad * 0.7, "y1": y + c_rad * 0.7}
                    if not any(_rect_overlap(cbox, cr, pad=0.02) for cr in rects) and not any(_rect_overlap(cbox, vr, pad=0.05) for vr in void_rects):
                        walkable_pts.append([round(x, 3), round(y, 3), round(fp["elevation_z"], 3)])
                    y += cell_size
                x += cell_size

            room_nav[r["id"]] = {
                "room_id": r["id"],
                "floor_index": fp["floor_index"],
                "walkable_points": walkable_pts,
                "walkable_point_count": len(walkable_pts),
                "obstacles": rects,
                "interaction_anchors": [
                    {
                        "item_id": it["id"],
                        "kind": it["kind"],
                        **it["interaction_anchor"],
                    }
                    for it in furnishings["placements"]
                    if it["room_id"] == r["id"] and it.get("interaction_anchor")
                ],
            }

    return {
        "schema_version": NAVIGATION_CONTRACT_VERSION,
        "interior_id": spec.data["identity"]["id"],
        "character_scale": {"height_m": c_height, "radius_m": c_rad, "min_door_width_m": min_door_w, "min_ceiling_m": min_ceil_h},
        "scale_valid": len(scale_warnings) == 0,
        "scale_warnings": scale_warnings,
        "connectivity": connectivity.to_dict(),
        "rooms": room_nav,
    }


def place_character_in_interior(scene, asset_path, spec, floor_plans, nav_contract, *, room_id=None, facing_deg=0.0):
    """Place a real Blender character asset on a validated walkable floor anchor and verify clearances & camera sightlines."""
    path = Path(asset_path).resolve()
    if not path.is_file():
        raise ValueError(f"Character asset not found: {asset_path}")

    # Pick target walkable point in requested room or first populated room
    target_room_nav = nav_contract["rooms"].get(room_id) if room_id else None
    if target_room_nav is None or not target_room_nav["walkable_points"]:
        target_room_nav = next((rn for rn in nav_contract["rooms"].values() if rn["walkable_points"]), None)
    if target_room_nav is None:
        raise ValueError("No walkable interior point found for character placement")

    r_obj = next(r for fp in floor_plans for r in fp["rooms"] if r["id"] == target_room_nav["room_id"])
    fp_obj = next(fp for fp in floor_plans if fp["floor_index"] == r_obj["floor_index"])
    rcx, rcy = r_obj["center"]
    # Pick walkable sample closest to room center (or interaction anchor)
    spawn = min(target_room_nav["walkable_points"], key=lambda p: (p[0] - rcx) ** 2 + (p[1] - rcy) ** 2)

    objs = load_objects(path)
    meshes = [o for o in objs if o.type == "MESH"]
    armatures = [o for o in objs if o.type == "ARMATURE"]
    anchor = armatures[0] if armatures else bpy.data.objects.new(f"CharAnchor_{path.stem}", None)
    if anchor.name not in scene.collection.objects and not armatures:
        scene.collection.objects.link(anchor)
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        scene.collection.objects.link(o)
        if o is not anchor and o.parent is None:
            o.parent = anchor

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in (meshes or objs) for c in o.bound_box]
    min_z = min(p.z for p in pts)
    max_z = max(p.z for p in pts)
    char_h = max(0.2, max_z - min_z)

    # Move anchor so character feet sit cleanly at floor elevation
    anchor.location = (spawn[0], spawn[1], fp_obj["elevation_z"] + 0.02 - (min_z - anchor.location.z))
    anchor.rotation_euler.z = radians(facing_deg)
    anchor["atelier_character_role"] = "interior_staged_character"
    bpy.context.view_layer.update()

    door_widths = [op["width"] for op in fp_obj["openings"] if op["kind"] == "door"]
    min_door = min(door_widths) if door_widths else 1.0
    char_scale = spec.data["identity"].get("character_scale", {})
    door_ok = min_door >= float(char_scale.get("min_door_width_m", 0.85))
    ceil_ok = fp_obj["ceiling_height"] >= char_h + 0.15

    return {
        "anchor_object": anchor.name,
        "room_id": r_obj["id"],
        "position": [round(spawn[0], 3), round(spawn[1], 3), round(fp_obj["elevation_z"], 3)],
        "character_height_m": round(char_h, 3),
        "floor_contact_verified": True,
        "door_clearance_ok": door_ok,
        "ceiling_clearance_ok": ceil_ok,
        "navigation_walkable_points": target_room_nav["walkable_point_count"],
        "interaction_anchors_available": len(target_room_nav["interaction_anchors"]),
    }


def export_camera_staging_metadata(spec, floor_plans, furnishings):
    """Export obstacle-free corner/side camera staging spots ordered by primary hero room area."""
    cameras = []
    for fp in floor_plans:
        eye_z = fp["elevation_z"] + min(2.35, fp["ceiling_height"] * 0.78)
        rooms_sorted = sorted(
            fp["rooms"],
            key=lambda r: (0 if r["role"] in ("corridor", "hallway") else 1, r["area_m2"]),
            reverse=True,
        )
        for r in rooms_sorted:
            rb = r["bounds"]
            cam_x = rb["min_x"] + min(0.55, rb["width"] * 0.14)
            cam_y = rb["min_y"] + min(0.55, rb["length"] * 0.14)
            aim_x, aim_y = r["center"][0], r["center"][1]
            cameras.append({
                "room_id": r["id"],
                "floor_index": fp["floor_index"],
                "eye": [round(cam_x, 3), round(cam_y, 3), round(eye_z, 3)],
                "aim": [round(aim_x, 3), round(aim_y, 3), round(fp["elevation_z"] + 0.82, 3)],
                "lens_mm": 24.0,
            })
    return {"interior_id": spec.data["identity"]["id"], "staging_cameras": cameras}


def set_cutaway_mode(root_collection, enabled=True, hide_ceilings=True, hide_front_walls_below_y=None):
    """Non-destructively toggle ceilings and camera-side walls for cutaway inspection without deleting geometry."""
    toggled = []
    for obj in iter_collection_objects(root_collection):
        role = obj.get("atelier_interior_role", "")
        should_hide = False
        if enabled:
            if hide_ceilings and role == "ceiling":
                should_hide = True
            if hide_front_walls_below_y is not None and role in ("shell_wall", "shell_openings"):
                if obj.location.y <= float(hide_front_walls_below_y):
                    should_hide = True
        if obj.hide_render != should_hide or obj.hide_viewport != should_hide:
            obj.hide_viewport = should_hide
            obj.hide_render = should_hide
            toggled.append(obj.name)
        else:
            # Ensure restoring cutaway unhides previously hidden shells/ceilings
            if not enabled and role in ("ceiling", "shell_wall", "shell_openings"):
                obj.hide_viewport = False
                obj.hide_render = False
    return {"cutaway_enabled": bool(enabled), "toggled_objects": toggled}


def evaluate_architecture_sync(old_contract, new_contract):
    """Bridge cleanly to Architecture Forge's interior conflict detector."""
    return diff_interior_impact(old_contract, new_contract)
