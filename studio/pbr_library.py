"""Reusable PBR Material Pack Registry & Cinematic Anime Shader Builder for Atelier Studio."""
import json
import os
from pathlib import Path

import bpy
from mathutils import Vector

from studio.art_direction import resolve_profile


DEFAULT_PACK_DIR = Path(
    os.environ.get(
        "ATELIER_MATERIAL_PACK_DIR",
        str(Path.home() / "Desktop" / "Even Roses Die" / "Atelier_Medieval_Materials"),
    )
)

# Per-material surface classification, real-world UV tiling, normal strength, and roughness bounds
MATERIAL_DEFAULTS = {
    "Castle_Limestone": {"mat_class": "stone", "uv_scale": 0.45, "normal_strength": 0.85, "roughness_min": 0.62, "roughness_max": 0.94, "ao_strength": 0.48, "specular": 0.30},
    "Weathered_Stone": {"mat_class": "stone", "uv_scale": 0.50, "normal_strength": 0.95, "roughness_min": 0.66, "roughness_max": 0.96, "ao_strength": 0.52, "specular": 0.28},
    "Red_Brick": {"mat_class": "stone", "uv_scale": 0.55, "normal_strength": 0.90, "roughness_min": 0.65, "roughness_max": 0.95, "ao_strength": 0.50, "specular": 0.28},
    "Cobblestone": {"mat_class": "stone", "uv_scale": 0.50, "normal_strength": 1.00, "roughness_min": 0.58, "roughness_max": 0.92, "ao_strength": 0.55, "specular": 0.34},
    "Palace_Marble": {"mat_class": "stone", "uv_scale": 0.40, "normal_strength": 0.55, "roughness_min": 0.28, "roughness_max": 0.62, "ao_strength": 0.30, "specular": 0.48},
    "Ivory_Plaster": {"mat_class": "stone", "uv_scale": 0.42, "normal_strength": 0.45, "roughness_min": 0.68, "roughness_max": 0.94, "ao_strength": 0.38, "specular": 0.25},
    "Dark_Oak_Planks": {"mat_class": "wood", "uv_scale": 0.65, "normal_strength": 0.80, "roughness_min": 0.54, "roughness_max": 0.88, "ao_strength": 0.45, "specular": 0.35},
    "Weathered_Timber": {"mat_class": "wood", "uv_scale": 0.60, "normal_strength": 0.90, "roughness_min": 0.64, "roughness_max": 0.94, "ao_strength": 0.50, "specular": 0.30},
    "Terracotta_Roof": {"mat_class": "stone", "uv_scale": 0.60, "normal_strength": 0.85, "roughness_min": 0.58, "roughness_max": 0.90, "ao_strength": 0.46, "specular": 0.32},
    "Slate_Roof": {"mat_class": "stone", "uv_scale": 0.55, "normal_strength": 0.80, "roughness_min": 0.50, "roughness_max": 0.86, "ao_strength": 0.45, "specular": 0.36},
    "Packed_Dirt": {"mat_class": "stone", "uv_scale": 0.35, "normal_strength": 0.80, "roughness_min": 0.72, "roughness_max": 0.98, "ao_strength": 0.48, "specular": 0.20},
    "Meadow_Grass": {"mat_class": "vegetation", "uv_scale": 0.40, "normal_strength": 0.65, "roughness_min": 0.64, "roughness_max": 0.92, "ao_strength": 0.38, "specular": 0.28},
    "Burgundy_Cloth": {"mat_class": "cloth", "uv_scale": 1.20, "normal_strength": 0.65, "roughness_min": 0.74, "roughness_max": 0.96, "ao_strength": 0.40, "specular": 0.22},
    "Aged_Leather": {"mat_class": "leather", "uv_scale": 1.10, "normal_strength": 0.70, "roughness_min": 0.42, "roughness_max": 0.78, "ao_strength": 0.42, "specular": 0.44},
    "Antique_Bronze": {"mat_class": "metal", "uv_scale": 0.90, "normal_strength": 0.65, "roughness_min": 0.24, "roughness_max": 0.56, "ao_strength": 0.40, "specular": 0.70},
}

# Slot / legacy material name mapping to Atelier Medieval Materials
ARCHITECTURAL_SLOT_MAP = {
    "radawnplaster": "Ivory_Plaster",
    "plaster": "Ivory_Plaster",
    "stucco": "Ivory_Plaster",
    "radawnslate": "Slate_Roof",
    "slate": "Slate_Roof",
    "terracotta": "Terracotta_Roof",
    "roof": "Slate_Roof",
    "radawntrim": "Antique_Bronze",
    "marble": "Palace_Marble",
    "limestone": "Castle_Limestone",
    "brick": "Red_Brick",
    "cobble": "Cobblestone",
    "road": "Cobblestone",
    "pavement": "Cobblestone",
    "foundation": "Weathered_Stone",
    "stone": "Castle_Limestone",
    "wall": "Ivory_Plaster",
    "timber": "Weathered_Timber",
    "oak": "Dark_Oak_Planks",
    "plank": "Dark_Oak_Planks",
    "wood": "Weathered_Timber",
    "dirt": "Packed_Dirt",
    "grass": "Meadow_Grass",
    "cloth": "Burgundy_Cloth",
    "banner": "Burgundy_Cloth",
    "leather": "Aged_Leather",
    "bronze": "Antique_Bronze",
    "metal": "Antique_Bronze",
    "trim": "Castle_Limestone",
}


def resolve_pack_dir(pack_dir=None):
    """Resolve the PBR material pack directory containing manifest.json."""
    candidate = Path(pack_dir) if pack_dir else DEFAULT_PACK_DIR
    if (candidate / "manifest.json").is_file():
        return candidate
    raise FileNotFoundError(f"PBR manifest.json not found in {candidate}")


def load_pbr_manifest(pack_dir=None):
    """Load and register all materials and their map paths from manifest.json, resolving missing pack maps via Atelier Terrain assets."""
    root = resolve_pack_dir(pack_dir)
    entries = json.loads((root / "manifest.json").read_text(encoding="utf-8-sig"))
    registry = {}
    asset_idx = None
    pack_fallbacks = {
        "Cobblestone": "cobblestone",
        "Castle_Limestone": "flagstone",
        "Weathered_Stone": "rocky_terrain",
        "Red_Brick": "brick_pavement",
        "Dark_Oak_Planks": "wooden_flooring",
        "Weathered_Timber": "wooden_flooring",
        "Packed_Dirt": "packed_dirt",
        "Meadow_Grass": "grass",
        "Palace_Marble": "marble_flooring",
    }
    for entry in entries:
        name = entry["name"]
        defaults = MATERIAL_DEFAULTS.get(name, {
            "mat_class": "stone",
            "uv_scale": 0.50,
            "normal_strength": 0.80,
            "roughness_min": 0.55,
            "roughness_max": 0.92,
            "ao_strength": 0.42,
            "specular": 0.35,
        })
        maps = {}
        for map_key, rel_path in entry.get("maps", {}).items():
            full_path = (root / rel_path).resolve()
            if full_path.is_file():
                maps[map_key] = str(full_path)
        source_label = entry.get("source", "Atelier_Medieval_Materials")
        if not maps:
            from terrain.assets import discover_terrain_assets, resolve_ground_texture_maps
            if asset_idx is None:
                asset_idx = discover_terrain_assets()
            tex_sets = asset_idx.get("texture_sets", {})
            if name == "Terracotta_Roof" and "round_tiles" in tex_sets:
                maps = {k: v for k, v in tex_sets["round_tiles"].items()}
                source_label = "quaternius:round_tiles"
            elif name == "Slate_Roof" and "round_tiles" in tex_sets:
                maps = {k: v for k, v in tex_sets["round_tiles"].items()}
                source_label = "quaternius:round_tiles_slate"
            elif name in pack_fallbacks:
                resolved = resolve_ground_texture_maps(pack_fallbacks[name], asset_idx, resolution=1024)
                source_label = resolved.pop("source", "atelier_terrain")
                maps = resolved
        registry[name] = {
            "name": name,
            "resolution": int(entry.get("resolution", 1024)),
            "tileable": bool(entry.get("tileable", True)),
            "source": source_label,
            "has_textures": bool(maps),
            "maps": maps,
            **defaults,
        }
    return registry


def _load_image_cached(filepath, colorspace="sRGB"):
    """Load an image file non-destructively, reusing existing Blender image datablocks."""
    abs_path = str(Path(filepath).resolve())
    for img in bpy.data.images:
        try:
            if Path(bpy.path.abspath(img.filepath)).resolve() == Path(abs_path):
                img.colorspace_settings.name = colorspace
                return img
        except Exception:
            continue
    img = bpy.data.images.load(abs_path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def ensure_mesh_uvs(obj, scale=1.0):
    """Ensure a mesh object has a valid UV map using fast box projection if missing."""
    if obj.type != "MESH" or not obj.data or not obj.data.polygons:
        return False
    mesh = obj.data
    if mesh.uv_layers:
        return True
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            uv_layer.data[li].uv = (u, v)
    return True


def build_pbr_material(
    name,
    *,
    variant="cinematic_anime",
    profile=None,
    pack_dir=None,
    uv_scale=None,
    normal_strength=None,
    tint=None,
    mat_name=None,
):
    """Construct a Blender shader material from the registered PBR pack (pbr or cinematic_anime)."""
    registry = load_pbr_manifest(pack_dir)
    if name not in registry:
        raise KeyError(f"Unknown PBR material '{name}'. Available: {sorted(registry.keys())}")
    meta = registry[name]
    prof = resolve_profile(profile)
    is_anime = variant == "cinematic_anime"

    target_name = mat_name or (f"{name}_Anime" if is_anime else f"{name}_PBR")
    mat = bpy.data.materials.get(target_name) or bpy.data.materials.new(target_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (680, 0)
    pbr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pbr.location = (340, 0)
    nt.links.new(pbr.outputs["BSDF"], out.inputs["Surface"])

    # UV + Mapping
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-920, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-720, 0)
    sc = float(uv_scale if uv_scale is not None else meta["uv_scale"])
    mapping.inputs["Scale"].default_value = (sc, sc, sc)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    maps = meta["maps"]

    # BaseColor + AO + optional tint + anime tonal shaping
    PROCEDURAL_BASE_PALETTES = {
        "Castle_Limestone": ((0.33, 0.31, 0.28), (0.44, 0.41, 0.37), 5.0),
        "Weathered_Stone": ((0.22, 0.22, 0.23), (0.32, 0.31, 0.29), 6.0),
        "Red_Brick": ((0.36, 0.16, 0.12), (0.48, 0.23, 0.17), 8.0),
        "Cobblestone": ((0.24, 0.23, 0.22), (0.36, 0.34, 0.30), 4.5),
        "Dark_Oak_Planks": ((0.14, 0.09, 0.06), (0.24, 0.15, 0.10), 6.0),
        "Weathered_Timber": ((0.22, 0.16, 0.10), (0.34, 0.24, 0.16), 5.5),
        "Terracotta_Roof": ((0.48, 0.19, 0.12), (0.62, 0.27, 0.17), 6.0),
        "Slate_Roof": ((0.17, 0.20, 0.24), (0.26, 0.30, 0.35), 5.0),
        "Packed_Dirt": ((0.28, 0.21, 0.13), (0.40, 0.30, 0.19), 4.0),
        "Meadow_Grass": ((0.15, 0.34, 0.10), (0.24, 0.45, 0.13), 3.5),
    }

    color_socket = None
    if "BaseColor" in maps:
        bc_tex = nt.nodes.new("ShaderNodeTexImage")
        bc_tex.location = (-440, 320)
        bc_tex.image = _load_image_cached(maps["BaseColor"], "sRGB")
        nt.links.new(mapping.outputs["Vector"], bc_tex.inputs["Vector"])
        color_socket = bc_tex.outputs["Color"]
    else:
        c_a, c_b, n_sc = PROCEDURAL_BASE_PALETTES.get(name, ((0.34, 0.32, 0.30), (0.46, 0.44, 0.41), 5.0))
        pbr.inputs["Base Color"].default_value = (*c_a, 1.0)
        if name in ("Cobblestone", "Castle_Limestone", "Weathered_Stone"):
            vor = nt.nodes.new("ShaderNodeTexVoronoi")
            vor.location = (-440, 320)
            vor.feature = "DISTANCE_TO_EDGE"
            vor.inputs["Scale"].default_value = 3.2 if name == "Cobblestone" else 2.2
            vor.inputs["Randomness"].default_value = 0.85 if name == "Cobblestone" else 0.25
            nt.links.new(mapping.outputs["Vector"], vor.inputs["Vector"])
            cr = nt.nodes.new("ShaderNodeValToRGB")
            cr.location = (-220, 320)
            cr.color_ramp.elements[0].position = 0.04
            cr.color_ramp.elements[0].color = (c_a[0] * 0.55, c_a[1] * 0.55, c_a[2] * 0.55, 1.0)
            cr.color_ramp.elements[1].position = 0.16
            cr.color_ramp.elements[1].color = (*c_b, 1.0)
            nt.links.new(vor.outputs["Distance"], cr.inputs["Fac"])
            color_socket = cr.outputs["Color"]
            pbump = nt.nodes.new("ShaderNodeBump")
            pbump.location = (-120, -660)
            pbump.inputs["Strength"].default_value = 0.45
            pbump.inputs["Distance"].default_value = 0.04
            nt.links.new(vor.outputs["Distance"], pbump.inputs["Height"])
            nt.links.new(pbump.outputs["Normal"], pbr.inputs["Normal"])
        else:
            pnoise = nt.nodes.new("ShaderNodeTexNoise")
            pnoise.location = (-440, 320)
            pnoise.inputs["Scale"].default_value = n_sc
            pnoise.inputs["Detail"].default_value = 6.0
            nt.links.new(mapping.outputs["Vector"], pnoise.inputs["Vector"])
            pmix = nt.nodes.new("ShaderNodeMix")
            pmix.data_type = "RGBA"
            pmix.location = (-220, 320)
            pmix.inputs[6].default_value = (*c_a, 1.0)
            pmix.inputs[7].default_value = (*c_b, 1.0)
            nt.links.new(pnoise.outputs["Fac"], pmix.inputs["Factor"])
            color_socket = pmix.outputs[2]
            pbump = nt.nodes.new("ShaderNodeBump")
            pbump.location = (-120, -660)
            pbump.inputs["Strength"].default_value = 0.28
            pbump.inputs["Distance"].default_value = 0.03
            nt.links.new(pnoise.outputs["Fac"], pbump.inputs["Height"])
            nt.links.new(pbump.outputs["Normal"], pbr.inputs["Normal"])

    if "AO" in maps and color_socket is not None:
        ao_tex = nt.nodes.new("ShaderNodeTexImage")
        ao_tex.location = (-440, 60)
        ao_tex.image = _load_image_cached(maps["AO"], "Non-Color")
        nt.links.new(mapping.outputs["Vector"], ao_tex.inputs["Vector"])

        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.location = (-140, 240)
        ao_mix.inputs["Factor"].default_value = float(meta["ao_strength"])
        nt.links.new(color_socket, ao_mix.inputs[6])
        nt.links.new(ao_tex.outputs["Color"], ao_mix.inputs[7])
        color_socket = ao_mix.outputs[2]

    if is_anime and color_socket is not None:
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.location = (60, 260)
        hsv.inputs["Saturation"].default_value = 1.08
        hsv.inputs["Value"].default_value = 1.04
        nt.links.new(color_socket, hsv.inputs["Color"])
        color_socket = hsv.outputs["Color"]

    if tint is not None and color_socket is not None:
        tint_mix = nt.nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        tint_mix.location = (180, 220)
        tint_mix.inputs["Factor"].default_value = 0.25
        tint_mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
        nt.links.new(color_socket, tint_mix.inputs[6])
        color_socket = tint_mix.outputs[2]

    if color_socket is not None:
        nt.links.new(color_socket, pbr.inputs["Base Color"])

    # Roughness (clamped to eliminate plastic gloss on matte stone/plaster/wood)
    if "Roughness" in maps:
        r_tex = nt.nodes.new("ShaderNodeTexImage")
        r_tex.location = (-440, -200)
        r_tex.image = _load_image_cached(maps["Roughness"], "Non-Color")
        nt.links.new(mapping.outputs["Vector"], r_tex.inputs["Vector"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.location = (-120, -180)
        r_map.clamp = True
        r_map.inputs["From Min"].default_value = 0.0
        r_map.inputs["From Max"].default_value = 1.0
        r_map.inputs["To Min"].default_value = float(meta["roughness_min"])
        r_map.inputs["To Max"].default_value = float(meta["roughness_max"])
        nt.links.new(r_tex.outputs["Color"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], pbr.inputs["Roughness"])
    elif "ORM" in maps:
        orm_tex = nt.nodes.new("ShaderNodeTexImage")
        orm_tex.location = (-440, -200)
        orm_tex.image = _load_image_cached(maps["ORM"], "Non-Color")
        nt.links.new(mapping.outputs["Vector"], orm_tex.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-260, -200)
        nt.links.new(orm_tex.outputs["Color"], sep.inputs["Color"])
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.location = (-120, -180)
        r_map.clamp = True
        r_map.inputs["To Min"].default_value = float(meta["roughness_min"])
        r_map.inputs["To Max"].default_value = float(meta["roughness_max"])
        nt.links.new(sep.outputs["Green"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], pbr.inputs["Roughness"])
    else:
        pbr.inputs["Roughness"].default_value = 0.82

    # Metallic
    if "Metallic" in maps and meta["mat_class"] == "metal":
        m_tex = nt.nodes.new("ShaderNodeTexImage")
        m_tex.location = (-440, -440)
        m_tex.image = _load_image_cached(maps["Metallic"], "Non-Color")
        nt.links.new(mapping.outputs["Vector"], m_tex.inputs["Vector"])
        nt.links.new(m_tex.outputs["Color"], pbr.inputs["Metallic"])
    else:
        pbr.inputs["Metallic"].default_value = 0.0

    # NormalGL
    if "NormalGL" in maps:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.location = (-440, -680)
        n_tex.image = _load_image_cached(maps["NormalGL"], "Non-Color")
        nt.links.new(mapping.outputs["Vector"], n_tex.inputs["Vector"])

        n_map = nt.nodes.new("ShaderNodeNormalMap")
        n_map.location = (-120, -660)
        n_strength = float(normal_strength if normal_strength is not None else meta["normal_strength"])
        if is_anime:
            n_strength *= 0.88
        n_map.inputs["Strength"].default_value = n_strength
        nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
        nt.links.new(n_map.outputs["Normal"], pbr.inputs["Normal"])

    # Specular control
    spec_val = float(meta["specular"])
    if is_anime:
        spec_val = min(spec_val, 0.38) if meta["mat_class"] != "metal" else spec_val
    if "Specular IOR Level" in pbr.inputs:
        pbr.inputs["Specular IOR Level"].default_value = spec_val

    mat["atelier_material_class"] = meta["mat_class"]
    mat["atelier_pbr_pack"] = "Atelier_Medieval_Materials"
    mat["atelier_pbr_source"] = name
    mat["atelier_pbr_has_textures"] = bool(maps)
    mat["atelier_pbr_variant"] = variant
    mat["atelier_art_profile"] = prof["name"]
    mat["atelier_stylized"] = True
    return mat


def link_kit_pbr_textures(mat, tex_index, *, is_anime=True, tint=None, rough_min=0.56, rough_max=0.94):
    """Wire Quaternius/third-party BaseColor, Normal, and ORM/Roughness textures cleanly without plastic gloss."""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return False
    nt = mat.node_tree
    pbr = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if pbr is None:
        return False

    low = mat.name.lower().replace("mi_", "t_")
    stem = mat.name[3:] if mat.name.lower().startswith("mi_") else mat.name
    stem_low = stem.lower()

    def find_tex(suffix):
        for cand in (f"t_{stem_low}_{suffix}.png", f"{stem_low}_{suffix}.png", f"t_{stem_low}_{suffix}.jpg"):
            if cand in tex_index:
                return tex_index[cand]
        return None

    bc_path = find_tex("basecolor") or find_tex("diffuse") or find_tex("albedo")
    nm_path = find_tex("normal") or find_tex("normalgl")
    orm_path = find_tex("orm")
    rg_path = find_tex("roughness")

    # Fallback for untextured modular slots (e.g. Ultimate Modular Ruins Pack 'Main'/'Highlights')
    if not bc_path and not pbr.inputs["Base Color"].is_linked:
        try:
            from terrain.assets import discover_terrain_assets, resolve_ground_texture_maps
            idx = discover_terrain_assets()
            slot_type = "marble_flooring" if "highlight" in stem_low else "flagstone"
            fb = resolve_ground_texture_maps(slot_type, idx, resolution=1024)
            bc_path = fb.get("BaseColor")
            nm_path = nm_path or fb.get("NormalGL")
            rg_path = rg_path or fb.get("Roughness")
        except Exception:
            pass

    if bc_path and not pbr.inputs["Base Color"].is_linked:
        bc = nt.nodes.new("ShaderNodeTexImage")
        bc.image = _load_image_cached(bc_path, "sRGB")
        bc.location = (-460, 260)
        sock = bc.outputs["Color"]
        if is_anime:
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.location = (-220, 260)
            hsv.inputs["Saturation"].default_value = 1.08
            hsv.inputs["Value"].default_value = 1.02
            nt.links.new(sock, hsv.inputs["Color"])
            sock = hsv.outputs["Color"]
        if tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.location = (-40, 220)
            mix.inputs["Factor"].default_value = 0.25
            mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
            nt.links.new(sock, mix.inputs[6])
            sock = mix.outputs[2]
        nt.links.new(sock, pbr.inputs["Base Color"])

    if orm_path:
        orm = nt.nodes.new("ShaderNodeTexImage")
        orm.image = _load_image_cached(orm_path, "Non-Color")
        orm.location = (-460, -140)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-240, -140)
        nt.links.new(orm.outputs["Color"], sep.inputs["Color"])
        rm = nt.nodes.new("ShaderNodeMapRange")
        rm.location = (-40, -140)
        rm.clamp = True
        rm.inputs["To Min"].default_value = float(rough_min)
        rm.inputs["To Max"].default_value = float(rough_max)
        nt.links.new(sep.outputs["Green"], rm.inputs["Value"])
        nt.links.new(rm.outputs["Result"], pbr.inputs["Roughness"])
    elif rg_path and not pbr.inputs["Roughness"].is_linked:
        rg = nt.nodes.new("ShaderNodeTexImage")
        rg.image = _load_image_cached(rg_path, "Non-Color")
        rg.location = (-460, -140)
        rm = nt.nodes.new("ShaderNodeMapRange")
        rm.location = (-180, -140)
        rm.clamp = True
        rm.inputs["To Min"].default_value = float(rough_min)
        rm.inputs["To Max"].default_value = float(rough_max)
        nt.links.new(rg.outputs["Color"], rm.inputs["Value"])
        nt.links.new(rm.outputs["Result"], pbr.inputs["Roughness"])
    else:
        if not pbr.inputs["Roughness"].is_linked:
            pbr.inputs["Roughness"].default_value = max(0.68, float(pbr.inputs["Roughness"].default_value))

    if nm_path and not pbr.inputs["Normal"].is_linked:
        nm = nt.nodes.new("ShaderNodeTexImage")
        nm.image = _load_image_cached(nm_path, "Non-Color")
        nm.location = (-460, -440)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-180, -440)
        nmap.inputs["Strength"].default_value = 0.78 if is_anime else 0.90
        nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], pbr.inputs["Normal"])

    if "Specular IOR Level" in pbr.inputs and "metal" not in low:
        pbr.inputs["Specular IOR Level"].default_value = 0.30
    mat["atelier_stylized"] = True
    return True


def resolve_pack_material_for_name(name, mat_class=None):
    """Map a material or slot name to the best matching Atelier Medieval Materials entry."""
    low = (name or "").lower()
    for key, target in ARCHITECTURAL_SLOT_MAP.items():
        if key in low:
            return target
    if mat_class == "wood":
        return "Weathered_Timber"
    if mat_class == "metal":
        return "Antique_Bronze"
    if mat_class == "cloth":
        return "Burgundy_Cloth"
    if mat_class == "leather":
        return "Aged_Leather"
    if mat_class == "vegetation":
        return "Meadow_Grass"
    return "Castle_Limestone"


def replace_simplistic_materials(objects=None, *, profile=None, variant="cinematic_anime", pack_dir=None):
    """Upgrade simplistic architectural materials on scene objects to registered PBR shaders."""
    objs = list(objects) if objects is not None else [o for o in bpy.context.scene.objects if o.type == "MESH"]
    cache = {}
    replaced = []
    for obj in objs:
        if obj.type != "MESH" or not obj.data:
            continue
        for idx, mat in enumerate(list(obj.data.materials)):
            if mat is None or mat.get("atelier_pbr_pack"):
                continue
            mclass = mat.get("atelier_material_class")
            if mclass in ("skin", "hair", "glass", "water", "emissive"):
                continue
            pack_mat_name = resolve_pack_material_for_name(mat.name, mclass)
            if pack_mat_name not in cache:
                cache[pack_mat_name] = build_pbr_material(
                    pack_mat_name,
                    variant=variant,
                    profile=profile,
                    pack_dir=pack_dir,
                )
            ensure_mesh_uvs(obj)
            obj.data.materials[idx] = cache[pack_mat_name]
            replaced.append((obj.name, mat.name, pack_mat_name))
    return replaced


PERMANENT_FAMILY_TO_SURFACE = {
    "stone": ("flagstone", (0.50, 0.49, 0.48)),
    "cobble": ("cobblestone", (0.44, 0.43, 0.42)),
    "cobblestone": ("cobblestone", (0.44, 0.43, 0.42)),
    "flagstone": ("flagstone", (0.50, 0.49, 0.48)),
    "brick": ("brick_pavement", (0.52, 0.25, 0.18)),
    "plaster": ("Ivory_Plaster", (0.82, 0.78, 0.70)),
    "concrete": ("rocky_terrain", (0.54, 0.54, 0.55)),
    "wood": ("wooden_flooring", (0.34, 0.22, 0.13)),
    "bark": ("forest_floor", (0.26, 0.19, 0.13)),
    "soil": ("loose_soil", (0.28, 0.20, 0.13)),
    "mud": ("mud", (0.20, 0.15, 0.11)),
    "sand": ("sand", (0.68, 0.59, 0.42)),
    "gravel": ("gravel", (0.44, 0.42, 0.40)),
    "grass": ("grass", (0.22, 0.42, 0.14)),
    "foliage": ("moss", (0.18, 0.38, 0.12)),
    "snow_ice": ("snow", (0.86, 0.90, 0.95)),
    "fabric": ("Burgundy_Cloth", (0.46, 0.14, 0.15)),
    "leather": ("Aged_Leather", (0.28, 0.16, 0.10)),
    "metal": ("Antique_Bronze", (0.55, 0.44, 0.26)),
}


def get_permanent_pbr_material(family, *, variant="painterly_anime", profile=None, tint=None, mat_name=None):
    """Build or reuse a permanent PBR material across all 22+ families and production variants."""
    from studio.material_studio import PRODUCTION_VARIANTS, create_material

    fam = (family or "stone").strip().lower().replace(" ", "_")
    v_cfg = PRODUCTION_VARIANTS.get(variant, PRODUCTION_VARIANTS["painterly_anime"])
    prof = resolve_profile(profile or "cinematic_anime")
    target_name = mat_name or f"AtelierPBR_{fam}_{variant}_{prof['id']}"
    existing = bpy.data.materials.get(target_name)
    if existing is not None:
        return existing

    mapped, fallback_rgb = PERMANENT_FAMILY_TO_SURFACE.get(fam, (None, (0.55, 0.55, 0.55)))
    if mapped and mapped[0].isupper():
        try:
            pbr_var = "pbr" if v_cfg["shading_model"] == "pbr" else "cinematic_anime"
            mat = build_pbr_material(mapped, variant=pbr_var, profile=prof, tint=tint, mat_name=target_name)
            mat["atelier_material_family"] = fam
            mat["atelier_material_variant"] = variant
            return mat
        except FileNotFoundError:
            pass
    if mapped:
        try:
            from terrain.materials import build_ground_material
            mat = build_ground_material(mapped, profile=prof, quality="preview", tint=tint, mat_name=target_name)
            mat["atelier_material_family"] = fam
            mat["atelier_material_variant"] = variant
            return mat
        except Exception:
            pass
    mat = create_material(target_name, mat_class=fam, base_color=tint or (*fallback_rgb, 1.0), profile=prof, overrides={"shading_model": v_cfg["shading_model"]})
    mat["atelier_material_family"] = fam
    mat["atelier_material_variant"] = variant
    return mat
