"""Controlled Ground-Detail & Environmental Scattering Engine (Instanced, Rule-Based, Asset-First)."""
from math import radians
from random import Random

import bpy
import bmesh
from mathutils import Euler, Vector
import numpy as np

from studio.art_direction import resolve_profile
from terrain.assets import discover_terrain_assets
from terrain.materials import build_ground_material


SCATTER_PROFILES = (
    "pebbles",
    "small_stones",
    "grass_tufts",
    "fallen_leaves",
    "petals",
    "twigs",
    "moss_patches",
    "weeds",
    "wildflowers",
    "gravel",
    "debris",
    "puddles",
    "surface_cracks",
)

# Maps each scatter class to candidate existing asset keywords in TerrainAssetIndex + procedural fallback recipe
_SCATTER_ASSET_MAP = {
    "pebbles": {"asset_cat": "pebbles", "keywords": ("Pebble_Round", "Pebble_Square"), "scale": (0.28, 0.65), "bias": "edge_and_shore"},
    "small_stones": {"asset_cat": "rocks", "keywords": ("Rock_Medium", "RockPath_Round_Small", "RockPath_Square_Small"), "scale": (0.22, 0.48), "bias": "cliff_and_edge"},
    "grass_tufts": {"asset_cat": "grass", "keywords": ("Grass_Common_Short", "Grass_Wispy_Short"), "scale": (0.45, 0.85), "bias": "walls_and_open"},
    "fallen_leaves": {"asset_cat": "foliage", "keywords": ("Clover", "Leaf"), "scale": (0.35, 0.70), "bias": "canopy_and_walls"},
    "petals": {"asset_cat": "petals", "keywords": ("Petal_",), "scale": (0.45, 0.85), "bias": "canopy_and_walls"},
    "twigs": {"asset_cat": "foliage", "keywords": (), "scale": (0.40, 0.80), "bias": "canopy"},
    "moss_patches": {"asset_cat": "foliage", "keywords": (), "scale": (0.50, 1.05), "bias": "damp_wall_and_shade"},
    "weeds": {"asset_cat": "foliage", "keywords": ("Fern_", "Clover_", "Grass_Wispy_Tall"), "scale": (0.42, 0.78), "bias": "walls_and_curbs"},
    "wildflowers": {"asset_cat": "flowers", "keywords": ("Flower_",), "scale": (0.42, 0.75), "bias": "open_meadow"},
    "gravel": {"asset_cat": "pebbles", "keywords": ("Pebble_Square",), "scale": (0.18, 0.35), "bias": "road_edge"},
    "debris": {"asset_cat": "foliage", "keywords": (), "scale": (0.35, 0.72), "bias": "walls_and_curbs"},
    "puddles": {"asset_cat": "water", "keywords": (), "scale": (0.70, 1.60), "bias": "depression"},
    "surface_cracks": {"asset_cat": "decals", "keywords": (), "scale": (0.55, 1.15), "bias": "road_and_plaza"},
}


def compute_canopy_mask(veg_collection, heightfield, coords):
    """Compute a 2D tree canopy shadow/litter mask from placed vegetation objects."""
    mask = np.zeros_like(heightfield, dtype=np.float64)
    if veg_collection is None:
        return mask
    res_y, res_x = heightfield.shape
    xs = np.linspace(-coords.width * 0.5, coords.width * 0.5, res_x)[None, :]
    ys = np.linspace(-coords.length * 0.5, coords.length * 0.5, res_y)[:, None]
    for obj in veg_collection.objects:
        if "Tree" in obj.name or "Pine" in obj.name or obj.get("atelier_canopy_radius"):
            rad = float(obj.get("atelier_canopy_radius", 3.2))
            ox, oy = float(obj.location.x), float(obj.location.y)
            d2 = (xs - ox) ** 2 + (ys - oy) ** 2
            mask = np.maximum(mask, np.exp(-d2 / max(1.0, rad * rad * 0.65)))
    return np.clip(mask, 0.0, 1.0)


def _import_first_matching_fbx(asset_index, category, keywords, name, art_profile):
    """Locate and import a single matching FBX from asset_index to serve as a cached instanced mesh."""
    candidates = asset_index.get("models", {}).get(category, ())
    for kw in keywords:
        for path_str in candidates:
            if kw.lower() in path_str.lower() and path_str.lower().endswith(".fbx"):
                before = set(bpy.data.objects)
                try:
                    bpy.ops.import_scene.fbx(filepath=path_str, use_anim=False)
                except Exception:
                    continue
                new_objs = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
                if not new_objs:
                    continue
                keep = new_objs[0]
                for extra in new_objs[1:]:
                    bpy.data.objects.remove(extra, do_unlink=True)
                keep.data.transform(keep.matrix_basis)
                keep.matrix_basis.identity()
                keep.name = f"ScatterTmpl_{name}"
                for col in list(keep.users_collection):
                    col.objects.unlink(keep)
                return keep
    return None


def _build_procedural_scatter_template(kind, art_profile):
    """Build lightweight textured fallback geometry only when no FBX template matches."""
    bm = bmesh.new()
    if kind == "puddles":
        bmesh.ops.create_circle(bm, cap_ends=True, radius=0.85, segments=18)
        for v in bm.verts:
            v.co.x *= 1.25
            v.co.y *= 0.85
    elif kind == "twigs":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.018, radius2=0.008, depth=0.45)
        for v in bm.verts:
            v.co.x, v.co.z = v.co.z, 0.012
    elif kind in ("moss_patches", "fallen_leaves"):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.35)
        for i, v in enumerate(bm.verts):
            v.co.z = abs(v.co.z) * 0.16 + 0.005 * ((i % 3) - 1)
    elif kind == "surface_cracks":
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=1, size=0.45)
        for v in bm.verts:
            v.co.y *= 0.08
            v.co.z = 0.006
    else:
        # Low-poly angular pebble / debris fragment
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14)
        for v in bm.verts:
            v.co.z *= 0.55

    mesh = bpy.data.meshes.new(f"ScatterMesh_{kind}")
    bm.to_mesh(mesh)
    bm.free()

    if kind == "puddles":
        mat = bpy.data.materials.get("AtelierScatter_Puddle") or bpy.data.materials.new("AtelierScatter_Puddle")
        mat.use_nodes = True
        nt = mat.node_tree
        pbr = nt.nodes.get("Principled BSDF") or nt.nodes.new("ShaderNodeBsdfPrincipled")
        pbr.inputs["Base Color"].default_value = (0.04, 0.055, 0.065, 1.0)
        pbr.inputs["Roughness"].default_value = 0.05
        pbr.inputs["Alpha"].default_value = 0.84
        if "Transmission Weight" in pbr.inputs:
            pbr.inputs["Transmission Weight"].default_value = 0.35
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"
        elif hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        mat["atelier_custom_surface_shader"] = True
        mat["atelier_skip_stylize"] = True
    else:
        surf = "moss" if kind == "moss_patches" else ("forest_floor" if kind in ("fallen_leaves", "twigs") else "packed_dirt")
        mat = build_ground_material(surf, profile=art_profile, quality="draft", mat_name=f"AtelierScatter_{kind}")
        mat["atelier_skip_stylize"] = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(f"ScatterTmpl_{kind}", mesh)
    return obj


def _get_scatter_template(kind, asset_index, art_profile, tmpl_collection):
    tmpl_name = f"ScatterTmpl_{kind}"
    existing = bpy.data.objects.get(tmpl_name)
    if existing is not None:
        return existing
    spec = _SCATTER_ASSET_MAP.get(kind, {})
    obj = _import_first_matching_fbx(asset_index, spec.get("asset_cat", "pebbles"), spec.get("keywords", ()), kind, art_profile)
    if obj is None:
        obj = _build_procedural_scatter_template(kind, art_profile)
    tmpl_collection.objects.link(obj)
    obj.hide_viewport = True
    obj.hide_render = True
    return obj


def populate_ground_scatter(
    heightfield,
    slope_deg,
    water_mask,
    road_mask,
    detail_rgba,
    spec,
    coords,
    collection,
    *,
    building_placements=(),
    quality="production",
):
    """Deterministically scatter instanced ground detail using environmental wall/curb/canopy logic."""
    sc_cfg = spec.data.get("scatter", {})
    if not sc_cfg.get("enabled", True) or (quality or "production").lower() == "draft":
        return {"placed": 0, "by_kind": {}}

    profiles = list(sc_cfg.get("profiles") or ("pebbles", "grass_tufts", "fallen_leaves"))
    density = float(sc_cfg.get("density", 1.0)) * (1.3 if quality == "cinematic" else (0.65 if quality == "preview" else 1.0))
    seed = int(spec.data["identity"]["seed"]) + 811
    rng = Random(seed)
    profile = resolve_profile(spec.data["production"].get("art_direction", "stylized_fantasy"))
    asset_index = discover_terrain_assets()

    tmpl_col_name = "_TerrainScatterTemplates"
    tmpl_col = bpy.data.collections.get(tmpl_col_name) or bpy.data.collections.new(tmpl_col_name)

    res_y, res_x = heightfield.shape
    moss_map = detail_rgba[..., 0] if detail_rgba is not None else np.zeros_like(heightfield)
    mud_map = detail_rgba[..., 1] if detail_rgba is not None else np.zeros_like(heightfield)
    leaf_map = detail_rgba[..., 2] if detail_rgba is not None else np.zeros_like(heightfield)
    wear_map = detail_rgba[..., 3] if detail_rgba is not None else np.zeros_like(heightfield)

    area_ha = max(0.25, (coords.width * coords.length) / 10000.0)
    per_kind_target = max(6, int(round(38 * area_ha * density)))

    by_kind = {}
    total_placed = 0

    def _sample_grid(arr, lx, ly):
        u, v = coords.local_to_grid(lx, ly)
        return float(arr[int(round(v)), int(round(u))])

    def _inside_building(lx, ly):
        for b in building_placements or ():
            ox, oy = b.get("origin", (0.0, 0.0))
            hw = float(b.get("width", 6.0)) * 0.48
            hl = float(b.get("length", 6.0)) * 0.48
            if abs(lx - ox) < hw and abs(ly - oy) < hl:
                return True
        return False

    for kind in profiles:
        if kind not in SCATTER_PROFILES:
            continue
        cfg = _SCATTER_ASSET_MAP[kind]
        tmpl = _get_scatter_template(kind, asset_index, profile, tmpl_col)
        bias = cfg["bias"]
        count = 0
        attempts = per_kind_target * 5
        for _ in range(attempts):
            if count >= per_kind_target:
                break
            # Bias candidate points along buildings/edges or random valley coordinates
            if bias in ("walls_and_curbs", "walls_and_open", "damp_wall_and_shade") and building_placements and rng.random() < 0.65:
                b = rng.choice(list(building_placements))
                ox, oy = b.get("origin", (0.0, 0.0))
                hw = float(b.get("width", 6.0)) * 0.5
                hl = float(b.get("length", 6.0)) * 0.5
                if rng.random() < 0.5:
                    lx = ox + rng.choice((-1, 1)) * (hw + rng.uniform(0.15, 1.35))
                    ly = oy + rng.uniform(-hl - 0.5, hl + 0.5)
                else:
                    lx = ox + rng.uniform(-hw - 0.5, hw + 0.5)
                    ly = oy + rng.choice((-1, 1)) * (hl + rng.uniform(0.15, 1.35))
            else:
                lx = rng.uniform(-coords.width * 0.46, coords.width * 0.46)
                ly = rng.uniform(-coords.length * 0.46, coords.length * 0.46)

            if abs(lx) > coords.width * 0.48 or abs(ly) > coords.length * 0.48 or _inside_building(lx, ly):
                continue

            w_val = _sample_grid(water_mask, lx, ly)
            r_val = _sample_grid(road_mask, lx, ly)
            slp = _sample_grid(slope_deg, lx, ly)
            if w_val > 0.25 or slp > 36.0:
                continue

            # Traveled road centers reject intrusive plants/tall grass
            if kind in ("grass_tufts", "weeds", "wildflowers", "small_stones") and r_val > 0.45:
                continue
            if kind in ("fallen_leaves", "twigs") and _sample_grid(leaf_map, lx, ly) < 0.15 and _sample_grid(wear_map, lx, ly) < 0.15 and rng.random() < 0.72:
                continue
            if kind == "moss_patches" and _sample_grid(moss_map, lx, ly) < 0.12 and rng.random() < 0.78:
                continue
            if kind == "puddles" and (_sample_grid(mud_map, lx, ly) < 0.18 or slp > 7.0):
                continue

            z, n = coords.sample_height_and_normal(heightfield, lx, ly)
            inst = bpy.data.objects.new(f"Scat_{kind}_{count:03d}", tmpl.data)
            inst.location = (lx, ly, z + (0.008 if kind == "puddles" else 0.0))
            sc = rng.uniform(*cfg["scale"])
            inst.scale = (sc, sc, sc)
            if kind == "puddles":
                up = Vector((0.0, 0.0, 1.0))
                quat = up.rotation_difference(Vector(n))
                inst.rotation_euler = quat.to_euler()
                inst.rotation_euler.z = rng.uniform(0.0, 6.28)
                inst.visible_shadow = False
                inst.visible_diffuse = False
            else:
                inst.rotation_euler = Euler((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0.0, 6.28)))
            inst["atelier_scatter_kind"] = kind
            collection.objects.link(inst)
            count += 1
            total_placed += 1

        by_kind[kind] = count

    return {"placed": total_placed, "by_kind": by_kind}
