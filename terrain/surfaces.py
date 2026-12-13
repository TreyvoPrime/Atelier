"""Terrain Surface Material Engine: Multilayer Textured Blending, Height-Lerp, Weather & ArtDirection."""
import bpy
import numpy as np

from studio.art_direction import resolve_profile
from terrain.materials import (
    GROUND_MATERIAL_PROFILES,
    apply_anime_ground_output,
    attach_weather_controls,
    load_image_cached,
    quality_texture_resolution,
    resolve_surface_type,
)
from terrain.assets import resolve_ground_texture_maps


SURFACE_PALETTES = {
    "grass": (0.20, 0.42, 0.12),
    "rock": (0.36, 0.36, 0.39),
    "dirt": (0.42, 0.30, 0.18),
    "sand": (0.64, 0.56, 0.40),
    "snow": (0.86, 0.90, 0.96),
    "mud": (0.20, 0.15, 0.11),
    "moss": (0.16, 0.34, 0.14),
    "gravel": (0.40, 0.38, 0.36),
}


def _pack_rgba_image(name, rgba):
    """Create or replace a packed Non-Color Float RGBA image from an (H, W, 4) array."""
    res_y, res_x, _ = rgba.shape
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=res_x, height=res_y, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


def _point_in_poly_mask(xs_grid, ys_grid, points):
    """Vectorized 2D ray-casting point-in-polygon mask."""
    n = len(points)
    inside = np.zeros(xs_grid.shape, dtype=bool)
    p1x, p1y = points[0]
    for i in range(1, n + 1):
        p2x, p2y = points[i % n]
        cond_y = ((p1y <= ys_grid) & (ys_grid < p2y)) | ((p2y <= ys_grid) & (ys_grid < p1y))
        denom = (p2y - p1y) if abs(p2y - p1y) > 1e-8 else 1e-8
        x_int = (ys_grid - p1y) * (p2x - p1x) / denom + p1x
        inside ^= cond_y & (xs_grid <= x_int)
        p1x, p1y = p2x, p2y
    return inside


def _dist_to_segment(xs_grid, ys_grid, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    denom = vx * vx + vy * vy
    if denom < 1e-9:
        return np.hypot(xs_grid - ax, ys_grid - ay)
    t = np.clip(((xs_grid - ax) * vx + (ys_grid - ay) * vy) / denom, 0.0, 1.0)
    return np.hypot(xs_grid - (ax + t * vx), ys_grid - (ay + t * vy))


def _rasterize_region_mask(region, xs_grid, ys_grid):
    """Rasterize a smooth [0..1] artist-defined surface region mask onto the terrain grid."""
    shape = str(region.get("shape", "circle")).lower()
    feather = max(0.25, float(region.get("feather", 2.0)))
    strength = max(0.0, min(1.0, float(region.get("strength", 1.0))))
    cx = float(region.get("center_x", region.get("x", 0.0)))
    cy = float(region.get("center_y", region.get("y", 0.0)))

    if shape == "circle":
        rad = max(0.5, float(region.get("radius", 8.0)))
        dist = np.hypot(xs_grid - cx, ys_grid - cy) - rad
    elif shape == "rect":
        hw = max(0.5, float(region.get("width", 10.0)) * 0.5)
        hl = max(0.5, float(region.get("length", region.get("height", 10.0))) * 0.5)
        dx = np.abs(xs_grid - cx) - hw
        dy = np.abs(ys_grid - cy) - hl
        dist = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0)) + np.minimum(np.maximum(dx, dy), 0.0)
    elif shape == "polygon" and len(region.get("points", ())) >= 3:
        pts = [(float(p[0]), float(p[1])) for p in region["points"]]
        inside = _point_in_poly_mask(xs_grid, ys_grid, pts)
        edge_d = np.full(xs_grid.shape, 1e6, dtype=np.float64)
        for i in range(len(pts)):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % len(pts)]
            edge_d = np.minimum(edge_d, _dist_to_segment(xs_grid, ys_grid, ax, ay, bx, by))
        dist = np.where(inside, -edge_d, edge_d)
    elif shape in ("corridor", "polyline", "path") and len(region.get("points", ())) >= 2:
        pts = [(float(p[0]), float(p[1])) for p in region["points"]]
        hw = max(0.4, float(region.get("width", 3.0)) * 0.5)
        seg_d = np.full(xs_grid.shape, 1e6, dtype=np.float64)
        for i in range(len(pts) - 1):
            seg_d = np.minimum(seg_d, _dist_to_segment(xs_grid, ys_grid, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
        dist = seg_d - hw
    else:
        return np.zeros(xs_grid.shape, dtype=np.float64)

    mask = np.clip(1.0 - np.clip((dist + feather * 0.35) / feather, 0.0, 1.0), 0.0, 1.0)
    return mask * strength


def _compute_snow_line(heightfield, spec):
    """Determine realistic snow elevation, avoiding false snow on low rolling hills."""
    geo_cfg = spec.data.get("geology", {})
    if geo_cfg.get("snow_line") is not None:
        return float(geo_cfg["snow_line"])
    h_min = float(heightfield.min())
    h_max = float(heightfield.max())
    span = h_max - h_min
    biomes_used = {str(b).lower() for b in spec.data.get("biomes", {}).get("presets", ())}
    weather_snow = float(spec.data.get("weather", {}).get("snow", 0.0) or 0.0)
    if "tundra" in biomes_used or "alpine" in biomes_used:
        return h_min + max(4.0, span * 0.45)
    if weather_snow > 0.35:
        return h_min - 1.0
    if span >= 42.0:
        return h_min + span * 0.80
    return h_max + 80.0


def _compute_building_proximity_masks(heightfield, building_placements, spec):
    """Compute compacted foundation dirt and damp-wall moss rings around building footprints."""
    res_y, res_x = heightfield.shape
    w = float(spec.data["geometry"]["width"])
    l = float(spec.data["geometry"]["length"])
    xs = np.linspace(-w * 0.5, w * 0.5, res_x)[None, :]
    ys = np.linspace(-l * 0.5, l * 0.5, res_y)[:, None]
    found_wear = np.zeros_like(heightfield, dtype=np.float64)
    damp_moss = np.zeros_like(heightfield, dtype=np.float64)
    for bld in building_placements or ():
        origin = bld.get("origin") or bld.get("location") or (0.0, 0.0)
        bx, by = float(origin[0]), float(origin[1])
        hw = max(1.0, float(bld.get("width", 6.0)) * 0.55)
        hl = max(1.0, float(bld.get("length", 6.0)) * 0.55)
        dx = np.maximum(0.0, np.abs(xs - bx) - hw)
        dy = np.maximum(0.0, np.abs(ys - by) - hl)
        dist = np.hypot(dx, dy)
        wear = np.clip(1.0 - dist / 1.9, 0.0, 1.0) ** 1.4
        moss = np.clip(1.0 - dist / 1.35, 0.0, 1.0) * np.clip((ys - by + hl) / (2.0 * hl), 0.25, 1.0)
        found_wear = np.maximum(found_wear, wear)
        damp_moss = np.maximum(damp_moss, moss * 0.72)
    return found_wear, damp_moss


def compute_surface_splatmap(heightfield, slope_deg, water_mask, shore_mask, road_mask, biome_res, spec):
    """Compute RGBA splat weights: R=grass/primary, G=rock/cliff, B=dirt/shore/road, A=snow/alpine."""
    geo_cfg = spec.data.get("geology", {})
    cliff_deg = float(geo_cfg.get("cliff_threshold_deg", 32.0))
    snow_line = _compute_snow_line(heightfield, spec)

    rock = np.clip((slope_deg - (cliff_deg - 10.0)) / 12.0, 0.0, 1.0)
    dirt = np.clip(road_mask * 1.2 + shore_mask * 0.75 + water_mask * 0.85, 0.0, 1.0)
    snow_elev = np.clip((heightfield - snow_line) / 4.5, 0.0, 1.0)
    snow_biome = biome_res["weights"].get("tundra", np.zeros_like(heightfield)) * 0.8
    snow = np.clip((snow_elev + snow_biome) * (1.0 - rock * 0.75), 0.0, 1.0)
    grass = np.clip(1.0 - np.maximum(rock, np.maximum(dirt, snow)), 0.0, 1.0)

    total = np.maximum(1e-5, grass + rock + dirt + snow)
    rgba = np.stack([grass / total, rock / total, dirt / total, snow / total], axis=-1)
    return rgba


def _resolve_layer_palette(spec, biome_res):
    """Pick the semantic ground surface types for each terrain blend slot based on biomes and config."""
    surf_cfg = dict(spec.data.get("surfaces", {}))
    biomes_used = [str(b).lower() for b in spec.data.get("biomes", {}).get("presets", ())]
    weights = biome_res.get("weights", {})

    def _w_mean(key):
        arr = weights.get(key)
        return float(arr.mean()) if arr is not None else 0.0

    default_base = "grass"
    if surf_cfg.get("primary_ground"):
        default_base = resolve_surface_type(surf_cfg["primary_ground"])
    elif "desert" in biomes_used and _w_mean("desert") >= max(_w_mean("grassland"), 0.25):
        default_base = "sand"
    elif "agricultural" in biomes_used or "farmland" in biomes_used:
        default_base = "agricultural_field"

    rock_surf = resolve_surface_type(surf_cfg.get("rock_surface", "rocky_terrain"))
    dirt_surf = resolve_surface_type(
        surf_cfg.get("dirt_surface", "sand" if default_base == "sand" else "packed_dirt")
    )
    forest_surf = resolve_surface_type(surf_cfg.get("forest_floor_surface", "forest_floor"))
    moss_surf = resolve_surface_type(surf_cfg.get("moss_surface", "moss"))
    mud_surf = resolve_surface_type(surf_cfg.get("mud_surface", "mud"))
    snow_surf = resolve_surface_type(surf_cfg.get("high_elevation_surface", "snow"))

    region_surf = None
    for reg in spec.data.get("surface_regions", ()):
        if reg.get("surface"):
            region_surf = resolve_surface_type(reg["surface"])
            break

    return {
        "base": default_base,
        "rock": rock_surf,
        "dirt": dirt_surf,
        "forest_floor": forest_surf,
        "moss": moss_surf,
        "mud": mud_surf,
        "snow": snow_surf,
        "region": region_surf,
    }


def compute_multilayer_terrain_masks(
    heightfield,
    slope_deg,
    water_mask,
    shore_mask,
    road_mask,
    biome_res,
    spec,
    *,
    building_placements=(),
    canopy_mask=None,
):
    """Compute primary splatmap, environmental detail map, region mask, and layer palette."""
    splat = compute_surface_splatmap(heightfield, slope_deg, water_mask, shore_mask, road_mask, biome_res, spec)
    res_y, res_x = heightfield.shape
    w = float(spec.data["geometry"]["width"])
    l = float(spec.data["geometry"]["length"])
    xs_grid, ys_grid = np.meshgrid(
        np.linspace(-w * 0.5, w * 0.5, res_x),
        np.linspace(-l * 0.5, l * 0.5, res_y),
    )

    palette = _resolve_layer_palette(spec, biome_res)

    # Concavity (negative Laplacian highlights bowls, gullies, drainage troughs)
    padded = np.pad(heightfield, 1, mode="edge")
    lap = (
        padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        - 4.0 * heightfield
    )
    concavity = np.clip(lap * 1.4, 0.0, 1.0)
    flatness = np.clip(1.0 - slope_deg / 26.0, 0.0, 1.0)

    # Moisture & mud near water, shore, and drainage depressions
    weather_cfg = spec.data.get("weather", {})
    wet_boost = float(weather_cfg.get("wet", 0.0) or 0.0)
    mud = np.clip(shore_mask * 0.90 + water_mask * 0.95 + concavity * flatness * (0.35 + 0.55 * wet_boost), 0.0, 1.0)

    # Moss grows along shaded/rock bases, moist low ledges, and near damp building foundations
    found_wear, found_moss = _compute_building_proximity_masks(heightfield, building_placements, spec)
    rock_foot = np.clip((slope_deg - 16.0) / 14.0, 0.0, 1.0) * np.clip(1.0 - (slope_deg - 38.0) / 14.0, 0.0, 1.0)
    surf_cfg = spec.data.get("surfaces", {})
    moss_mult = float(surf_cfg.get("moss_strength", 0.75))
    moss = np.clip(np.maximum(rock_foot * 0.55 + shore_mask * 0.35, found_moss) * moss_mult, 0.0, 1.0)

    # Forest floor / fallen leaves from canopy mask or forest biome weights
    forest_w = biome_res.get("weights", {}).get("forest", np.zeros_like(heightfield))
    leaves = np.clip(forest_w * 0.85, 0.0, 1.0)
    if canopy_mask is not None:
        leaves = np.maximum(leaves, np.clip(canopy_mask, 0.0, 1.0))

    # Foundation wear & soft road border dirt
    padded_r = np.pad(road_mask, 2, mode="edge")
    road_halo = np.maximum.reduce([
        padded_r[:-4, 2:-2], padded_r[4:, 2:-2], padded_r[2:-2, :-4], padded_r[2:-2, 4:]
    ])
    wear = np.clip(np.maximum(found_wear, (road_halo - road_mask * 0.5) * 0.72), 0.0, 1.0)
    splat[:, :, 2] = np.maximum(splat[:, :, 2], wear * 0.65)

    # Artist-defined surface regions
    region_mask = np.zeros_like(heightfield, dtype=np.float64)
    for reg in spec.data.get("surface_regions", ()):
        m = _rasterize_region_mask(reg, xs_grid, ys_grid)
        surf = resolve_surface_type(reg.get("surface", palette["dirt"]))
        if surf in ("packed_dirt", "loose_soil", "gravel", "sand"):
            splat[:, :, 2] = np.clip(splat[:, :, 2] * (1.0 - m) + m, 0.0, 1.0)
        elif surf in ("rocky_terrain",):
            splat[:, :, 1] = np.clip(splat[:, :, 1] * (1.0 - m) + m, 0.0, 1.0)
        elif surf in ("snow",):
            splat[:, :, 3] = np.clip(splat[:, :, 3] * (1.0 - m) + m, 0.0, 1.0)
        elif surf in ("moss",):
            moss = np.maximum(moss, m)
        elif surf in ("mud",):
            mud = np.maximum(mud, m)
        elif surf in ("forest_floor",):
            leaves = np.maximum(leaves, m)
        else:
            # Explicit regional surface material (e.g. cobblestone plaza, agricultural_field, marble_flooring)
            region_mask = np.maximum(region_mask, m)

    # Re-normalize splat weights cleanly
    tot = np.maximum(1e-5, splat[:, :, 0] + splat[:, :, 1] + splat[:, :, 2] + splat[:, :, 3])
    splat = splat / tot[:, :, None]

    detail_rgba = np.stack([moss, mud, leaves, wear], axis=-1)
    # Build discrete dominant surface classification grid for character foley/footprints
    dom_idx = np.argmax(splat, axis=-1).astype(np.int32)
    surface_names = [palette["base"], palette["rock"], palette["dirt"], palette["snow"]]
    # Override indices 4..7 for moss, mud, forest_floor, region
    dom_idx = np.where(leaves > 0.55, 6, dom_idx)
    dom_idx = np.where(mud > 0.55, 5, dom_idx)
    dom_idx = np.where(moss > 0.62, 4, dom_idx)
    if palette.get("region"):
        dom_idx = np.where(region_mask > 0.50, 7, dom_idx)
    surface_names.extend([palette["moss"], palette["mud"], palette["forest_floor"], palette.get("region") or palette["dirt"]])

    return {
        "splat_rgba": splat,
        "detail_rgba": detail_rgba,
        "region_mask": region_mask,
        "layer_palette": palette,
        "surface_class_grid": dom_idx,
        "surface_class_names": surface_names,
    }


def _height_blend_factor(nt, weight_sock, h_over_sock, h_under_sock, contrast, x_pos, y_pos):
    """Height-aware layer blend: crevices/mortar fill first before elevated peaks."""
    link = nt.links.new
    diff = nt.nodes.new("ShaderNodeMath")
    diff.operation = "SUBTRACT"
    diff.location = (x_pos, y_pos)
    link(h_over_sock, diff.inputs[0])
    link(h_under_sock, diff.inputs[1])

    scaled_diff = nt.nodes.new("ShaderNodeMath")
    scaled_diff.operation = "MULTIPLY"
    scaled_diff.location = (x_pos + 150, y_pos)
    scaled_diff.inputs[1].default_value = float(contrast)
    link(diff.outputs["Value"], scaled_diff.inputs[0])

    bias = nt.nodes.new("ShaderNodeMath")
    bias.operation = "ADD"
    bias.location = (x_pos + 300, y_pos)
    link(weight_sock, bias.inputs[0])
    link(scaled_diff.outputs["Value"], bias.inputs[1])

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.location = (x_pos + 450, y_pos)
    ramp.clamp = True
    ramp.inputs["From Min"].default_value = 0.28
    ramp.inputs["From Max"].default_value = 0.72
    link(bias.outputs["Value"], ramp.inputs["Value"])
    return ramp.outputs["Result"]


def _build_domain_warped_world_uv(nt, tex_coord, x0, y0, meters_per_repeat):
    """Build world-space metric mapping with subtle smooth coordinate warp to prevent grid tiling."""
    link = nt.links.new
    scale = 1.0 / max(0.3, float(meters_per_repeat))

    # Low-frequency smooth offset so organic textures never reveal grid repeats over 200m+ valleys
    warp_noise = nt.nodes.new("ShaderNodeTexNoise")
    warp_noise.location = (x0 - 240, y0 - 160)
    warp_noise.inputs["Scale"].default_value = 0.085
    warp_noise.inputs["Detail"].default_value = 2.0
    link(tex_coord.outputs["Object"], warp_noise.inputs["Vector"])

    warp_vec = nt.nodes.new("ShaderNodeVectorMath")
    warp_vec.operation = "SCALE"
    warp_vec.location = (x0 - 60, y0 - 160)
    warp_vec.inputs["Scale"].default_value = 0.14
    link(warp_noise.outputs["Color"], warp_vec.inputs[0])

    mapped = nt.nodes.new("ShaderNodeMapping")
    mapped.location = (x0 - 240, y0 + 20)
    mapped.inputs["Scale"].default_value = (scale, scale, scale)
    link(tex_coord.outputs["Object"], mapped.inputs["Vector"])

    add_warp = nt.nodes.new("ShaderNodeVectorMath")
    add_warp.operation = "ADD"
    add_warp.location = (x0 + 120, y0 + 20)
    link(mapped.outputs["Vector"], add_warp.inputs[0])
    link(warp_vec.outputs["Vector"], add_warp.inputs[1])
    return add_warp.outputs["Vector"]


def _sample_compact_layer(nt, surface_type, vec_sock, *, res, is_anime, include_roughness=True, include_height=False, x0=-700, y0=0):
    """Sample a terrain surface layer with constrained sampler count + anime tonal tuning."""
    link = nt.links.new
    stype = resolve_surface_type(surface_type)
    cfg = GROUND_MATERIAL_PROFILES[stype]
    maps = resolve_ground_texture_maps(stype, resolution=res)

    def _tex(kind, colorspace, py):
        p = maps.get(kind)
        if not p:
            return None
        t = nt.nodes.new("ShaderNodeTexImage")
        t.label = f"{stype}_{kind}"
        t.location = (x0, py)
        t.image = load_image_cached(p, colorspace)
        link(vec_sock, t.inputs["Vector"])
        return t

    bc_t = _tex("BaseColor", "sRGB", y0)
    col_sock = bc_t.outputs["Color"] if bc_t else None
    if col_sock and is_anime:
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.location = (x0 + 240, y0)
        hsv.inputs["Saturation"].default_value = float(cfg["anime_saturation"])
        hsv.inputs["Value"].default_value = float(cfg["anime_value"])
        link(col_sock, hsv.inputs["Color"])
        col_sock = hsv.outputs["Color"]

    nm_t = _tex("NormalGL", "Non-Color", y0 - 220)
    rough_sock = None
    if include_roughness:
        r_t = _tex("Roughness", "Non-Color", y0 - 440) or _tex("ORM", "Non-Color", y0 - 440)
        if r_t is not None:
            raw_r = r_t.outputs["Color"]
            if "ORM" in r_t.label:
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                sep.location = (x0 + 200, y0 - 440)
                link(raw_r, sep.inputs["Color"])
                raw_r = sep.outputs["Green"]
            r_map = nt.nodes.new("ShaderNodeMapRange")
            r_map.location = (x0 + 360, y0 - 440)
            r_map.clamp = True
            r_map.inputs["To Min"].default_value = float(cfg["roughness_min"])
            r_map.inputs["To Max"].default_value = float(cfg["roughness_max"])
            link(raw_r, r_map.inputs["Value"])
            rough_sock = r_map.outputs["Result"]
    if rough_sock is None:
        rv = nt.nodes.new("ShaderNodeValue")
        rv.location = (x0 + 240, y0 - 440)
        rv.outputs[0].default_value = 0.5 * (cfg["roughness_min"] + cfg["roughness_max"])
        rough_sock = rv.outputs[0]

    h_sock = None
    if include_height:
        h_t = _tex("Height", "Non-Color", y0 - 660)
        if h_t is not None:
            h_sock = h_t.outputs["Color"]
    if h_sock is None:
        hv = nt.nodes.new("ShaderNodeValue")
        hv.location = (x0 + 240, y0 - 660)
        hv.outputs[0].default_value = 0.5
        h_sock = hv.outputs[0]

    return {
        "surface_type": stype,
        "cfg": cfg,
        "color": col_sock,
        "normal_color": nm_t.outputs["Color"] if nm_t else None,
        "roughness": rough_sock,
        "height": h_sock,
    }


def build_terrain_material(
    name,
    splat_rgba,
    spec,
    art_profile=None,
    quality="preview",
    *,
    detail_rgba=None,
    layer_palette=None,
    region_mask=None,
    weather=None,
):
    """Build a multilayer textured, height-blended, anti-tiled, weather-responsive terrain shader."""
    profile = resolve_profile(art_profile or spec.data["production"].get("art_direction", "stylized_fantasy"))
    model = profile["environment_shading"]["model"]
    is_anime = model != "pbr"
    ao_strength = float(profile["environment_shading"].get("ao_strength", 0.42))
    res = quality_texture_resolution(quality)
    is_draft = (quality or "preview").lower() == "draft"

    splat_img = _pack_rgba_image(f"{name}_Splat", splat_rgba)
    detail_img = _pack_rgba_image(f"{name}_Detail", detail_rgba) if detail_rgba is not None else None
    reg_img = None
    if region_mask is not None and float(np.max(region_mask)) > 0.02:
        reg_rgba = np.stack([region_mask, region_mask, region_mask, np.ones_like(region_mask)], axis=-1)
        reg_img = _pack_rgba_image(f"{name}_Region", reg_rgba)

    palette = dict(layer_palette or {})
    if not palette:
        biomes_used = spec.data.get("biomes", {}).get("presets", ())
        base_s = "sand" if ("desert" in biomes_used and "grassland" not in biomes_used) else "grass"
        palette = {
            "base": base_s,
            "rock": "rocky_terrain",
            "dirt": "sand" if base_s == "sand" else "packed_dirt",
            "moss": "moss",
            "mud": "mud",
            "forest_floor": "forest_floor",
            "snow": "snow",
            "region": None,
        }

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    link = nt.links.new
    nodes.clear()

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-2200, 100)

    splat_tex = nodes.new("ShaderNodeTexImage")
    splat_tex.image = splat_img
    splat_tex.location = (-1850, 560)
    splat_tex.interpolation = "Linear"
    link(tex_coord.outputs["UV"], splat_tex.inputs["Vector"])

    splat_sep = nodes.new("ShaderNodeSeparateColor")
    splat_sep.location = (-1580, 560)
    link(splat_tex.outputs["Color"], splat_sep.inputs["Color"])

    # Sample core layers compactly (keeping <= 16 image nodes for rapid EEVEE compile!)
    vec_base = _build_domain_warped_world_uv(nt, tex_coord, -1850, 220, GROUND_MATERIAL_PROFILES[palette["base"]]["meters_per_repeat"])
    vec_rock = _build_domain_warped_world_uv(nt, tex_coord, -1850, -60, GROUND_MATERIAL_PROFILES[palette["rock"]]["meters_per_repeat"])
    vec_dirt = _build_domain_warped_world_uv(nt, tex_coord, -1850, -340, GROUND_MATERIAL_PROFILES[palette["dirt"]]["meters_per_repeat"])

    l_base = _sample_compact_layer(nt, palette["base"], vec_base, res=res, is_anime=is_anime, include_roughness=not is_draft, include_height=not is_draft, x0=-1200, y0=320)
    l_rock = _sample_compact_layer(nt, palette["rock"], vec_rock, res=res, is_anime=is_anime, include_roughness=not is_draft, include_height=False, x0=-1200, y0=-240)
    l_dirt = _sample_compact_layer(nt, palette["dirt"], vec_dirt, res=res, is_anime=is_anime, include_roughness=not is_draft, include_height=not is_draft, x0=-1200, y0=-800)

    contrast = float(spec.data.get("surfaces", {}).get("height_blend_contrast", 0.42))

    def _blend_layer(x, y, fac_sock, col_a, col_b, norm_a, norm_b, rough_a, rough_b, h_a, h_b):
        if h_a is not None and h_b is not None and not is_draft:
            blend = _height_blend_factor(nt, fac_sock, h_b, h_a, contrast, x - 520, y - 160)
        else:
            blend = fac_sock
        m_col = nodes.new("ShaderNodeMix")
        m_col.data_type = "RGBA"
        m_col.location = (x, y)
        link(blend, m_col.inputs["Factor"])
        link(col_a, m_col.inputs[6])
        link(col_b, m_col.inputs[7])

        m_rough = nodes.new("ShaderNodeMix")
        m_rough.data_type = "FLOAT"
        m_rough.location = (x, y - 220)
        link(blend, m_rough.inputs["Factor"])
        link(rough_a, m_rough.inputs[2])
        link(rough_b, m_rough.inputs[3])

        norm_out = norm_a
        if norm_a is not None and norm_b is not None:
            m_norm = nodes.new("ShaderNodeMix")
            m_norm.data_type = "RGBA"
            m_norm.location = (x, y - 420)
            link(blend, m_norm.inputs["Factor"])
            link(norm_a, m_norm.inputs[6])
            link(norm_b, m_norm.inputs[7])
            norm_out = m_norm.outputs[2]
        return m_col.outputs[2], norm_out, m_rough.outputs[0]

    # Blend Base -> Rock -> Dirt with height-aware transitions
    col_cur, norm_cur, rough_cur = _blend_layer(
        -420, 280,
        splat_sep.outputs["Green"],
        l_base["color"], l_rock["color"],
        l_base["normal_color"], l_rock["normal_color"],
        l_base["roughness"], l_rock["roughness"],
        l_base["height"], l_rock["height"],
    )
    col_cur, norm_cur, rough_cur = _blend_layer(
        -120, 260,
        splat_sep.outputs["Blue"],
        col_cur, l_dirt["color"],
        norm_cur, l_dirt["normal_color"],
        rough_cur, l_dirt["roughness"],
        l_base["height"], l_dirt["height"],
    )

    # Macro tonal breakup (6m + 22m clouds) so large grassy/rocky plains never look flat
    macro_n = nodes.new("ShaderNodeTexNoise")
    macro_n.location = (-420, -340)
    macro_n.inputs["Scale"].default_value = 0.075
    macro_n.inputs["Detail"].default_value = 3.0
    link(tex_coord.outputs["Object"], macro_n.inputs["Vector"])
    macro_ramp = nodes.new("ShaderNodeMapRange")
    macro_ramp.location = (-220, -340)
    macro_ramp.clamp = True
    macro_ramp.inputs["To Min"].default_value = 0.88
    macro_ramp.inputs["To Max"].default_value = 1.12
    link(macro_n.outputs["Fac"], macro_ramp.inputs["Value"])
    macro_mul = nodes.new("ShaderNodeMix")
    macro_mul.data_type = "RGBA"
    macro_mul.blend_type = "MULTIPLY"
    macro_mul.location = (120, 240)
    macro_mul.inputs["Factor"].default_value = 1.0
    link(col_cur, macro_mul.inputs[6])
    link(macro_ramp.outputs["Result"], macro_mul.inputs[7])
    col_cur = macro_mul.outputs[2]

    # Environmental detail overlays (moss, mud/moisture, fallen leaves, foundation wear)
    if detail_img is not None:
        det_tex = nodes.new("ShaderNodeTexImage")
        det_tex.image = detail_img
        det_tex.location = (-1850, 860)
        det_tex.interpolation = "Linear"
        link(tex_coord.outputs["UV"], det_tex.inputs["Vector"])

        det_sep = nodes.new("ShaderNodeSeparateColor")
        det_sep.location = (-1580, 860)
        link(det_tex.outputs["Color"], det_sep.inputs["Color"])

        def _tint_overlay(x, y, fac_sock, target_col, target_rough, cur_c, cur_r, blend_mode="MIX"):
            mc = nodes.new("ShaderNodeMix")
            mc.data_type = "RGBA"
            mc.blend_type = blend_mode
            mc.location = (x, y)
            mc.inputs[7].default_value = (*target_col, 1.0)
            link(fac_sock, mc.inputs["Factor"])
            link(cur_c, mc.inputs[6])

            mr = nodes.new("ShaderNodeMix")
            mr.data_type = "FLOAT"
            mr.location = (x, y - 180)
            mr.inputs[3].default_value = float(target_rough)
            link(fac_sock, mr.inputs["Factor"])
            link(cur_r, mr.inputs[2])
            return mc.outputs[2], mr.outputs[0]

        # Moss near damp walls & rock feet
        col_cur, rough_cur = _tint_overlay(340, 420, det_sep.outputs["Red"], (0.14, 0.25, 0.08), 0.86, col_cur, rough_cur)
        # Fallen leaves & forest floor litter beneath tree canopies
        col_cur, rough_cur = _tint_overlay(520, 420, det_sep.outputs["Blue"], (0.28, 0.17, 0.07), 0.84, col_cur, rough_cur)
        # Compacted dusty foundation/road-edge wear
        col_cur, rough_cur = _tint_overlay(700, 420, det_tex.outputs["Alpha"], (0.30, 0.24, 0.17), 0.88, col_cur, rough_cur)
        # Muddy soil depressions & shore moisture
        col_cur, rough_cur = _tint_overlay(880, 420, det_sep.outputs["Green"], (0.14, 0.10, 0.06), 0.34, col_cur, rough_cur)

    # Optional artist-defined region surface overlay (e.g. cobblestone courtyard, agricultural field)
    if reg_img is not None and palette.get("region"):
        r_tex = nodes.new("ShaderNodeTexImage")
        r_tex.image = reg_img
        r_tex.location = (-1580, 1100)
        link(tex_coord.outputs["UV"], r_tex.inputs["Vector"])
        vec_reg = _build_domain_warped_world_uv(nt, tex_coord, -1850, -640, GROUND_MATERIAL_PROFILES[palette["region"]]["meters_per_repeat"])
        l_reg = _sample_compact_layer(nt, palette["region"], vec_reg, res=res, is_anime=is_anime, include_roughness=True, include_height=False, x0=-1200, y0=-1260)
        col_cur, norm_cur, rough_cur = _blend_layer(
            1060, 320, r_tex.outputs["Color"], col_cur, l_reg["color"], norm_cur, l_reg["normal_color"], rough_cur, l_reg["roughness"], None, None
        )

    # Optional mesh vertex color attribute "atelier_paint" ONLY if explicitly enabled by spec
    if spec.data.get("surfaces", {}).get("enable_vertex_paint"):
        vcol = nodes.new("ShaderNodeAttribute")
        vcol.attribute_name = "atelier_paint"
        vcol.location = (880, 120)
        vmix = nodes.new("ShaderNodeMix")
        vmix.data_type = "RGBA"
        vmix.location = (1180, 120)
        link(vcol.outputs["Alpha"], vmix.inputs["Factor"])
        link(col_cur, vmix.inputs[6])
        link(vcol.outputs["Color"], vmix.inputs[7])
        col_cur = vmix.outputs[2]

    # Splat Alpha alpine snow mask + Weather snow combined cleanly via MAX so either triggers realistic snow
    norm_out = None
    if norm_cur is not None:
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.location = (940, -520)
        nmap.inputs["Strength"].default_value = 0.62 if is_anime else 0.78
        link(norm_cur, nmap.inputs["Color"])
        norm_out = nmap.outputs["Normal"]

    if l_base["height"] is not None and not is_draft:
        bump = nodes.new("ShaderNodeBump")
        bump.location = (1140, -560)
        bump.inputs["Strength"].default_value = 0.24 if is_anime else 0.36
        bump.inputs["Distance"].default_value = 0.04
        link(l_base["height"], bump.inputs["Height"])
        if norm_out is not None:
            link(norm_out, bump.inputs["Normal"])
        norm_out = bump.outputs["Normal"]

    # Snow from splat Alpha mixed into color & roughness before global weather controls
    snow_c = nodes.new("ShaderNodeMix")
    snow_c.data_type = "RGBA"
    snow_c.location = (1320, 220)
    snow_c.inputs[7].default_value = (0.83, 0.87, 0.93, 1.0)
    link(splat_tex.outputs["Alpha"], snow_c.inputs["Factor"])
    link(col_cur, snow_c.inputs[6])

    w_cfg = dict(weather or spec.data.get("weather") or {})
    weather_out = attach_weather_controls(
        nt,
        1520,
        140,
        snow_c.outputs[2],
        rough_cur,
        norm_out,
        l_base["height"],
        specular_base=0.22 if is_anime else 0.34,
        weather=w_cfg,
    )

    pbr = nodes.new("ShaderNodeBsdfPrincipled")
    pbr.location = (2320, 140)
    link(weather_out["color"], pbr.inputs["Base Color"])
    link(weather_out["roughness"], pbr.inputs["Roughness"])
    if weather_out["normal"] is not None:
        link(weather_out["normal"], pbr.inputs["Normal"])
    pbr.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in pbr.inputs:
        link(weather_out["specular"], pbr.inputs["Specular IOR Level"])

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (3560, 0)
    apply_anime_ground_output(
        nt,
        out,
        pbr,
        weather_out["color"],
        weather_out["normal"],
        ao_strength,
        profile=profile,
        weather_wet_sock=weather_out["wet_factor"],
        quality=quality,
        x_start=2320,
    )

    mat["atelier_stylized"] = True
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_terrain_material"] = True
    mat["atelier_shading_model"] = model
    mat["atelier_material_class"] = "stone"
    mat["atelier_terrain_layers"] = ",".join(str(palette.get(k, "")) for k in ("base", "rock", "dirt", "region") if palette.get(k))
    mat["atelier_pbr_has_textures"] = True
    return mat
