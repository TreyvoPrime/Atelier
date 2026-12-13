"""Atelier Terrain Material Library: 16 ground surfaces, anime/PBR hybrid shading, anti-tiling, and weather sockets."""
from pathlib import Path

import bpy

from studio.art_direction import resolve_profile
from terrain.assets import discover_terrain_assets, resolve_ground_texture_maps


GROUND_SURFACE_TYPES = (
    "cobblestone",
    "flagstone",
    "marble_flooring",
    "gravel",
    "packed_dirt",
    "loose_soil",
    "mud",
    "grass",
    "moss",
    "sand",
    "snow",
    "forest_floor",
    "rocky_terrain",
    "wooden_flooring",
    "brick_pavement",
    "agricultural_field",
)

GROUND_MATERIAL_PROFILES = {
    "cobblestone": {
        "display_name": "Cobblestone",
        "category": "masonry",
        "meters_per_repeat": 1.8,
        "roughness_min": 0.62,
        "roughness_max": 0.94,
        "specular": 0.30,
        "normal_strength": 0.92,
        "bump_strength": 0.22,
        "bump_distance": 0.035,
        "ao_strength": 0.56,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.06,
        "anime_value": 0.96,
        "foley_surface": "stone",
        "fallback_color": (0.42, 0.39, 0.35),
    },
    "flagstone": {
        "display_name": "Flagstone",
        "category": "masonry",
        "meters_per_repeat": 2.2,
        "roughness_min": 0.64,
        "roughness_max": 0.95,
        "specular": 0.30,
        "normal_strength": 0.86,
        "bump_strength": 0.18,
        "bump_distance": 0.025,
        "ao_strength": 0.50,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.05,
        "anime_value": 0.96,
        "foley_surface": "stone",
        "fallback_color": (0.46, 0.44, 0.41),
    },
    "marble_flooring": {
        "display_name": "Marble Flooring",
        "category": "masonry",
        "meters_per_repeat": 2.4,
        "roughness_min": 0.34,
        "roughness_max": 0.64,
        "specular": 0.42,
        "normal_strength": 0.42,
        "bump_strength": 0.10,
        "bump_distance": 0.012,
        "ao_strength": 0.32,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.02,
        "anime_value": 0.98,
        "foley_surface": "stone",
        "fallback_color": (0.82, 0.79, 0.74),
    },
    "gravel": {
        "display_name": "Gravel",
        "category": "aggregate",
        "meters_per_repeat": 1.6,
        "roughness_min": 0.76,
        "roughness_max": 0.97,
        "specular": 0.24,
        "normal_strength": 0.95,
        "bump_strength": 0.24,
        "bump_distance": 0.028,
        "ao_strength": 0.50,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.04,
        "anime_value": 0.95,
        "foley_surface": "gravel",
        "fallback_color": (0.42, 0.40, 0.36),
    },
    "packed_dirt": {
        "display_name": "Packed Dirt",
        "category": "earth",
        "meters_per_repeat": 3.2,
        "roughness_min": 0.78,
        "roughness_max": 0.98,
        "specular": 0.18,
        "normal_strength": 0.78,
        "bump_strength": 0.18,
        "bump_distance": 0.025,
        "ao_strength": 0.46,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.08,
        "anime_value": 0.94,
        "foley_surface": "gravel",
        "fallback_color": (0.39, 0.29, 0.19),
    },
    "loose_soil": {
        "display_name": "Loose Soil",
        "category": "earth",
        "meters_per_repeat": 2.6,
        "roughness_min": 0.82,
        "roughness_max": 0.99,
        "specular": 0.16,
        "normal_strength": 0.92,
        "bump_strength": 0.24,
        "bump_distance": 0.032,
        "ao_strength": 0.54,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.06,
        "anime_value": 0.92,
        "foley_surface": "grass",
        "fallback_color": (0.24, 0.17, 0.11),
    },
    "mud": {
        "display_name": "Mud",
        "category": "earth",
        "meters_per_repeat": 2.8,
        "roughness_min": 0.16,
        "roughness_max": 0.88,
        "specular": 0.44,
        "normal_strength": 0.85,
        "bump_strength": 0.20,
        "bump_distance": 0.028,
        "ao_strength": 0.48,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.05,
        "anime_value": 0.88,
        "foley_surface": "water",
        "fallback_color": (0.18, 0.13, 0.09),
    },
    "grass": {
        "display_name": "Grass",
        "category": "vegetation",
        "meters_per_repeat": 3.2,
        "roughness_min": 0.68,
        "roughness_max": 0.95,
        "specular": 0.20,
        "normal_strength": 0.72,
        "bump_strength": 0.18,
        "bump_distance": 0.026,
        "ao_strength": 0.42,
        "subsurface": 0.14,
        "stochastic_tiling": True,
        "anime_saturation": 1.06,
        "anime_value": 0.92,
        "foley_surface": "grass",
        "fallback_color": (0.21, 0.34, 0.12),
    },
    "moss": {
        "display_name": "Moss",
        "category": "vegetation",
        "meters_per_repeat": 2.2,
        "roughness_min": 0.78,
        "roughness_max": 0.97,
        "specular": 0.16,
        "normal_strength": 0.84,
        "bump_strength": 0.22,
        "bump_distance": 0.024,
        "ao_strength": 0.50,
        "subsurface": 0.10,
        "stochastic_tiling": True,
        "anime_saturation": 1.08,
        "anime_value": 0.90,
        "foley_surface": "grass",
        "fallback_color": (0.15, 0.28, 0.10),
    },
    "sand": {
        "display_name": "Sand",
        "category": "aggregate",
        "meters_per_repeat": 3.0,
        "roughness_min": 0.70,
        "roughness_max": 0.94,
        "specular": 0.26,
        "normal_strength": 0.68,
        "bump_strength": 0.16,
        "bump_distance": 0.020,
        "ao_strength": 0.36,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.04,
        "anime_value": 0.94,
        "foley_surface": "gravel",
        "fallback_color": (0.60, 0.51, 0.35),
    },
    "snow": {
        "display_name": "Snow",
        "category": "weather",
        "meters_per_repeat": 3.6,
        "roughness_min": 0.58,
        "roughness_max": 0.88,
        "specular": 0.30,
        "normal_strength": 0.52,
        "bump_strength": 0.12,
        "bump_distance": 0.022,
        "ao_strength": 0.30,
        "subsurface": 0.18,
        "stochastic_tiling": True,
        "anime_saturation": 1.02,
        "anime_value": 0.92,
        "foley_surface": "grass",
        "fallback_color": (0.78, 0.83, 0.90),
    },
    "forest_floor": {
        "display_name": "Forest Floor",
        "category": "organic",
        "meters_per_repeat": 3.4,
        "roughness_min": 0.76,
        "roughness_max": 0.97,
        "specular": 0.18,
        "normal_strength": 0.88,
        "bump_strength": 0.24,
        "bump_distance": 0.032,
        "ao_strength": 0.52,
        "subsurface": 0.04,
        "stochastic_tiling": True,
        "anime_saturation": 1.06,
        "anime_value": 0.92,
        "foley_surface": "grass",
        "fallback_color": (0.22, 0.16, 0.10),
    },
    "rocky_terrain": {
        "display_name": "Rocky Terrain",
        "category": "rock",
        "meters_per_repeat": 4.2,
        "roughness_min": 0.70,
        "roughness_max": 0.96,
        "specular": 0.28,
        "normal_strength": 0.98,
        "bump_strength": 0.28,
        "bump_distance": 0.045,
        "ao_strength": 0.56,
        "subsurface": 0.0,
        "stochastic_tiling": True,
        "anime_saturation": 1.04,
        "anime_value": 0.92,
        "foley_surface": "stone",
        "fallback_color": (0.34, 0.33, 0.35),
    },
    "wooden_flooring": {
        "display_name": "Wooden Flooring",
        "category": "wood",
        "meters_per_repeat": 2.0,
        "roughness_min": 0.58,
        "roughness_max": 0.90,
        "specular": 0.30,
        "normal_strength": 0.82,
        "bump_strength": 0.18,
        "bump_distance": 0.020,
        "ao_strength": 0.48,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.06,
        "anime_value": 0.95,
        "foley_surface": "wood",
        "fallback_color": (0.34, 0.22, 0.14),
    },
    "brick_pavement": {
        "display_name": "Brick Pavement",
        "category": "masonry",
        "meters_per_repeat": 1.8,
        "roughness_min": 0.68,
        "roughness_max": 0.96,
        "specular": 0.26,
        "normal_strength": 0.88,
        "bump_strength": 0.20,
        "bump_distance": 0.025,
        "ao_strength": 0.52,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.06,
        "anime_value": 0.95,
        "foley_surface": "stone",
        "fallback_color": (0.50, 0.27, 0.19),
    },
    "agricultural_field": {
        "display_name": "Agricultural Field",
        "category": "earth",
        "meters_per_repeat": 3.6,
        "roughness_min": 0.82,
        "roughness_max": 0.98,
        "specular": 0.16,
        "normal_strength": 0.96,
        "bump_strength": 0.28,
        "bump_distance": 0.040,
        "ao_strength": 0.54,
        "subsurface": 0.0,
        "stochastic_tiling": False,
        "anime_saturation": 1.06,
        "anime_value": 0.92,
        "foley_surface": "grass",
        "fallback_color": (0.28, 0.19, 0.11),
    },
}


def resolve_surface_type(name):
    """Map aliases or legacy surface names to one of the 16 canonical ground surface types."""
    low = (name or "grass").strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "cobble": "cobblestone",
        "cobblestones": "cobblestone",
        "paved_road": "cobblestone",
        "medieval_cobblestone": "cobblestone",
        "stone": "flagstone",
        "stone_pavement": "flagstone",
        "palace_marble": "marble_flooring",
        "marble": "marble_flooring",
        "dirt": "packed_dirt",
        "dirt_road": "packed_dirt",
        "rural_dirt": "packed_dirt",
        "footpath": "packed_dirt",
        "trail": "gravel",
        "gravel_trail": "gravel",
        "soil": "loose_soil",
        "meadow": "grass",
        "meadow_grass": "grass",
        "rock": "rocky_terrain",
        "cliff": "rocky_terrain",
        "wood": "wooden_flooring",
        "boardwalk": "wooden_flooring",
        "wooden_bridge": "wooden_flooring",
        "brick": "brick_pavement",
        "red_brick": "brick_pavement",
        "farmland": "agricultural_field",
        "cropland": "agricultural_field",
        "forest": "forest_floor",
    }
    canonical = aliases.get(low, low)
    if canonical not in GROUND_MATERIAL_PROFILES:
        raise KeyError(f"Unknown ground surface type '{name}'. Supported: {list(GROUND_SURFACE_TYPES)}")
    return canonical


def load_image_cached(filepath, colorspace="sRGB"):
    """Load an image file into Blender non-destructively, reusing existing datablocks by path."""
    abs_path = Path(filepath).resolve()
    for img in bpy.data.images:
        try:
            if img.filepath and Path(bpy.path.abspath(img.filepath)).resolve() == abs_path:
                img.colorspace_settings.name = colorspace
                return img
        except Exception:
            continue
    img = bpy.data.images.load(str(abs_path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def quality_texture_resolution(quality="production"):
    q = (quality or "production").lower()
    if q == "draft":
        return 512
    if q in ("final", "cinematic"):
        return 1024
    return 1024


def build_anti_tiling_vector(nt, loc_x, loc_y, tex_coord_node, *, meters_per_repeat=2.4, stochastic=True, use_uv=False, scale_mult=1.0):
    """Create metric-scaled world/UV vector nodes with optional stochastic Voronoi cell jitter to break tiling."""
    link = nt.links.new
    src_sock = tex_coord_node.outputs["UV"] if use_uv else tex_coord_node.outputs["Object"]

    # Primary metric mapping: 1 repeat per meters_per_repeat
    scale_val = float(scale_mult) / max(0.2, float(meters_per_repeat))
    map_a = nt.nodes.new("ShaderNodeMapping")
    map_a.location = (loc_x, loc_y)
    map_a.inputs["Scale"].default_value = (scale_val, scale_val, scale_val)
    link(src_sock, map_a.inputs["Vector"])

    if not stochastic:
        # Secondary shifted/rotated metric mapping for macro anti-repetition on masonry
        map_b = nt.nodes.new("ShaderNodeMapping")
        map_b.location = (loc_x, loc_y - 220)
        map_b.inputs["Location"].default_value = (0.37, 0.61, 0.0)
        map_b.inputs["Scale"].default_value = (scale_val * 0.52, scale_val * 0.52, scale_val * 0.52)
        link(src_sock, map_b.inputs["Vector"])
        return map_a.outputs["Vector"], map_b.outputs["Vector"], None

    # Stochastic organic UV warp: perturb sample coordinates smoothly per world Voronoi cell
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (loc_x - 220, loc_y - 240)
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = scale_val * 0.42
    link(src_sock, vor.inputs["Vector"])

    # Soft rotated/shifted secondary coordinates blended via Voronoi Smooth/Color
    map_b = nt.nodes.new("ShaderNodeMapping")
    map_b.location = (loc_x, loc_y - 240)
    map_b.inputs["Location"].default_value = (0.43, 0.29, 0.0)
    map_b.inputs["Rotation"].default_value = (0.0, 0.0, 1.0472)  # 60 deg rotation breaks grid axis alignment
    map_b.inputs["Scale"].default_value = (scale_val * 0.87, scale_val * 0.87, scale_val * 0.87)
    link(src_sock, map_b.inputs["Vector"])

    # Smooth macro blend factor so transition edges never look hard
    macro_n = nt.nodes.new("ShaderNodeTexNoise")
    macro_n.location = (loc_x - 220, loc_y - 460)
    macro_n.inputs["Scale"].default_value = scale_val * 0.28
    macro_n.inputs["Detail"].default_value = 2.0
    link(src_sock, macro_n.inputs["Vector"])

    blend_ramp = nt.nodes.new("ShaderNodeValToRGB")
    blend_ramp.location = (loc_x, loc_y - 460)
    blend_ramp.color_ramp.elements[0].position = 0.34
    blend_ramp.color_ramp.elements[1].position = 0.66
    link(macro_n.outputs["Fac"], blend_ramp.inputs["Fac"])

    return map_a.outputs["Vector"], map_b.outputs["Vector"], blend_ramp.outputs["Color"]


def sample_surface_channels(
    nt,
    x0,
    y0,
    surface_type,
    vec_a,
    vec_b=None,
    blend_fac=None,
    *,
    asset_index=None,
    resolution=1024,
    cache_dir=None,
    is_anime=True,
    tint=None,
):
    """Sample BaseColor, NormalGL, Roughness, Height, and AO sockets for a ground surface type."""
    link = nt.links.new
    stype = resolve_surface_type(surface_type)
    cfg = GROUND_MATERIAL_PROFILES[stype]
    maps = resolve_ground_texture_maps(stype, asset_index=asset_index, resolution=resolution, cache_dir=cache_dir)

    def _tex(key, colorspace, vec_sock, px, py):
        fp = maps.get(key)
        if not fp:
            return None
        node = nt.nodes.new("ShaderNodeTexImage")
        node.location = (px, py)
        node.image = load_image_cached(fp, colorspace=colorspace)
        node.label = f"{stype}_{key}"
        link(vec_sock, node.inputs["Vector"])
        return node

    # 1. BaseColor with anti-repetition secondary blend + macro color variation
    bc_a = _tex("BaseColor", "sRGB", vec_a, x0, y0)
    color_sock = bc_a.outputs["Color"] if bc_a else None

    if bc_a and vec_b is not None and blend_fac is not None:
        bc_b = _tex("BaseColor", "sRGB", vec_b, x0, y0 - 220)
        mix_bc = nt.nodes.new("ShaderNodeMix")
        mix_bc.data_type = "RGBA"
        mix_bc.location = (x0 + 280, y0 - 60)
        link(blend_fac, mix_bc.inputs["Factor"])
        link(bc_a.outputs["Color"], mix_bc.inputs[6])
        link(bc_b.outputs["Color"], mix_bc.inputs[7])
        color_sock = mix_bc.outputs[2]
    elif bc_a and vec_b is not None and not cfg["stochastic_tiling"]:
        # Subtle macro value modulation on structured stone/brick so large plazas don't tile rigidly
        macro_n = nt.nodes.new("ShaderNodeTexNoise")
        macro_n.location = (x0, y0 - 220)
        macro_n.inputs["Scale"].default_value = 0.14
        macro_n.inputs["Detail"].default_value = 3.0
        link(vec_b, macro_n.inputs["Vector"])

        macro_map = nt.nodes.new("ShaderNodeMapRange")
        macro_map.location = (x0 + 180, y0 - 220)
        macro_map.inputs["To Min"].default_value = 0.86
        macro_map.inputs["To Max"].default_value = 1.08
        link(macro_n.outputs["Fac"], macro_map.inputs["Value"])

        macro_mul = nt.nodes.new("ShaderNodeMix")
        macro_mul.data_type = "RGBA"
        macro_mul.blend_type = "MULTIPLY"
        macro_mul.location = (x0 + 360, y0)
        macro_mul.inputs["Factor"].default_value = 0.65
        link(color_sock, macro_mul.inputs[6])
        link(macro_map.outputs["Result"], macro_mul.inputs[7])
        color_sock = macro_mul.outputs[2]

    # AO cavity multiplication
    ao_node = _tex("AO", "Non-Color", vec_a, x0, y0 - 440)
    if ao_node and color_sock is not None:
        ao_mix = nt.nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.location = (x0 + 540, y0)
        ao_mix.inputs["Factor"].default_value = float(cfg["ao_strength"])
        link(color_sock, ao_mix.inputs[6])
        link(ao_node.outputs["Color"], ao_mix.inputs[7])
        color_sock = ao_mix.outputs[2]

    # Anime tonal shaping
    if is_anime and color_sock is not None:
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.location = (x0 + 700, y0)
        hsv.inputs["Saturation"].default_value = float(cfg["anime_saturation"])
        hsv.inputs["Value"].default_value = float(cfg["anime_value"])
        link(color_sock, hsv.inputs["Color"])
        color_sock = hsv.outputs["Color"]

    if tint is not None and color_sock is not None:
        t_mix = nt.nodes.new("ShaderNodeMix")
        t_mix.data_type = "RGBA"
        t_mix.blend_type = "MULTIPLY"
        t_mix.location = (x0 + 840, y0)
        t_mix.inputs["Factor"].default_value = 0.25
        t_mix.inputs[7].default_value = (*tint[:3], 1.0)
        link(color_sock, t_mix.inputs[6])
        color_sock = t_mix.outputs[2]

    # 2. Roughness (clamped to physically believable matte/satin bounds)
    rg_node = _tex("Roughness", "Non-Color", vec_a, x0, y0 - 660)
    orm_node = None if rg_node else _tex("ORM", "Non-Color", vec_a, x0, y0 - 660)
    rough_sock = None
    if rg_node or orm_node:
        raw_r = rg_node.outputs["Color"] if rg_node else None
        if orm_node:
            sep_o = nt.nodes.new("ShaderNodeSeparateColor")
            sep_o.location = (x0 + 220, y0 - 660)
            link(orm_node.outputs["Color"], sep_o.inputs["Color"])
            raw_r = sep_o.outputs["Green"]
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.location = (x0 + 420, y0 - 660)
        r_map.clamp = True
        r_map.inputs["To Min"].default_value = float(cfg["roughness_min"])
        r_map.inputs["To Max"].default_value = float(cfg["roughness_max"])
        link(raw_r, r_map.inputs["Value"])
        rough_sock = r_map.outputs["Result"]

    # 3. Normal & Height
    nm_node = _tex("NormalGL", "Non-Color", vec_a, x0, y0 - 880)
    h_node = _tex("Height", "Non-Color", vec_a, x0, y0 - 1100)

    return {
        "surface_type": stype,
        "config": cfg,
        "maps": maps,
        "color": color_sock,
        "roughness": rough_sock,
        "normal_color": nm_node.outputs["Color"] if nm_node else None,
        "height": h_node.outputs["Color"] if h_node else None,
        "ao": ao_node.outputs["Color"] if ao_node else None,
    }


def attach_weather_controls(nt, x0, y0, base_color, rough_sock, norm_sock, height_sock, *, specular_base=0.28, weather=None):
    """Insert named weather-responsive shader controls (wetness, puddles, snow, frost, dry cracks)."""
    link = nt.links.new
    w_cfg = dict(weather or {})

    def _val_node(label, attr_name, default_val, py):
        n = nt.nodes.new("ShaderNodeValue")
        n.label = label
        n.name = attr_name
        n.location = (x0 - 460, py)
        n.outputs[0].default_value = float(default_val)
        return n.outputs[0]

    wet_val = _val_node("Wetness", "atelier_weather_wet", w_cfg.get("wet", 0.0), y0 + 220)
    pud_val = _val_node("Puddles", "atelier_weather_puddle", w_cfg.get("puddle", w_cfg.get("wet", 0.0) * 0.7), y0 + 140)
    snow_val = _val_node("Snow", "atelier_weather_snow", w_cfg.get("snow", 0.0), y0 + 60)
    frost_val = _val_node("Frost", "atelier_weather_frost", w_cfg.get("frost", 0.0), y0 - 20)
    crack_val = _val_node("DryCracks", "atelier_weather_dry_cracks", w_cfg.get("dry_cracks", 0.0), y0 - 100)

    # Puddle mask from height depressions + large noise
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (x0 - 460, y0 - 240)
    puddle_noise = nt.nodes.new("ShaderNodeTexNoise")
    puddle_noise.location = (x0 - 260, y0 - 240)
    puddle_noise.inputs["Scale"].default_value = 0.22
    puddle_noise.inputs["Detail"].default_value = 3.0
    link(geom.outputs["Position"], puddle_noise.inputs["Vector"])

    # Combine terrain height map (invert so troughs = 1) with puddle noise
    puddle_basis = puddle_noise.outputs["Fac"]
    if height_sock is not None:
        inv_h = nt.nodes.new("ShaderNodeMath")
        inv_h.operation = "SUBTRACT"
        inv_h.location = (x0 - 260, y0 - 400)
        inv_h.inputs[0].default_value = 1.0
        link(height_sock, inv_h.inputs[1])

        comb = nt.nodes.new("ShaderNodeMath")
        comb.operation = "MULTIPLY_ADD"
        comb.location = (x0 - 100, y0 - 300)
        comb.inputs[1].default_value = 0.55
        link(inv_h.outputs["Value"], comb.inputs[0])
        link(puddle_noise.outputs["Fac"], comb.inputs[2])
        puddle_basis = comb.outputs["Value"]

    pud_thresh = nt.nodes.new("ShaderNodeMapRange")
    pud_thresh.location = (x0 + 60, y0 - 260)
    pud_thresh.clamp = True
    pud_thresh.inputs["From Min"].default_value = 0.58
    pud_thresh.inputs["From Max"].default_value = 0.74
    link(puddle_basis, pud_thresh.inputs["Value"])

    pud_mask = nt.nodes.new("ShaderNodeMath")
    pud_mask.operation = "MULTIPLY"
    pud_mask.use_clamp = True
    pud_mask.location = (x0 + 220, y0 - 200)
    link(pud_thresh.outputs["Result"], pud_mask.inputs[0])
    link(pud_val, pud_mask.inputs[1])

    # Dry Cracks via Voronoi Distance-to-Edge
    vor_c = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_c.location = (x0 - 260, y0 - 580)
    vor_c.feature = "DISTANCE_TO_EDGE"
    vor_c.inputs["Scale"].default_value = 2.6
    link(geom.outputs["Position"], vor_c.inputs["Vector"])

    crk_line = nt.nodes.new("ShaderNodeMapRange")
    crk_line.location = (x0 - 80, y0 - 580)
    crk_line.clamp = True
    crk_line.inputs["From Min"].default_value = 0.0
    crk_line.inputs["From Max"].default_value = 0.045
    crk_line.inputs["To Min"].default_value = 1.0
    crk_line.inputs["To Max"].default_value = 0.0
    link(vor_c.outputs["Distance"], crk_line.inputs["Value"])

    crk_mask = nt.nodes.new("ShaderNodeMath")
    crk_mask.operation = "MULTIPLY"
    crk_mask.use_clamp = True
    crk_mask.location = (x0 + 80, y0 - 580)
    link(crk_line.outputs["Result"], crk_mask.inputs[0])
    link(crack_val, crk_mask.inputs[1])

    # 1. Albedo darkening when wet, pale sheen on frost/snow, darker lines in dry cracks
    cur_col = base_color
    wet_dark = nt.nodes.new("ShaderNodeMix")
    wet_dark.data_type = "RGBA"
    wet_dark.blend_type = "MULTIPLY"
    wet_dark.location = (x0 + 240, y0 + 200)
    wet_dark.inputs[7].default_value = (0.56, 0.57, 0.62, 1.0)
    link(wet_val, wet_dark.inputs["Factor"])
    link(cur_col, wet_dark.inputs[6])
    cur_col = wet_dark.outputs[2]

    crk_dark = nt.nodes.new("ShaderNodeMix")
    crk_dark.data_type = "RGBA"
    crk_dark.blend_type = "MULTIPLY"
    crk_dark.location = (x0 + 400, y0 + 180)
    crk_dark.inputs[7].default_value = (0.38, 0.30, 0.22, 1.0)
    link(crk_mask.outputs["Value"], crk_dark.inputs["Factor"])
    link(cur_col, crk_dark.inputs[6])
    cur_col = crk_dark.outputs[2]

    # Snow & Frost accumulation biased toward upward-facing normals (Normal.Z > 0.55)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (x0 - 260, y0 + 40)
    link(geom.outputs["Normal"], sep_n.inputs["Vector"])

    up_fac = nt.nodes.new("ShaderNodeMapRange")
    up_fac.location = (x0 - 80, y0 + 40)
    up_fac.clamp = True
    up_fac.inputs["From Min"].default_value = 0.52
    up_fac.inputs["From Max"].default_value = 0.85
    link(sep_n.outputs["Z"], up_fac.inputs["Value"])

    snow_amt = nt.nodes.new("ShaderNodeMath")
    snow_amt.operation = "MULTIPLY"
    snow_amt.use_clamp = True
    snow_amt.location = (x0 + 100, y0 + 40)
    link(snow_val, snow_amt.inputs[0])
    link(up_fac.outputs["Result"], snow_amt.inputs[1])

    frost_mix = nt.nodes.new("ShaderNodeMix")
    frost_mix.data_type = "RGBA"
    frost_mix.location = (x0 + 560, y0 + 180)
    frost_mix.inputs[7].default_value = (0.76, 0.84, 0.92, 1.0)
    link(frost_val, frost_mix.inputs["Factor"])
    link(cur_col, frost_mix.inputs[6])

    snow_mix = nt.nodes.new("ShaderNodeMix")
    snow_mix.data_type = "RGBA"
    snow_mix.location = (x0 + 720, y0 + 180)
    snow_mix.inputs[7].default_value = (0.82, 0.86, 0.92, 1.0)
    link(snow_amt.outputs["Value"], snow_mix.inputs["Factor"])
    link(frost_mix.outputs[2], snow_mix.inputs[6])
    cur_col = snow_mix.outputs[2]

    # 2. Roughness response: wet dampens roughness conservatively (avoiding mirror sheets!), puddles drop to ~0.07
    cur_rough = rough_sock
    if cur_rough is None:
        r_const = nt.nodes.new("ShaderNodeValue")
        r_const.location = (x0 + 180, y0 - 80)
        r_const.outputs[0].default_value = 0.80
        cur_rough = r_const.outputs[0]

    # Wet stone target roughness: blend down toward 0.34 (never 0.0 mirror!) so porous stone still shows micro-texture
    wet_rough_mix = nt.nodes.new("ShaderNodeMapRange")
    wet_rough_mix.location = (x0 + 380, y0 - 80)
    wet_rough_mix.clamp = True
    wet_rough_mix.inputs["To Min"].default_value = 0.0
    wet_rough_mix.inputs["To Max"].default_value = 0.55  # max 55% roughness reduction on wet stone
    link(wet_val, wet_rough_mix.inputs["Value"])

    r_wet = nt.nodes.new("ShaderNodeMix")
    r_wet.data_type = "FLOAT"
    r_wet.location = (x0 + 560, y0 - 80)
    r_wet.inputs[3].default_value = 0.32
    link(wet_rough_mix.outputs["Result"], r_wet.inputs["Factor"])
    link(cur_rough, r_wet.inputs[2])

    r_pud = nt.nodes.new("ShaderNodeMix")
    r_pud.data_type = "FLOAT"
    r_pud.location = (x0 + 740, y0 - 120)
    r_pud.inputs[3].default_value = 0.06
    link(pud_mask.outputs["Value"], r_pud.inputs["Factor"])
    link(r_wet.outputs[0], r_pud.inputs[2])
    cur_rough = r_pud.outputs[0]

    # 3. Normal flattening ONLY inside puddle pools + crack bump
    cur_norm = norm_sock
    if cur_norm is not None:
        crk_bump = nt.nodes.new("ShaderNodeBump")
        crk_bump.location = (x0 + 400, y0 - 440)
        crk_bump.invert = True
        crk_bump.inputs["Strength"].default_value = 0.65
        crk_bump.inputs["Distance"].default_value = 0.04
        link(crk_mask.outputs["Value"], crk_bump.inputs["Height"])
        link(cur_norm, crk_bump.inputs["Normal"])

        # Flatten normal toward world geometry normal inside actual puddle pools
        n_mix = nt.nodes.new("ShaderNodeMix")
        n_mix.data_type = "VECTOR"
        n_mix.location = (x0 + 720, y0 - 380)
        link(pud_mask.outputs["Value"], n_mix.inputs["Factor"])
        link(crk_bump.outputs["Normal"], n_mix.inputs[4])
        link(geom.outputs["Normal"], n_mix.inputs[5])
        cur_norm = n_mix.outputs[1]

    # 4. Restrained Specular IOR level (rises smoothly with wetness/puddles)
    spec_add = nt.nodes.new("ShaderNodeMath")
    spec_add.operation = "MULTIPLY_ADD"
    spec_add.use_clamp = True
    spec_add.location = (x0 + 720, y0 + 20)
    spec_add.inputs[1].default_value = 0.22
    spec_add.inputs[2].default_value = float(specular_base)
    link(wet_val, spec_add.inputs[0])

    return {
        "color": cur_col,
        "roughness": cur_rough,
        "normal": cur_norm,
        "specular": spec_add.outputs["Value"],
        "wet_factor": wet_val,
        "puddle_mask": pud_mask.outputs["Value"],
    }


def apply_anime_ground_output(nt, out_node, pbr_node, color_sock, norm_sock, ao_strength, *, profile, weather_wet_sock=None, quality="production", x_start=1100):
    """Route shaded ground color/normals through Principled BSDF + Anime cel shadow wrap (never flat plastic)."""
    link = nt.links.new
    model = profile["environment_shading"]["model"]
    shadow_tint = profile["color_palette"]["shadow_tint"]

    if model == "pbr":
        link(pbr_node.outputs["BSDF"], out_node.inputs["Surface"])
        return

    # Anime / Stylized shading branch: combine physical Principled BSDF (for roughness, wet sheen, shadows)
    # with an illustrated cel-wrapped diffuse shading pass so grounds match anime characters coherently!
    diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.location = (x_start, -260)
    diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    if norm_sock is not None:
        link(norm_sock, diffuse.inputs["Normal"])

    s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    s2rgb.location = (x_start + 180, -260)
    link(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (x_start + 360, -260)
    ramp.color_ramp.interpolation = "CONSTANT" if model == "toon_graphic" else "EASE"
    ramp.color_ramp.elements[0].position = 0.14
    ramp.color_ramp.elements[0].color = (*shadow_tint[:3], 1.0)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    if model != "toon_graphic":
        mid = ramp.color_ramp.elements.new(0.36)
        mid.color = (
            0.48 * shadow_tint[0] + 0.52,
            0.48 * shadow_tint[1] + 0.52,
            0.48 * shadow_tint[2] + 0.52,
            1.0,
        )
    link(s2rgb.outputs["Color"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (x_start + 180, -480)
    ao.samples = 4 if quality in ("draft", "preview") else 8
    ao.inputs["Distance"].default_value = float(profile["shadow_characteristics"].get("contact_ao_distance", 0.65))

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.location = (x_start + 560, -320)
    ao_mix.inputs["Factor"].default_value = min(0.85, float(ao_strength))
    link(ramp.outputs["Color"], ao_mix.inputs[6])
    link(ao.outputs["Color"], ao_mix.inputs[7])

    lit_col = nt.nodes.new("ShaderNodeMix")
    lit_col.data_type = "RGBA"
    lit_col.blend_type = "MULTIPLY"
    lit_col.location = (x_start + 740, -220)
    lit_col.inputs["Factor"].default_value = 1.0
    link(color_sock, lit_col.inputs[6])
    link(ao_mix.outputs[2], lit_col.inputs[7])

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.location = (x_start + 920, -220)
    link(lit_col.outputs[2], emit.inputs["Color"])

    # Balance: 42% illustrated cel lighting + 58% Principled BSDF in anime mode (and dynamically drop cel mix when wet!)
    base_cel_fac = 0.58 if model == "toon_graphic" else (0.36 if model == "stylized_pbr" else 0.44)
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    mix_sh.location = (x_start + 1120, 0)
    if weather_wet_sock is not None:
        wet_att = nt.nodes.new("ShaderNodeMapRange")
        wet_att.location = (x_start + 920, -40)
        wet_att.clamp = True
        wet_att.inputs["From Min"].default_value = 0.0
        wet_att.inputs["From Max"].default_value = 1.0
        wet_att.inputs["To Min"].default_value = base_cel_fac
        wet_att.inputs["To Max"].default_value = 0.12
        link(weather_wet_sock, wet_att.inputs["Value"])
        link(wet_att.outputs["Result"], mix_sh.inputs["Fac"])
    else:
        mix_sh.inputs["Fac"].default_value = base_cel_fac

    link(pbr_node.outputs["BSDF"], mix_sh.inputs[1])
    link(emit.outputs["Emission"], mix_sh.inputs[2])
    link(mix_sh.outputs["Shader"], out_node.inputs["Surface"])


def build_ground_material(
    surface_type,
    *,
    profile=None,
    quality="production",
    tint=None,
    weather=None,
    mat_name=None,
    asset_index=None,
    cache_dir=None,
    use_uv=False,
    scale_mult=1.0,
):
    """Build a complete, textured, anti-tiled, weather-aware Blender shader for any of the 16 ground surfaces."""
    stype = resolve_surface_type(surface_type)
    cfg = GROUND_MATERIAL_PROFILES[stype]
    prof = resolve_profile(profile or "cinematic_anime")
    is_anime = prof["environment_shading"]["model"] != "pbr"
    res = quality_texture_resolution(quality)

    target_name = mat_name or f"AtelierGround_{stype}_{prof['id']}_{quality}"
    mat = bpy.data.materials.get(target_name) or bpy.data.materials.new(target_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    link = nt.links.new

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1650, 0)

    vec_a, vec_b, blend_fac = build_anti_tiling_vector(
        nt,
        -1350,
        100,
        tex_coord,
        meters_per_repeat=cfg["meters_per_repeat"],
        stochastic=cfg["stochastic_tiling"] and quality != "draft",
        use_uv=use_uv,
        scale_mult=scale_mult,
    )

    ch = sample_surface_channels(
        nt,
        -1050,
        240,
        stype,
        vec_a,
        vec_b=vec_b if quality != "draft" else None,
        blend_fac=blend_fac if quality != "draft" else None,
        asset_index=asset_index,
        resolution=res,
        cache_dir=cache_dir,
        is_anime=is_anime,
        tint=tint,
    )

    # Combine NormalGL + Height micro-bump
    norm_out = None
    n_strength = float(cfg["normal_strength"]) * (0.86 if is_anime else 1.0)
    if ch["normal_color"] is not None:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-140, -760)
        nmap.inputs["Strength"].default_value = n_strength
        link(ch["normal_color"], nmap.inputs["Color"])
        norm_out = nmap.outputs["Normal"]

    if ch["height"] is not None:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (60, -820)
        bump.inputs["Strength"].default_value = float(cfg["bump_strength"])
        bump.inputs["Distance"].default_value = float(cfg["bump_distance"])
        link(ch["height"], bump.inputs["Height"])
        if norm_out is not None:
            link(norm_out, bump.inputs["Normal"])
        norm_out = bump.outputs["Normal"]

    weather_out = attach_weather_controls(
        nt,
        260,
        120,
        ch["color"],
        ch["roughness"],
        norm_out,
        ch["height"],
        specular_base=cfg["specular"],
        weather=weather,
    )

    pbr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pbr.location = (1100, 120)
    link(weather_out["color"], pbr.inputs["Base Color"])
    link(weather_out["roughness"], pbr.inputs["Roughness"])
    if weather_out["normal"] is not None:
        link(weather_out["normal"], pbr.inputs["Normal"])
    pbr.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in pbr.inputs:
        link(weather_out["specular"], pbr.inputs["Specular IOR Level"])
    if "Subsurface Weight" in pbr.inputs and cfg["subsurface"] > 0.0:
        pbr.inputs["Subsurface Weight"].default_value = float(cfg["subsurface"])

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (2320, 0)

    apply_anime_ground_output(
        nt,
        out,
        pbr,
        weather_out["color"],
        weather_out["normal"],
        cfg["ao_strength"],
        profile=prof,
        weather_wet_sock=weather_out["wet_factor"],
        quality=quality,
        x_start=1100,
    )

    mat["atelier_stylized"] = True
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_terrain_material"] = True
    mat["atelier_ground_surface"] = stype
    mat["atelier_foley_surface"] = cfg["foley_surface"]
    mat["atelier_material_class"] = "vegetation" if cfg["category"] == "vegetation" else "stone"
    mat["atelier_shading_model"] = prof["environment_shading"]["model"]
    mat["atelier_art_profile"] = prof["id"]
    mat["atelier_pbr_has_textures"] = True
    mat["atelier_texture_source"] = ch["maps"].get("source", "atelier_terrain")
    mat["atelier_meters_per_repeat"] = float(cfg["meters_per_repeat"])
    return mat
