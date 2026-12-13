"""Organic procedural settlement planning and terrain-aware construction (§11)."""
from math import atan2, cos, degrees, hypot, pi, radians, sin
from random import Random

import bpy
from mathutils import Vector

from forge.engine import ArchitectureForge
from forge.styles import build_archetype_spec
from studio.pbr_library import ensure_mesh_uvs, get_permanent_pbr_material


def _sample_height_and_slope(terrain, x, y, step=1.5):
    if terrain is None:
        return 0.0, 0.0
    if hasattr(terrain, "sample") and callable(terrain.sample):
        h = float(terrain.sample(x, y))
        hx = float(terrain.sample(x + step, y)) - float(terrain.sample(x - step, y))
        hy = float(terrain.sample(x, y + step)) - float(terrain.sample(x, y - step))
    elif callable(terrain):
        h = float(terrain(x, y))
        hx = float(terrain(x + step, y)) - float(terrain(x - step, y))
        hy = float(terrain(x, y + step)) - float(terrain(x, y - step))
    elif isinstance(terrain, dict) and callable(terrain.get("height_fn")):
        fn = terrain["height_fn"]
        h = float(fn(x, y))
        hx = float(fn(x + step, y)) - float(fn(x - step, y))
        hy = float(fn(x, y + step)) - float(fn(x, y - step))
    elif isinstance(terrain, bpy.types.Object) and terrain.type == "MESH":
        inv = terrain.matrix_world.inverted()
        d_local = (inv.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        def _rc(qx, qy):
            ok, pt, _, _ = terrain.ray_cast(inv @ Vector((float(qx), float(qy), 500.0)), d_local, distance=1000.0)
            return float((terrain.matrix_world @ pt).z) if ok else 0.0
        h = _rc(x, y)
        hx = _rc(x + step, y) - _rc(x - step, y)
        hy = _rc(x, y + step) - _rc(x, y - step)
    else:
        return 0.0, 0.0
    slope_deg = degrees(atan2(hypot(hx, hy) / (2.0 * step), 1.0))
    return float(h), float(slope_deg)


class _SettlementTerrainSampler:
    def __init__(self, terrain):
        self._terrain = terrain

    def sample(self, x, y):
        h, _ = _sample_height_and_slope(self._terrain, x, y)
        return h

    def normal(self, x, y):
        eps = 0.25
        dzdx = (self.sample(x + eps, y) - self.sample(x - eps, y)) / (2.0 * eps)
        dzdy = (self.sample(x, y + eps) - self.sample(x, y - eps)) / (2.0 * eps)
        nx, ny, nz = -dzdx, -dzdy, 1.0
        mag = max(1e-6, (nx * nx + ny * ny + nz * nz) ** 0.5)
        return (round(nx / mag, 4), round(ny / mag, 4), round(nz / mag, 4))


def _organic_spline_points(start, end, bend_amp, phase, steps=18):
    pts = []
    sx, sy = start
    ex, ey = end
    dx, dy = ex - sx, ey - sy
    length = max(1e-4, hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    for i in range(steps + 1):
        t = i / float(steps)
        bend = sin(t * pi) * bend_amp + sin(t * 2.0 * pi + phase) * (bend_amp * 0.35)
        pts.append((round(sx + dx * t + nx * bend, 3), round(sy + dy * t + ny * bend, 3)))
    return pts


def plan_organic_settlement(
    terrain=None,
    *,
    visual_dna=None,
    settlement_type="town",
    radius_m=48.0,
    seed=42,
    center=(0.0, 0.0),
    water_level=-999.0,
):
    """Plan an organic settlement with curved arteries, plaza hub, districts, and accessible road-facing lots."""
    rng = Random(seed)
    cx, cy = float(center[0]), float(center[1])
    r = float(radius_m)

    # Organic main road and curved cross-artery forming natural marketplace junction
    main_bend = r * rng.uniform(0.10, 0.22) * (1.0 if rng.random() > 0.5 else -1.0)
    cross_bend = r * rng.uniform(0.08, 0.18) * (1.0 if rng.random() > 0.5 else -1.0)
    arteries = [
        {
            "id": "main_road",
            "kind": "cobble" if settlement_type in ("town", "capital") else "dirt",
            "width_m": 4.8 if settlement_type != "village" else 3.8,
            "points": _organic_spline_points((cx - r * 0.95, cy - r * 0.15), (cx + r * 0.95, cy + r * 0.12), main_bend, rng.uniform(0.0, 3.14)),
        },
        {
            "id": "market_branch",
            "kind": "cobble" if settlement_type == "capital" else "gravel",
            "width_m": 3.4,
            "points": _organic_spline_points((cx - r * 0.12, cy - r * 0.85), (cx + r * 0.22, cy + r * 0.85), cross_bend, rng.uniform(0.0, 3.14)),
        },
    ]
    plazas = [
        {
            "id": "central_plaza",
            "center": [round(cx, 3), round(cy, 3)],
            "radius_m": 9.0 if settlement_type != "village" else 6.5,
            "surface": "flagstone" if settlement_type in ("town", "capital") else "packed_dirt",
        }
    ]

    # Sample road-side candidate parcels with facing vectors toward the street
    lots = []
    placed_xy = []
    civic_placed = False
    tavern_placed = False
    temple_placed = False

    for art in arteries:
        pts = art["points"]
        hw = art["width_m"] * 0.5
        for idx in range(1, len(pts) - 1):
            px, py = pts[idx]
            nx_p, ny_p = pts[idx + 1]
            tx, ty = nx_p - pts[idx - 1][0], ny_p - pts[idx - 1][1]
            tlen = max(1e-4, hypot(tx, ty))
            tx /= tlen
            ty /= tlen
            # Left and right perpendicular normals pointing away from street
            for side in (-1.0, 1.0):
                # Distance from central plaza drives district assignment
                dist_plaza = hypot(px - cx, py - cy)
                setback = hw + rng.uniform(4.8, 6.2)
                lx = px + (-ty * side) * setback
                ly = py + (tx * side) * setback

                # Skip overlap with central plaza, street corridor, or existing lots (allow stair/roof overhang clearance)
                if hypot(lx - cx, ly - cy) < plazas[0]["radius_m"] + 4.2:
                    continue
                if any(hypot(lx - ox, ly - oy) < 15.5 for ox, oy in placed_xy):
                    continue

                elev, slope = _sample_height_and_slope(terrain, lx, ly)
                if elev <= water_level + 0.25 or slope > 24.0:
                    continue

                # District + archetype decision
                if dist_plaza < r * 0.36:
                    district = "commercial_core"
                    if not tavern_placed:
                        archetype = "tavern"
                        tavern_placed = True
                        wealth = "modest"
                    elif not civic_placed and settlement_type in ("town", "capital"):
                        archetype = "government"
                        civic_placed = True
                        wealth = "prosperous"
                    else:
                        archetype = rng.choice(["shop", "townhouse", "shop"])
                        wealth = "prosperous" if settlement_type == "capital" else "modest"
                elif dist_plaza < r * 0.68:
                    district = "residential"
                    if not temple_placed and slope < 12.0 and rng.random() < 0.22:
                        archetype = "temple"
                        temple_placed = True
                        wealth = "prosperous"
                    else:
                        archetype = rng.choice(["house", "cottage", "workshop", "townhouse"])
                        wealth = rng.choice(["humble", "modest", "prosperous"])
                else:
                    district = "agricultural_outskirts"
                    archetype = rng.choice(["cottage", "agricultural", "warehouse"])
                    wealth = "humble" if archetype != "warehouse" else "modest"

                # Building front wall faces inward toward the road (-normal vector)
                face_dx, face_dy = ty * side, -tx * side
                # Forge door sits on wall 0 (-Y local) -> rotate +Z yaw so -Y local points along (face_dx, face_dy)
                yaw_deg = round(degrees(atan2(face_dy, face_dx)) + 90.0, 2)

                placed_xy.append((lx, ly))
                lot_seed = seed * 31 + len(lots) * 7 + 3
                lots.append({
                    "id": f"lot_{len(lots)+1:02d}",
                    "district": district,
                    "archetype": archetype,
                    "wealth": wealth,
                    "age": rng.choice(["established", "weathered"]) if wealth != "prosperous" else "established",
                    "center": [round(lx, 3), round(ly, 3), round(elev, 3)],
                    "slope_deg": round(slope, 2),
                    "yaw_deg": yaw_deg,
                    "seed": lot_seed,
                    "accessible_from_road": art["id"],
                })

    return {
        "settlement_type": settlement_type,
        "seed": int(seed),
        "center": [round(cx, 3), round(cy, 3)],
        "radius_m": round(r, 2),
        "visual_dna_id": getattr(visual_dna, "production_id", None) if visual_dna else None,
        "arteries": arteries,
        "plazas": plazas,
        "lots": lots,
        "districts": sorted({l["district"] for l in lots}),
    }


def build_settlement_on_terrain(
    parent_collection,
    plan,
    *,
    terrain=None,
    visual_dna=None,
    quality="preview",
    max_buildings=None,
):
    """Construct roads and terrain-grounded buildings for an organic settlement plan."""
    scene = bpy.context.scene
    forge = ArchitectureForge(scene=scene)
    built = []
    lots = plan.get("lots", [])
    if max_buildings is not None:
        lots = lots[: int(max_buildings)]

    # Build plaza marker & subtle cobble/dirt road strips when no external road engine mesh covers them
    infra_col = bpy.data.collections.new("Settlement | Infrastructure")
    parent_collection.children.link(infra_col)
    for idx, art in enumerate(plan.get("arteries", [])):
        pts = art["points"]
        if len(pts) < 2:
            continue
        mesh = bpy.data.meshes.new(f"Road_{art['id']}_{idx}")
        obj = bpy.data.objects.new(mesh.name, mesh)
        infra_col.objects.link(obj)
        hw = art["width_m"] * 0.5
        verts = []
        faces = []
        for pi_idx, (px, py) in enumerate(pts):
            if pi_idx < len(pts) - 1:
                dx, dy = pts[pi_idx + 1][0] - px, pts[pi_idx + 1][1] - py
            else:
                dx, dy = px - pts[pi_idx - 1][0], py - pts[pi_idx - 1][1]
            dlen = max(1e-4, hypot(dx, dy))
            nx, ny = -dy / dlen, dx / dlen
            z_l, _ = _sample_height_and_slope(terrain, px + nx * hw, py + ny * hw)
            z_c, _ = _sample_height_and_slope(terrain, px, py)
            z_r, _ = _sample_height_and_slope(terrain, px - nx * hw, py - ny * hw)
            verts.append((px + nx * hw, py + ny * hw, z_l + 0.08))
            verts.append((px, py, z_c + 0.14))
            verts.append((px - nx * hw, py - ny * hw, z_r + 0.08))
        for i in range(len(pts) - 1):
            b = i * 3
            faces.append((b, b + 1, b + 4, b + 3))
            faces.append((b + 1, b + 2, b + 5, b + 4))
        mesh.from_pydata(verts, [], faces)
        ensure_mesh_uvs(obj, scale=0.45)
        surf_kind = art.get("kind", "cobble")
        fam = "stone" if surf_kind in ("cobble", "flagstone") else ("gravel" if surf_kind == "gravel" else "soil")
        road_mat = get_permanent_pbr_material(fam, mat_name=f"SettlementRoad_{surf_kind}")
        mesh.materials.append(road_mat)
        obj["atelier_settlement_road"] = art["id"]
        obj["atelier_ground_surface"] = surf_kind

    forge_terrain = (
        terrain
        if (terrain is None or hasattr(terrain, "sample") or (isinstance(terrain, dict) and ("slope_x" in terrain or "base_z" in terrain or "samples" in terrain)))
        else _SettlementTerrainSampler(terrain)
    )
    for lot in lots:
        spec = build_archetype_spec(
            lot["archetype"],
            visual_dna=visual_dna,
            wealth=lot["wealth"],
            age=lot["age"],
            seed=lot["seed"],
            name=f"{lot['id']}_{lot['archetype']}",
            building_id=lot["id"],
        )
        lx, ly, lz = lot["center"]
        # Generate via ArchitectureForge at terrain origin then position & face toward street
        res = forge.generate(spec, terrain=forge_terrain, origin=(lx, ly), quality=quality, note="settlement_build")
        raw_col = res["collection"]
        col = raw_col if isinstance(raw_col, bpy.types.Collection) else bpy.data.collections[raw_col]
        pivot = bpy.data.objects.new(f"LotAnchor_{lot['id']}", None)
        col.objects.link(pivot)

        def _walk_objs(c):
            found = list(c.objects)
            for sc in c.children:
                found.extend(_walk_objs(sc))
            return found

        for child in _walk_objs(col):
            if child is not pivot and child.parent is None:
                child.location.x -= lx
                child.location.y -= ly
                child.parent = pivot
                child.matrix_parent_inverse.identity()
        pivot.location = (lx, ly, 0.0)
        pivot.rotation_euler = (0.0, 0.0, radians(lot["yaw_deg"]))
        # Ensure collection lives cleanly under parent_collection
        if col.name in scene.collection.children:
            scene.collection.children.unlink(col)
        if col.name not in parent_collection.children:
            parent_collection.children.link(col)
        built.append({
            "lot_id": lot["id"],
            "archetype": lot["archetype"],
            "district": lot["district"],
            "collection": col,
            "anchor": pivot,
            "validation": res["validation"],
        })

    return {
        "buildings_built": len(built),
        "districts": plan.get("districts", []),
        "roads": len(plan.get("arteries", [])),
        "built": built,
    }
