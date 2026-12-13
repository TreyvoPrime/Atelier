"""Intentional environmental dressing and instanced Quaternius vegetation."""
from math import radians
from random import Random

import bpy

from geometry.importers import load_objects
from studio.rose_assets import resolve_asset_root
from studio.shading import build_texture_index, relink_images, stylize_material
from studio.world import road


NATURE_DIR = "Stylized Nature MegaKit[Standard]/FBX"
PROPS_DIR = "Fantasy Props MegaKit[Standard]/Exports/FBX"


def _load_template(root, rel_path, cache):
    if rel_path in cache:
        return cache[rel_path]
    path = (root / rel_path).resolve()
    if not path.is_file():
        raise ValueError(f"Missing dressing asset: {rel_path}")
    objs = [obj for obj in load_objects(path) if obj.type == "MESH"]
    for obj in objs:
        for parent in list(obj.users_collection):
            parent.objects.unlink(obj)
    cache[rel_path] = objs
    return objs


def _place_instance(collection, name, templates, location, rotation_deg=0.0, scale=1.0):
    anchor = bpy.data.objects.new(name, None)
    collection.objects.link(anchor)
    anchor.location = location
    anchor.rotation_euler.z = radians(rotation_deg)
    anchor.scale = (scale, scale, scale)
    for tmpl in templates:
        inst = bpy.data.objects.new(f"{name}_{tmpl.name}", tmpl.data)
        inst.location = tmpl.location.copy()
        inst.rotation_euler = tmpl.rotation_euler.copy()
        inst.scale = tmpl.scale.copy()
        collection.objects.link(inst)
        inst.parent = anchor
    return anchor


def dress_settlement(scene, spec, parcels, *, quality="preview", stylize=True):
    """Populate a settlement with instanced Quaternius trees, foliage, rocks, and props."""
    root = resolve_asset_root()
    rng = Random(spec["seed"] + 97)
    rural = spec["kind"] == "village"
    extent = parcels["extent"]
    collection = bpy.data.collections.new("Even Roses Die | dressing")
    scene.collection.children.link(collection)

    cache = {}
    placed = 0

    tree_files = [
        f"{NATURE_DIR}/CommonTree_1.fbx",
        f"{NATURE_DIR}/CommonTree_2.fbx",
        f"{NATURE_DIR}/CommonTree_3.fbx",
        f"{NATURE_DIR}/CommonTree_4.fbx",
    ]
    bush_files = [
        f"{NATURE_DIR}/Bush_Common.fbx",
        f"{NATURE_DIR}/Bush_Common_Flowers.fbx",
    ]
    grass_files = [
        f"{NATURE_DIR}/Grass_Common_Short.fbx",
        f"{NATURE_DIR}/Grass_Wispy_Short.fbx",
        f"{NATURE_DIR}/Clover_1.fbx",
    ]
    flower_files = [
        f"{NATURE_DIR}/Flower_3_Group.fbx",
        f"{NATURE_DIR}/Flower_4_Group.fbx",
    ]
    rock_files = [
        f"{NATURE_DIR}/RockPath_Round_Small_1.fbx",
        f"{NATURE_DIR}/RockPath_Round_Small_2.fbx",
        f"{NATURE_DIR}/Rock_Medium_1.fbx",
    ]
    prop_files = [
        f"{PROPS_DIR}/Barrel.fbx",
        f"{PROPS_DIR}/Barrel_Apples.fbx",
        f"{PROPS_DIR}/Bucket_Wooden_1.fbx",
        f"{PROPS_DIR}/Bench.fbx",
        f"{PROPS_DIR}/Bag.fbx",
    ]

    # 1. Perimeter & orchard trees (real Quaternius trees replacing primitive icospheres)
    edge = spec["rows"] * 13
    tree_count = 36 if rural else 18
    for i in range(tree_count):
        side = -1 if i % 2 == 0 else 1
        x = side * rng.uniform(edge + 1.5, edge + 16.0)
        y = rng.uniform(-extent * 0.9, extent * 0.9)
        if abs(y) < 6.0 and abs(x) < 15.0:
            continue
        tmpl = _load_template(root, rng.choice(tree_files), cache)
        _place_instance(
            collection,
            f"Tree_{i:02d}",
            tmpl,
            (x, y, 0.0),
            rotation_deg=rng.uniform(0, 360),
            scale=rng.uniform(0.95, 1.45),
        )
        placed += 1

    # 2. Foundation & roadside grass, flowers, and shrubs around lots
    for idx, lot in enumerate(parcels["lots"]):
        if lot["street"] >= 2:
            continue
        facade_x = lot["x"] - lot["side"] * (lot["depth"] * 0.5 + 0.45)
        for j in range(3):
            gy = lot["y"] + rng.uniform(-lot["width"] * 0.45, lot["width"] * 0.45)
            gx = facade_x + rng.uniform(-0.35, 0.35)
            tmpl = _load_template(root, rng.choice(grass_files if j < 2 else flower_files), cache)
            _place_instance(
                collection,
                f"LotFoliage_{idx}_{j}",
                tmpl,
                (gx, gy, 0.0),
                rotation_deg=rng.uniform(0, 360),
                scale=rng.uniform(0.85, 1.25),
            )
            placed += 1

        if idx % 2 == 0:
            by = lot["y"] + lot["side"] * (lot["width"] * 0.48)
            tmpl = _load_template(root, rng.choice(bush_files), cache)
            _place_instance(
                collection,
                f"LotBush_{idx}",
                tmpl,
                (facade_x - lot["side"] * 0.3, by, 0.0),
                rotation_deg=rng.uniform(0, 360),
                scale=rng.uniform(0.8, 1.15),
            )
            placed += 1

    # 3. Road shoulders & commons square stones/grass
    for y in range(-int(extent * 0.7), int(extent * 0.7), 4):
        if -5 <= y <= 5:
            continue
        cx = road(spec, y)
        for side in (-1, 1):
            shoulder_x = cx + side * (spec["road_width"] * 0.5 + rng.uniform(0.25, 0.85))
            tmpl = _load_template(root, rng.choice(rock_files if y % 8 == 0 else grass_files), cache)
            _place_instance(
                collection,
                f"Shoulder_{y}_{side}",
                tmpl,
                (shoulder_x, y + rng.uniform(-0.8, 0.8), 0.02),
                rotation_deg=rng.uniform(0, 360),
                scale=rng.uniform(0.75, 1.1),
            )
            placed += 1

    # 4. Storytelling props around commons well & market stalls
    well_props = [
        (f"{PROPS_DIR}/Bucket_Wooden_1.fbx", (1.25, -0.45, 0.02), 25, 1.15),
        (f"{PROPS_DIR}/Barrel.fbx", (-3.85, -1.65, 0.02), 18, 1.05),
        (f"{PROPS_DIR}/Barrel_Apples.fbx", (-3.45, 1.85, 0.02), -35, 1.05),
        (f"{PROPS_DIR}/Bag.fbx", (3.75, -1.35, 0.02), 62, 1.1),
        (f"{PROPS_DIR}/Barrel.fbx", (3.95, 1.65, 0.02), 110, 1.0),
        (f"{PROPS_DIR}/Bench.fbx", (-2.6, 3.6, 0.02), 15, 1.05),
    ]
    for idx, (rel, pos, rot, scl) in enumerate(well_props):
        tmpl = _load_template(root, rel, cache)
        _place_instance(collection, f"CommonsProp_{idx}", tmpl, pos, rotation_deg=rot, scale=scl)
        placed += 1

    # Relink all imported textures & stylize materials
    texture_index = build_texture_index(root)
    relink = relink_images(texture_index)
    if relink["missing"]:
        raise ValueError(f"Unresolved dressing textures: {sorted(set(relink['missing']))}")

    if stylize:
        for objs in cache.values():
            for obj in objs:
                for mat in obj.data.materials:
                    stylize_material(mat, quality=quality)

    return {"placed": placed, "templates": len(cache), "relinked_textures": relink["relinked"]}
