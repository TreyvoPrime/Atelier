"""Reusable Radawn Urban District & Layered Capital Assembler (no Slavic World assets)."""
from math import atan2, cos, degrees, pi, radians, sin
from random import Random


DISTRICT_PROFILES = {
    "lower_ward": {"elevation_m": 12.2, "district_mode": "lower", "floors": (2, 3), "wall_styles": ("brick", "plaster"), "density": 0.88},
    "market_ward": {"elevation_m": 13.6, "district_mode": "market", "floors": (2, 3), "wall_styles": ("plaster", "brick"), "density": 0.84},
    "noble_promenade": {"elevation_m": 15.6, "district_mode": "upper", "floors": (3, 4), "wall_styles": ("plaster",), "density": 0.78},
    "citadel_acropolis": {"elevation_m": 22.0, "district_mode": "upper", "floors": (3, 4), "wall_styles": ("plaster",), "density": 0.92},
}


def organic_street_spine(start_xy, end_xy, *, bend_m=3.2, steps=8):
    """Generate a smooth gently curving medieval street centerline."""
    x0, y0 = float(start_xy[0]), float(start_xy[1])
    x1, y1 = float(end_xy[0]), float(end_xy[1])
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        x = x0 + (x1 - x0) * t + bend_m * sin(t * pi)
        y = y0 + (y1 - y0) * t
        pts.append((round(x, 3), round(y, 3)))
    return pts


def build_radawn_district_plan(*, seed=42, ward="market_ward", street_start=(0.0, 18.0), street_end=(0.0, 66.0), bend_m=2.6, layout_version=1, height_sampler=None):
    """Build a deterministic, reusable urban layout with layered elevation, street curves, props & trees."""
    rng = Random(seed)
    cfg = DISTRICT_PROFILES[ward]
    spine = organic_street_spine(street_start, street_end, bend_m=bend_m, steps=6)
    if layout_version == 2:
        from forge.urban_grammar import plan_ward
        return plan_ward(spine, mode=cfg["district_mode"], ward=ward, seed=seed,
                         elevation=cfg["elevation_m"], height=height_sampler)
    if layout_version != 1:
        raise ValueError("Unsupported district layout version")
    buildings = []
    props = []
    trees = []

    for idx in range(len(spine) - 1):
        ax, ay = spine[idx]
        bx, by = spine[idx + 1]
        yaw = degrees(atan2(by - ay, bx - ax))
        for side in (-1, 1):
            nx = -sin(radians(yaw)) * side
            ny = cos(radians(yaw)) * side
            bx_pos = round(ax + nx * 7.8, 3)
            by_pos = round(ay + ny * 7.8, 3)
            floors = rng.choice(cfg["floors"])
            w_style = rng.choice(cfg["wall_styles"])
            buildings.append({
                "id": f"{ward}_bldg_{idx}_{'L' if side < 0 else 'R'}",
                "x": bx_pos,
                "y": by_pos,
                "z": cfg["elevation_m"],
                "yaw_deg": round(yaw + (90.0 if side < 0 else -90.0), 1),
                "width_units": rng.choice((3, 4)),
                "depth_units": 2,
                "floors": floors,
                "wall_style": w_style,
                "district_mode": cfg["district_mode"],
                "has_balcony": floors >= 2 and rng.random() < 0.75,
                "has_tower": floors >= 3 and rng.random() < 0.35,
            })

        # Commercial market props & environmental storytelling along street edges
        if ward in ("market_ward", "lower_ward") and idx % 2 == 0:
            side = -1 if (idx // 2) % 2 == 0 else 1
            px = round(ax + (-sin(radians(yaw)) * side) * 4.2, 3)
            py = round(ay + (cos(radians(yaw)) * side) * 4.2, 3)
            props.append({"asset": "Stall_Empty.fbx", "x": px, "y": py, "z": cfg["elevation_m"], "yaw_deg": round(yaw + (90.0 if side < 0 else -90.0), 1)})
            props.append({"asset": "Barrel_Apples.fbx" if idx % 4 == 0 else "FarmCrate_Carrot.fbx", "x": round(px + side * 0.9, 3), "y": round(py + 0.6, 3), "z": cfg["elevation_m"], "yaw_deg": round(yaw, 1)})
            props.append({"asset": "Bench.fbx", "x": round(px, 3), "y": round(py - 1.4, 3), "z": cfg["elevation_m"], "yaw_deg": round(yaw + (90.0 if side < 0 else -90.0), 1)})
        if idx % 2 == 1:
            tx = round(ax + sin(radians(yaw)) * 4.6, 3)
            ty = round(ay - cos(radians(yaw)) * 4.6, 3)
            trees.append({"asset": rng.choice(("CommonTree_1.fbx", "CommonTree_2.fbx", "CommonTree_4.fbx")), "x": tx, "y": ty, "z": cfg["elevation_m"], "yaw_deg": round(rng.uniform(0, 360), 1)})

    return {
        "ward": ward,
        "elevation_m": cfg["elevation_m"],
        "district_mode": cfg["district_mode"],
        "spine": spine,
        "buildings": buildings,
        "props": props,
        "trees": trees,
        "landmarks": [
            {"type": "palace_citadel", "x": 6.0, "y": street_end[1] + 28.0, "z": DISTRICT_PROFILES["citadel_acropolis"]["elevation_m"]},
            {"type": "plaza_fountain", "x": spine[len(spine) // 2][0], "y": spine[len(spine) // 2][1], "z": cfg["elevation_m"]},
        ],
    }


def instantiate_radawn_district(kit, collection, plan, *, height_sampler=None):
    """Instantiate a build_radawn_district_plan into Blender via ModularKitLibrary."""
    if plan.get("layout_version") == 2:
        from forge.urban_builder import instantiate_ward
        return [row["anchor"] for row in instantiate_ward(collection, plan, height_sampler=height_sampler)]
    from forge.modular_kitbash import place_modular_palace_complex, place_modular_townhouse

    spawned = []
    for idx, b in enumerate(plan["buildings"]):
        z = float(height_sampler(b["x"], b["y"])) if height_sampler else float(b["z"])
        obj = place_modular_townhouse(
            kit, collection, (b["x"], b["y"], z), b["yaw_deg"],
            width_units=b["width_units"], depth_units=b["depth_units"], floors=b["floors"],
            wall_style=b["wall_style"], district_mode=b["district_mode"],
            has_balcony=b["has_balcony"], has_tower=b["has_tower"], seed=100 + idx, name=b["id"],
        )
        spawned.append(obj)

    for idx, p in enumerate(plan["props"]):
        z = float(height_sampler(p["x"], p["y"])) if height_sampler else float(p["z"])
        obj = kit.spawn_grounded(p["asset"], collection, (p["x"], p["y"], z), p["yaw_deg"], district_mode=plan["district_mode"], name=f"{plan['ward']}_prop_{idx}")
        if obj:
            spawned.append(obj)

    for idx, t in enumerate(plan["trees"]):
        z = float(height_sampler(t["x"], t["y"])) if height_sampler else float(t["z"])
        obj = kit.spawn_grounded(t["asset"], collection, (t["x"], t["y"], z), t["yaw_deg"], district_mode=plan["district_mode"], name=f"{plan['ward']}_tree_{idx}")
        if obj:
            spawned.append(obj)

    for lm in plan["landmarks"]:
        if lm["type"] == "palace_citadel":
            z = float(height_sampler(lm["x"], lm["y"])) if height_sampler else float(lm["z"])
            spawned.append(place_modular_palace_complex(kit, collection, (lm["x"], lm["y"], z)))
    return spawned
