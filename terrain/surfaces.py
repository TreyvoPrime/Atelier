"""Terrain Surface Material Engine: splatmap blending (grass, rock, dirt/sand, snow) + ArtDirection."""
import bpy
import numpy as np

from studio.art_direction import resolve_profile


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


def compute_surface_splatmap(heightfield, slope_deg, water_mask, shore_mask, road_mask, biome_res, spec):
    """Compute RGBA splat weights: R=grass, G=rock/cliff, B=dirt/shore/road, A=snow/alpine."""
    geo_cfg = spec.data.get("geology", {})
    cliff_deg = float(geo_cfg.get("cliff_threshold_deg", 32.0))
    h_min = float(heightfield.min())
    h_max = max(h_min + 1.0, float(heightfield.max()))
    snow_line = h_min + (h_max - h_min) * 0.82 if (h_max - h_min) > 16.0 else h_max + 20.0

    # Rock rises sharply on slopes > cliff_deg - 8
    rock = np.clip((slope_deg - (cliff_deg - 10.0)) / 12.0, 0.0, 1.0)
    # Dirt / Sand / Path on roads, shorelines, riverbeds
    dirt = np.clip(road_mask * 1.2 + shore_mask * 0.75 + water_mask * 0.85, 0.0, 1.0)
    # Snow on high alpine peaks (modulated by shallow slope so cliffs stay rocky!)
    snow_elev = np.clip((heightfield - snow_line) / 4.5, 0.0, 1.0)
    snow_biome = biome_res["weights"].get("tundra", np.zeros_like(heightfield)) * 0.8
    snow = np.clip((snow_elev + snow_biome) * (1.0 - rock * 0.75), 0.0, 1.0)

    # Grass fills remaining non-rock/non-dirt/non-snow ground
    grass = np.clip(1.0 - np.maximum(rock, np.maximum(dirt, snow)), 0.0, 1.0)

    # Normalize RGB + A cleanly
    total = np.maximum(1e-5, grass + rock + dirt + snow)
    rgba = np.stack([grass / total, rock / total, dirt / total, snow / total], axis=-1)
    return rgba


def build_terrain_material(name, splat_rgba, spec, art_profile=None, quality="preview"):
    """Build a reusable, profile-aware blended terrain shader using a packed RGBA splatmap."""
    profile = resolve_profile(art_profile or spec.data["production"].get("art_direction", "stylized_fantasy"))
    model = profile["environment_shading"]["model"]
    shadow_tint = profile["color_palette"]["shadow_tint"]
    ao_strength = float(profile["environment_shading"].get("ao_strength", 0.4))

    res_y, res_x, _ = splat_rgba.shape
    img_name = f"{name}_Splat"
    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    img = bpy.data.images.new(img_name, width=res_x, height=res_y, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    # Blender image pixels are flat RGBA float [0..1] bottom-to-top
    img.pixels.foreach_set(splat_rgba.astype(np.float32).ravel())
    img.pack()

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (1100, 0)

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1100, 100)

    splat_tex = nodes.new("ShaderNodeTexImage")
    splat_tex.image = img
    splat_tex.location = (-820, 320)
    splat_tex.interpolation = "Linear"
    link(tex_coord.outputs["UV"], splat_tex.inputs["Vector"])

    # Procedural grain variation for Grass, Rock, Dirt, Snow
    def _surface_color(label, col_a, col_b, scale, y_pos):
        n = nodes.new("ShaderNodeTexNoise")
        n.location = (-820, y_pos)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 4.0
        link(tex_coord.outputs["Object"], n.inputs["Vector"])
        mix = nodes.new("ShaderNodeMixRGB")
        mix.location = (-580, y_pos)
        mix.inputs[1].default_value = (*col_a, 1.0)
        mix.inputs[2].default_value = (*col_b, 1.0)
        link(n.outputs["Fac"], mix.inputs["Fac"])
        return mix.outputs["Color"]

    biomes_used = spec.data.get("biomes", {}).get("presets", [])
    if "desert" in biomes_used and "grassland" not in biomes_used:
        c_grass = _surface_color("Sand", (0.58, 0.49, 0.34), (0.68, 0.58, 0.41), 0.35, 60)
    else:
        c_grass = _surface_color("Grass", (0.16, 0.38, 0.10), (0.28, 0.50, 0.14), 0.30, 60)
    c_rock = _surface_color("Rock", (0.30, 0.30, 0.34), (0.44, 0.43, 0.46), 0.45, -140)
    c_dirt = _surface_color("Dirt", (0.36, 0.25, 0.15), (0.52, 0.38, 0.23), 0.50, -340)
    c_snow = _surface_color("Snow", (0.82, 0.88, 0.95), (0.94, 0.96, 0.99), 0.40, -540)

    # Blend R (grass) -> G (rock) -> B (dirt) -> A (snow)
    sep = nodes.new("ShaderNodeSeparateColor")
    sep.location = (-580, 320)
    link(splat_tex.outputs["Color"], sep.inputs["Color"])

    mix_gr = nodes.new("ShaderNodeMixRGB")
    mix_gr.location = (-280, 80)
    link(sep.outputs["Green"], mix_gr.inputs["Fac"])
    link(c_grass, mix_gr.inputs[1])
    link(c_rock, mix_gr.inputs[2])

    mix_d = nodes.new("ShaderNodeMixRGB")
    mix_d.location = (-80, 80)
    link(sep.outputs["Blue"], mix_d.inputs["Fac"])
    link(mix_gr.outputs["Color"], mix_d.inputs[1])
    link(c_dirt, mix_d.inputs[2])

    mix_s = nodes.new("ShaderNodeMixRGB")
    mix_s.location = (120, 80)
    link(splat_tex.outputs["Alpha"], mix_s.inputs["Fac"])
    link(mix_d.outputs["Color"], mix_s.inputs[1])
    link(c_snow, mix_s.inputs[2])

    albedo_out = mix_s.outputs["Color"]

    # Subtle bump on rocks/soil
    b_noise = nodes.new("ShaderNodeTexNoise")
    b_noise.location = (-360, -280)
    b_noise.inputs["Scale"].default_value = 0.75
    b_noise.inputs["Detail"].default_value = 5.0
    link(tex_coord.outputs["Object"], b_noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-120, -280)
    bump.inputs["Strength"].default_value = 0.22 if model in ("cel", "toon_graphic") else 0.42
    bump.inputs["Distance"].default_value = 0.08
    link(b_noise.outputs["Fac"], bump.inputs["Height"])

    if model in ("pbr", "stylized_pbr"):
        pbr = nodes.new("ShaderNodeBsdfPrincipled")
        pbr.location = (640, 40)
        link(albedo_out, pbr.inputs["Base Color"])
        pbr.inputs["Roughness"].default_value = 0.85
        link(bump.outputs["Normal"], pbr.inputs["Normal"])
        link(pbr.outputs["BSDF"], out.inputs["Surface"])
    else:
        diffuse = nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.location = (140, -160)
        diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        link(bump.outputs["Normal"], diffuse.inputs["Normal"])

        s2rgb = nodes.new("ShaderNodeShaderToRGB")
        s2rgb.location = (320, -160)
        link(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (500, -160)
        ramp.color_ramp.interpolation = "CONSTANT" if model == "toon_graphic" else "EASE"
        ramp.color_ramp.elements[0].position = 0.16
        ramp.color_ramp.elements[0].color = (*shadow_tint, 1.0)
        ramp.color_ramp.elements[1].position = 0.52
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        if model != "toon_graphic":
            mid = ramp.color_ramp.elements.new(0.32)
            mid.color = (0.5 * shadow_tint[0] + 0.5, 0.5 * shadow_tint[1] + 0.5, 0.5 * shadow_tint[2] + 0.5, 1.0)
        link(s2rgb.outputs["Color"], ramp.inputs["Fac"])

        ao = nodes.new("ShaderNodeAmbientOcclusion")
        ao.location = (320, -360)
        ao.samples = 4 if quality == "preview" else 8
        ao.inputs["Distance"].default_value = 0.8
        ao_mix = nodes.new("ShaderNodeMixRGB")
        ao_mix.location = (700, -180)
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Fac"].default_value = ao_strength * 0.65
        link(ramp.outputs["Color"], ao_mix.inputs[1])
        link(ao.outputs["Color"], ao_mix.inputs[2])

        lit_mix = nodes.new("ShaderNodeMixRGB")
        lit_mix.location = (840, 20)
        lit_mix.blend_type = "MULTIPLY"
        lit_mix.inputs["Fac"].default_value = 1.0
        link(albedo_out, lit_mix.inputs[1])
        link(ao_mix.outputs["Color"], lit_mix.inputs[2])

        emit = nodes.new("ShaderNodeEmission")
        emit.location = (960, 20)
        link(lit_mix.outputs["Color"], emit.inputs["Color"])
        link(emit.outputs["Emission"], out.inputs["Surface"])

    mat["atelier_stylized"] = True
    mat["atelier_custom_surface_shader"] = True
    mat["atelier_shading_model"] = model
    mat["atelier_material_class"] = "stone"
    return mat
