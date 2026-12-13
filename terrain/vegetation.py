"""Procedural Vegetation Forge: instancing, clustering, exclusion clearance, wind sway, and LOD."""
from math import cos, radians, sin
from random import Random

import bpy
import bmesh
from mathutils import Matrix
import numpy as np

from geometry.importers import load_objects
from studio.art_direction import resolve_profile
from studio.material_studio import apply_profile_to_scene_materials, create_material
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images


NATURE_REL = "Stylized Nature MegaKit[Standard]/FBX"

SPECIES_FILES = {
    "deciduous": [f"{NATURE_REL}/CommonTree_1.fbx", f"{NATURE_REL}/CommonTree_2.fbx", f"{NATURE_REL}/CommonTree_3.fbx"],
    "conifer": [f"{NATURE_REL}/Pine_1.fbx", f"{NATURE_REL}/Pine_2.fbx", f"{NATURE_REL}/Pine_3.fbx"],
    "twisted": [f"{NATURE_REL}/TwistedTree_1.fbx", f"{NATURE_REL}/TwistedTree_2.fbx"],
    "dead_tree": [f"{NATURE_REL}/DeadTree_1.fbx"],
    "bush": [f"{NATURE_REL}/Bush_Common.fbx", f"{NATURE_REL}/Bush_Common_Flowers.fbx"],
    "grass": [f"{NATURE_REL}/Grass_Common_Short.fbx", f"{NATURE_REL}/Grass_Wispy_Short.fbx"],
    "flower": [f"{NATURE_REL}/Flower_3_Group.fbx", f"{NATURE_REL}/Flower_4_Group.fbx"],
    "mushroom": [f"{NATURE_REL}/Mushroom_Common.fbx"],
}


def _procedural_fallback_template(species, profile):
    """Build clean procedural stylized foliage prototypes when external asset packs are absent."""
    bm = bmesh.new()
    trunk_mat = create_material(f"VegFallback_{species}_Bark", "wood", (0.28, 0.16, 0.09, 1.0), profile)
    leaf_col = (0.14, 0.34, 0.10, 1.0) if species == "conifer" else (0.22, 0.44, 0.12, 1.0)
    if species == "flower":
        leaf_col = (0.82, 0.44, 0.56, 1.0)
    leaf_mat = create_material(f"VegFallback_{species}_Leaf", "vegetation", leaf_col, profile)

    if species in ("deciduous", "twisted", "dead_tree"):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.28, radius2=0.14, depth=2.6, matrix=Matrix.Translation((0, 0, 1.3)))
        for f in bm.faces:
            f.material_index = 0
        if species != "dead_tree":
            res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.5, matrix=Matrix.Translation((0, 0, 3.3)))
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = 1
    elif species == "conifer":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.22, radius2=0.10, depth=1.6, matrix=Matrix.Translation((0, 0, 0.8)))
        for f in bm.faces:
            f.material_index = 0
        for tier_z, rad in ((1.9, 1.4), (2.9, 1.05), (3.8, 0.7)):
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=rad, radius2=0.05, depth=1.7, matrix=Matrix.Translation((0, 0, tier_z)))
            for v in res["verts"]:
                for f in v.link_faces:
                    f.material_index = 1
    elif species == "bush":
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.65, matrix=Matrix.Translation((0, 0, 0.45)))
        for f in bm.faces:
            f.material_index = 1
    else:
        for dx in (-0.15, 0.0, 0.15):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.08, radius2=0.01, depth=0.45, matrix=Matrix.Translation((dx, 0, 0.22)))
        for f in bm.faces:
            f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"ProcVeg_{species}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(trunk_mat)
    mesh.materials.append(leaf_mat)
    obj = bpy.data.objects.new(f"ProcVeg_{species}", mesh)
    return [obj]


def _load_veg_templates(species_list, profile):
    cache = {}
    root = None
    tex_idx = {}
    try:
        root = resolve_asset_root()
        tex_idx = build_texture_index(root)
    except ValueError:
        root = None

    for sp in species_list:
        files = SPECIES_FILES.get(sp, [])
        loaded_variants = []
        if root is not None:
            for rel in files:
                path = (root / rel).resolve()
                if path.is_file():
                    objs = [o for o in load_objects(path) if o.type == "MESH"]
                    for o in objs:
                        for parent in list(o.users_collection):
                            parent.objects.unlink(o)
                    if objs:
                        loaded_variants.append(objs)
        if not loaded_variants:
            loaded_variants.append(_procedural_fallback_template(sp, profile))
        cache[sp] = loaded_variants

    if tex_idx:
        relink_images(tex_idx)
    apply_profile_to_scene_materials(profile)
    return cache


def _point_in_exclusion(x, y, exclusion_zones):
    for zone in exclusion_zones or ():
        if "polygon" in zone:
            pts = zone["polygon"]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            pad = float(zone.get("clearance", 1.5))
            if min(xs) - pad <= x <= max(xs) + pad and min(ys) - pad <= y <= max(ys) + pad:
                return True
        else:
            cx, cy = float(zone.get("center_x", 0.0)), float(zone.get("center_y", 0.0))
            rad = float(zone.get("radius", 3.0))
            if (x - cx) ** 2 + (y - cy) ** 2 <= rad ** 2:
                return True
    return False


def populate_vegetation(
    heightfield,
    slope_deg,
    water_mask,
    road_mask,
    biome_res,
    spec,
    coords,
    collection,
    *,
    exclusion_zones=(),
    camera_pos=None,
    hardware_mode="desktop",
    frame_count=1,
    fps=12,
):
    """Scatter instanced, collision-cleared, biome-aware vegetation with optional wind animation & LOD."""
    v_cfg = spec.data.get("vegetation", {})
    if not v_cfg.get("enabled", True):
        return {"placed": 0, "trees": 0, "shrubs": 0, "groundcover": 0, "lod_culled": 0}

    profile = resolve_profile(spec.data["production"].get("art_direction", "stylized_fantasy"))
    seed = int(spec.data["identity"]["seed"]) + 505
    rng = Random(seed)

    # Determine species pool from active biomes
    from terrain.biomes import BUILTIN_BIOMES
    species_pool = set()
    for bid in biome_res["biome_ids"]:
        if bid in BUILTIN_BIOMES:
            species_pool.update(BUILTIN_BIOMES[bid]["species_palette"])
    if not species_pool:
        species_pool = {"deciduous", "bush", "grass"}

    templates = _load_veg_templates(sorted(species_pool), profile)

    density = float(v_cfg.get("density", 0.7))
    hw_scale = 0.45 if hardware_mode == "portable" else (1.25 if hardware_mode == "cinematic" else 1.0)
    area_ha = (coords.width * coords.length) / 10000.0
    max_trees = int(round(95 * area_ha * density * hw_scale))
    max_shrubs = int(round(75 * area_ha * density * hw_scale))
    max_ground = int(round(110 * area_ha * density * hw_scale))

    lod_dist = float(spec.data["production"].get("lod_distance_m", 45.0))
    road_pad_m = float(v_cfg.get("road_clearance_m", 2.5))
    wind_strength = float(v_cfg.get("wind_strength", 0.35))
    clustering = float(v_cfg.get("clustering", 0.6))

    # Generate cluster centers for natural groves
    clusters = [
        (rng.uniform(-coords.width * 0.44, coords.width * 0.44), rng.uniform(-coords.length * 0.44, coords.length * 0.44))
        for _ in range(max(4, int(10 * area_ha)))
    ]

    placed_xy = []
    stats = {"placed": 0, "trees": 0, "shrubs": 0, "groundcover": 0, "lod_culled": 0, "species_used": sorted(templates.keys())}

    def _grid_sample(mask, lx, ly):
        u, v = coords.local_to_grid(lx, ly)
        return float(mask[int(round(v)), int(round(u))])

    def _place_category(target_count, species_choices, dens_map, min_spacing, scale_range, cat_key, is_detail=False):
        avail = [sp for sp in species_choices if sp in templates]
        if not avail or target_count <= 0:
            return
        attempts = target_count * 6
        for idx in range(attempts):
            if stats[cat_key] >= target_count:
                break
            if rng.random() < clustering and clusters:
                cx, cy = rng.choice(clusters)
                lx = cx + rng.gauss(0.0, 9.0)
                ly = cy + rng.gauss(0.0, 9.0)
                if abs(lx) > coords.width * 0.47 or abs(ly) > coords.length * 0.47:
                    continue
            else:
                lx = rng.uniform(-coords.width * 0.47, coords.width * 0.47)
                ly = rng.uniform(-coords.length * 0.47, coords.length * 0.47)

            if _point_in_exclusion(lx, ly, list(exclusion_zones) + list(v_cfg.get("exclusion_zones", []))):
                continue
            if _grid_sample(water_mask, lx, ly) > 0.08:
                continue
            if _grid_sample(road_mask, lx, ly) > 0.05:
                continue

            h, normal = coords.sample_height_and_normal(heightfield, lx, ly)
            slp = _grid_sample(slope_deg, lx, ly)
            if slp > (26.0 if cat_key == "trees" else 32.0):
                continue

            local_d = _grid_sample(dens_map, lx, ly)
            if rng.random() > local_d:
                continue

            if min_spacing > 0 and any((lx - px) ** 2 + (ly - py) ** 2 < min_spacing ** 2 for px, py in placed_xy):
                continue

            # Camera distance LOD reduction for fine groundcover
            if is_detail and camera_pos is not None:
                cam_d = ((lx - camera_pos[0]) ** 2 + (ly - camera_pos[1]) ** 2) ** 0.5
                if cam_d > lod_dist:
                    stats["lod_culled"] += 1
                    continue

            sp = rng.choice(avail)
            variant_objs = rng.choice(templates[sp])
            scl = rng.uniform(*scale_range)
            rot_z = rng.uniform(0, 360)

            anchor = bpy.data.objects.new(f"Veg_{cat_key}_{stats[cat_key]:03d}", None)
            collection.objects.link(anchor)
            anchor.location = (lx, ly, h - 0.05)
            anchor.rotation_euler.z = radians(rot_z)
            anchor.scale = (scl, scl, scl)
            anchor["atelier_vegetation"] = cat_key
            anchor["atelier_species"] = sp

            for tmpl in variant_objs:
                inst = bpy.data.objects.new(f"{anchor.name}_{tmpl.name}", tmpl.data)
                inst.location = tmpl.location.copy()
                inst.rotation_euler = tmpl.rotation_euler.copy()
                inst.scale = tmpl.scale.copy()
                collection.objects.link(inst)
                inst.parent = anchor

            if frame_count > 1 and wind_strength > 0:
                amp = radians((0.7 if cat_key == "trees" else 1.2) * wind_strength)
                phase = (lx * 0.27 + ly * 0.41) % 6.28
                for fr in range(1, frame_count + 1, max(1, fps // 4)):
                    t = (fr - 1) / max(1, fps)
                    anchor.rotation_euler.x = amp * sin(t * 1.8 + phase)
                    anchor.rotation_euler.y = amp * 0.6 * cos(t * 1.4 + phase)
                    anchor.keyframe_insert("rotation_euler", frame=fr)
                anchor.rotation_euler.x = 0.0
                anchor.rotation_euler.y = 0.0

            if cat_key == "trees":
                placed_xy.append((lx, ly))
            stats[cat_key] += 1
            stats["placed"] += 1

    _place_category(max_trees, ("deciduous", "conifer", "twisted", "dead_tree"), biome_res["tree_density_map"], 3.2, (0.85, 1.35), "trees", is_detail=False)
    _place_category(max_shrubs, ("bush",), biome_res["shrub_density_map"], 1.5, (0.75, 1.15), "shrubs", is_detail=False)
    _place_category(max_ground, ("grass", "flower", "mushroom"), biome_res["grass_density_map"], 0.0, (0.35, 0.72), "groundcover", is_detail=True)
    return stats
