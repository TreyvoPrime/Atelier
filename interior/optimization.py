"""Hardware-aware Interior Optimization: selective floor/room loading, instancing, and camera LOD."""
from interior.spec import iter_collection_objects
from studio.graphics_engine import detect_graphics_capabilities
from studio.hardware import probe


def resolve_interior_hardware_profile(mode="auto"):
    """Determine conservative vs high-detail interior rendering presets from local workstation hardware."""
    if mode in ("portable", "desktop", "cinematic"):
        resolved = mode
    else:
        try:
            hw = probe()
            resolved = hw.get("recommended", "desktop")
        except Exception:
            resolved = "desktop"
    caps = detect_graphics_capabilities(include_system_probe=False)
    presets = {
        "portable": {"max_active_rooms": 4, "prop_cull_distance": 12.0, "detail_cap": 0.55},
        "desktop": {"max_active_rooms": 16, "prop_cull_distance": 24.0, "detail_cap": 0.90},
        "cinematic": {"max_active_rooms": 64, "prop_cull_distance": 60.0, "detail_cap": 1.0},
    }
    return {"mode": resolved, "presets": presets[resolved], "graphics": caps}


def set_selective_room_visibility(root_collection, *, active_rooms=None, active_floors=None, camera_pos=None, prop_cull_distance=None):
    """Non-destructively filter visible rooms/floors/distant props to keep large multi-story scenes fast."""
    active_r = set(active_rooms) if active_rooms is not None else None
    active_f = set(active_floors) if active_floors is not None else None
    hidden = []
    shown = []

    for obj in iter_collection_objects(root_collection):
        rid = obj.get("atelier_room_id")
        fl = obj.get("atelier_floor_index")
        layer = obj.get("atelier_layer", "")
        should_hide = False

        if active_f is not None and fl is not None and int(fl) not in active_f:
            should_hide = True
        if active_r is not None and rid is not None and str(rid) not in active_r:
            should_hide = True
        if not should_hide and camera_pos is not None and prop_cull_distance is not None:
            if layer in ("decorative_props", "functional_props"):
                dx = obj.location.x - camera_pos[0]
                dy = obj.location.y - camera_pos[1]
                dz = obj.location.z - camera_pos[2]
                if (dx * dx + dy * dy + dz * dz) ** 0.5 > float(prop_cull_distance):
                    should_hide = True

        obj.hide_viewport = should_hide
        obj.hide_render = should_hide
        (hidden if should_hide else shown).append(obj.name)

    return {"visible_count": len(shown), "culled_count": len(hidden)}
