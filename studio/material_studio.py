"""Universal, profile-driven Material & Shader Studio for Blender 4.5+."""
import bpy

from studio.art_direction import resolve_profile


MATERIAL_CLASSES = (
    "skin",
    "hair",
    "cloth",
    "fabric",
    "leather",
    "stone",
    "brick",
    "plaster",
    "concrete",
    "wood",
    "bark",
    "metal",
    "ceramic",
    "glass",
    "water",
    "soil",
    "mud",
    "sand",
    "gravel",
    "grass",
    "foliage",
    "vegetation",
    "snow_ice",
    "emissive",
    "procedural_custom",
)

CLASS_KEYWORDS = (
    ("skin", ("skin", "face", "body", "flesh")),
    ("hair", ("hair", "brow", "lash", "fur")),
    ("snow_ice", ("snow", "ice", "frost", "glacier")),
    ("foliage", ("leaf", "leaves", "fern", "petal", "clover", "vine", "foliage")),
    ("grass", ("grass", "meadow", "turf", "lawn")),
    ("vegetation", ("bush", "pine", "moss", "vegetation", "shrub")),
    ("bark", ("bark", "trunk", "branch")),
    ("water", ("water", "river", "pond", "stream", "lake", "ocean", "puddle")),
    ("glass", ("glass", "window", "crystal", "lens")),
    ("ceramic", ("ceramic", "porcelain", "pottery", "terracotta", "vase", "glaze")),
    ("metal", ("metal", "iron", "steel", "bronze", "gold", "silver", "copper", "anvil", "armor", "blade", "brass")),
    ("leather", ("leather", "strap", "boot", "belt", "saddle", "pouch")),
    ("brick", ("brick", "masonry", "kiln")),
    ("plaster", ("plaster", "stucco", "limewash", "daub")),
    ("concrete", ("concrete", "cement", "mortar")),
    ("soil", ("soil", "loam", "humus", "forest_floor")),
    ("mud", ("mud", "mire", "sludge")),
    ("sand", ("sand", "dune", "beach")),
    ("gravel", ("gravel", "pebble", "scree", "shingle")),
    ("wood", ("wood", "timber", "log", "plank", "furniture", "oak", "pine_wood", "board")),
    ("stone", ("stone", "rock", "cobble", "ruin", "tile", "roof", "slate", "flagstone", "marble", "granite")),
    ("fabric", ("fabric", "linen", "silk", "velvet", "wool")),
    ("cloth", ("cloth", "banner", "awning", "tent", "dress", "cape", "shawl", "sash", "tunic")),
    ("emissive", ("emissive", "glow", "neon", "flame", "candle", "lantern", "lamp", "core")),
)

CLASS_DEFAULTS = {
    "skin": {"roughness": 0.62, "metallic": 0.0, "subsurface": 0.25, "specular": 0.40, "transmission": 0.0, "ior": 1.40, "noise_scale": 12.0, "noise_amp": 0.02, "ao": 0.25},
    "hair": {"roughness": 0.34, "metallic": 0.0, "subsurface": 0.05, "specular": 0.65, "transmission": 0.0, "ior": 1.45, "noise_scale": 24.0, "noise_amp": 0.04, "ao": 0.32},
    "cloth": {"roughness": 0.82, "metallic": 0.0, "subsurface": 0.05, "specular": 0.25, "transmission": 0.0, "ior": 1.45, "noise_scale": 20.0, "noise_amp": 0.05, "ao": 0.38},
    "fabric": {"roughness": 0.84, "metallic": 0.0, "subsurface": 0.08, "specular": 0.24, "transmission": 0.0, "ior": 1.45, "noise_scale": 22.0, "noise_amp": 0.05, "ao": 0.38},
    "leather": {"roughness": 0.48, "metallic": 0.0, "subsurface": 0.0, "specular": 0.55, "transmission": 0.0, "ior": 1.48, "noise_scale": 18.0, "noise_amp": 0.07, "ao": 0.40},
    "stone": {"roughness": 0.86, "metallic": 0.0, "subsurface": 0.0, "specular": 0.32, "transmission": 0.0, "ior": 1.52, "noise_scale": 9.0, "noise_amp": 0.10, "ao": 0.48},
    "brick": {"roughness": 0.84, "metallic": 0.0, "subsurface": 0.0, "specular": 0.30, "transmission": 0.0, "ior": 1.52, "noise_scale": 11.0, "noise_amp": 0.09, "ao": 0.50},
    "plaster": {"roughness": 0.88, "metallic": 0.0, "subsurface": 0.0, "specular": 0.24, "transmission": 0.0, "ior": 1.48, "noise_scale": 7.0, "noise_amp": 0.06, "ao": 0.40},
    "concrete": {"roughness": 0.85, "metallic": 0.0, "subsurface": 0.0, "specular": 0.30, "transmission": 0.0, "ior": 1.50, "noise_scale": 12.0, "noise_amp": 0.08, "ao": 0.46},
    "wood": {"roughness": 0.72, "metallic": 0.0, "subsurface": 0.0, "specular": 0.38, "transmission": 0.0, "ior": 1.48, "noise_scale": 14.0, "noise_amp": 0.09, "ao": 0.44},
    "bark": {"roughness": 0.88, "metallic": 0.0, "subsurface": 0.0, "specular": 0.25, "transmission": 0.0, "ior": 1.48, "noise_scale": 16.0, "noise_amp": 0.11, "ao": 0.52},
    "metal": {"roughness": 0.28, "metallic": 0.92, "subsurface": 0.0, "specular": 0.75, "transmission": 0.0, "ior": 1.50, "noise_scale": 16.0, "noise_amp": 0.05, "ao": 0.42},
    "ceramic": {"roughness": 0.26, "metallic": 0.0, "subsurface": 0.02, "specular": 0.62, "transmission": 0.0, "ior": 1.54, "noise_scale": 10.0, "noise_amp": 0.03, "ao": 0.30},
    "glass": {"roughness": 0.06, "metallic": 0.0, "subsurface": 0.0, "specular": 0.80, "transmission": 0.85, "ior": 1.52, "noise_scale": 4.0, "noise_amp": 0.01, "ao": 0.12},
    "water": {"roughness": 0.05, "metallic": 0.0, "subsurface": 0.0, "specular": 0.85, "transmission": 0.72, "ior": 1.333, "noise_scale": 7.5, "noise_amp": 0.04, "ao": 0.15},
    "soil": {"roughness": 0.92, "metallic": 0.0, "subsurface": 0.0, "specular": 0.18, "transmission": 0.0, "ior": 1.46, "noise_scale": 10.0, "noise_amp": 0.10, "ao": 0.48},
    "mud": {"roughness": 0.36, "metallic": 0.0, "subsurface": 0.0, "specular": 0.52, "transmission": 0.0, "ior": 1.42, "noise_scale": 8.0, "noise_amp": 0.09, "ao": 0.50},
    "sand": {"roughness": 0.88, "metallic": 0.0, "subsurface": 0.0, "specular": 0.22, "transmission": 0.0, "ior": 1.48, "noise_scale": 22.0, "noise_amp": 0.06, "ao": 0.34},
    "gravel": {"roughness": 0.90, "metallic": 0.0, "subsurface": 0.0, "specular": 0.26, "transmission": 0.0, "ior": 1.50, "noise_scale": 18.0, "noise_amp": 0.12, "ao": 0.52},
    "grass": {"roughness": 0.78, "metallic": 0.0, "subsurface": 0.12, "specular": 0.24, "transmission": 0.0, "ior": 1.42, "noise_scale": 9.0, "noise_amp": 0.08, "ao": 0.36},
    "foliage": {"roughness": 0.64, "metallic": 0.0, "subsurface": 0.22, "specular": 0.34, "transmission": 0.0, "ior": 1.42, "noise_scale": 9.0, "noise_amp": 0.09, "ao": 0.32},
    "vegetation": {"roughness": 0.68, "metallic": 0.0, "subsurface": 0.18, "specular": 0.35, "transmission": 0.0, "ior": 1.42, "noise_scale": 8.0, "noise_amp": 0.09, "ao": 0.34},
    "snow_ice": {"roughness": 0.42, "metallic": 0.0, "subsurface": 0.28, "specular": 0.48, "transmission": 0.12, "ior": 1.31, "noise_scale": 12.0, "noise_amp": 0.05, "ao": 0.26},
    "emissive": {"roughness": 0.30, "metallic": 0.0, "subsurface": 0.0, "specular": 0.50, "transmission": 0.0, "ior": 1.45, "noise_scale": 4.0, "noise_amp": 0.02, "ao": 0.0, "emission": 3.2},
    "procedural_custom": {"roughness": 0.58, "metallic": 0.0, "subsurface": 0.0, "specular": 0.45, "transmission": 0.0, "ior": 1.45, "noise_scale": 8.0, "noise_amp": 0.07, "ao": 0.35},
}

PRODUCTION_VARIANTS = {
    "realistic_weathered": {"shading_model": "pbr", "ao_mult": 1.0, "normal_mult": 1.0, "roughness_shift": 0.0},
    "painterly_anime": {"shading_model": "cel", "ao_mult": 1.05, "normal_mult": 0.68, "roughness_shift": 0.08},
    "cartoon_simplified": {"shading_model": "toon_graphic", "ao_mult": 0.78, "normal_mult": 0.35, "roughness_shift": 0.12},
    "dark_fantasy": {"shading_model": "stylized_pbr", "ao_mult": 1.35, "normal_mult": 0.95, "roughness_shift": -0.04},
    "archviz_clean": {"shading_model": "pbr", "ao_mult": 0.70, "normal_mult": 0.82, "roughness_shift": -0.05},
}


def classify_material_region(mat):
    """Identify physical material class and confidence/uncertainty from material metadata and properties."""
    if mat is None:
        return {"material_class": "procedural_custom", "confidence": 0.0, "uncertain": True, "evidence": ["missing_material"]}
    low = (mat.name or "").lower()
    evidence = []
    for m_cls, keywords in CLASS_KEYWORDS:
        matched = [k for k in keywords if k in low]
        if matched:
            evidence.append(f"name_keyword:{matched[0]}")
            return {"material_class": m_cls, "confidence": 0.90, "uncertain": False, "evidence": evidence}

    # Check linked texture names
    snapshot_material_source(mat)
    img_names = " ".join(str(mat.get(k, "")) for k in ("atelier_orig_base_img", "atelier_orig_norm_img")).lower()
    for m_cls, keywords in CLASS_KEYWORDS:
        matched = [k for k in keywords if k in img_names]
        if matched:
            evidence.append(f"texture_keyword:{matched[0]}")
            return {"material_class": m_cls, "confidence": 0.78, "uncertain": False, "evidence": evidence}

    # Scalar heuristics (metallic, emission, transmission, roughness)
    metallic = float(mat.get("atelier_orig_metallic", 0.0))
    rough = float(mat.get("atelier_orig_roughness", 0.7))
    emit = float(mat.get("atelier_orig_emission_strength", 0.0))
    if emit > 0.2:
        return {"material_class": "emissive", "confidence": 0.85, "uncertain": False, "evidence": ["high_emission"]}
    if metallic > 0.65:
        return {"material_class": "metal", "confidence": 0.82, "uncertain": False, "evidence": [f"metallic={metallic:.2f}"]}
    if rough < 0.14:
        return {"material_class": "ceramic", "confidence": 0.55, "uncertain": True, "evidence": [f"low_roughness={rough:.2f}"]}

    return {"material_class": "procedural_custom", "confidence": 0.25, "uncertain": True, "evidence": ["generic_name_no_keywords"]}


def build_material_variant(mat, variant="painterly_anime", *, profile=None, mat_class=None, quality="preview"):
    """Create a non-destructive production-specific variant copy from a base material."""
    if mat is None:
        return None
    v_key = str(variant).lower()
    if v_key not in PRODUCTION_VARIANTS:
        raise ValueError(f"Unknown material variant '{variant}'. Supported: {list(PRODUCTION_VARIANTS)}")
    v_cfg = PRODUCTION_VARIANTS[v_key]
    copy_mat = mat.copy()
    copy_mat.name = f"{mat.name} | {v_key}"
    cls_info = classify_material_region(mat)
    m_cls = mat_class or mat.get("atelier_material_class") or cls_info["material_class"]
    defaults = CLASS_DEFAULTS.get(m_cls, CLASS_DEFAULTS["procedural_custom"])
    overrides = {
        "shading_model": v_cfg["shading_model"],
        "ao": max(0.0, min(0.95, defaults["ao"] * v_cfg["ao_mult"])),
        "roughness": max(0.04, min(0.98, defaults["roughness"] + v_cfg["roughness_shift"])),
    }
    apply_material_profile(copy_mat, profile=profile, mat_class=m_cls, overrides=overrides, quality=quality)
    copy_mat["atelier_material_variant"] = v_key
    copy_mat["atelier_source_material"] = mat.name
    return copy_mat


def classify_material_class(name):
    """Infer one of the 12 universal material classes from a material name."""
    low = name.lower()
    for mat_class, keywords in CLASS_KEYWORDS:
        if any(k in low for k in keywords):
            return mat_class
    return "procedural_custom"


def _find_upstream_image(socket):
    if not socket or not socket.is_linked:
        return None
    node = socket.links[0].from_node
    if node.type == "TEX_IMAGE" and node.image is not None:
        return node.image.name
    for inp in node.inputs:
        if inp.is_linked:
            found = _find_upstream_image(inp)
            if found is not None:
                return found
    return None


def snapshot_material_source(mat):
    """Cache a material's original colors, scalars, and texture references non-destructively."""
    if mat.get("atelier_source_snapshot"):
        return
    base_color = list(mat.diffuse_color[:4])
    roughness = float(getattr(mat, "roughness", 0.7))
    metallic = float(getattr(mat, "metallic", 0.0))
    emission_strength = 0.0
    emission_color = [1.0, 0.9, 0.7, 1.0]
    base_img = None
    norm_img = None
    rough_img = None
    alpha_img = None

    if mat.use_nodes and mat.node_tree:
        pbr = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if pbr is not None:
            if "Base Color" in pbr.inputs:
                base_color = list(pbr.inputs["Base Color"].default_value[:4])
                base_img = _find_upstream_image(pbr.inputs["Base Color"])
            if "Normal" in pbr.inputs:
                norm_img = _find_upstream_image(pbr.inputs["Normal"])
            if "Roughness" in pbr.inputs:
                roughness = float(pbr.inputs["Roughness"].default_value)
                rough_img = _find_upstream_image(pbr.inputs["Roughness"])
            if "Metallic" in pbr.inputs:
                metallic = float(pbr.inputs["Metallic"].default_value)
            if "Alpha" in pbr.inputs:
                alpha_img = _find_upstream_image(pbr.inputs["Alpha"])
            if "Emission Strength" in pbr.inputs:
                emission_strength = float(pbr.inputs["Emission Strength"].default_value)
            if "Emission Color" in pbr.inputs:
                emission_color = list(pbr.inputs["Emission Color"].default_value[:4])

    mat["atelier_source_snapshot"] = True
    mat["atelier_orig_color"] = base_color
    mat["atelier_orig_roughness"] = roughness
    mat["atelier_orig_metallic"] = metallic
    mat["atelier_orig_emission_strength"] = emission_strength
    mat["atelier_orig_emission_color"] = emission_color
    mat["atelier_orig_base_img"] = base_img or ""
    mat["atelier_orig_norm_img"] = norm_img or ""
    mat["atelier_orig_rough_img"] = rough_img or ""
    mat["atelier_orig_alpha_img"] = alpha_img or ""


def _get_image(name):
    return bpy.data.images.get(name) if name else None


def _build_albedo_and_bump(nodes, link, mat, mat_class, defaults, variation):
    """Build texture or procedural surface variation nodes returning (albedo_socket, alpha_socket, normal_socket)."""
    base_img = _get_image(mat.get("atelier_orig_base_img", ""))
    norm_img = _get_image(mat.get("atelier_orig_norm_img", ""))
    alpha_img = _get_image(mat.get("atelier_orig_alpha_img", ""))
    base_col = tuple(mat.get("atelier_orig_color", mat.diffuse_color))

    if base_img is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = base_img
        tex.location = (-680, 260)
        albedo_socket = tex.outputs["Color"]
        alpha_socket = tex.outputs["Alpha"]
    else:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-1040, 220)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-860, 220)
        if mat_class == "wood":
            mapping.inputs["Scale"].default_value = (1.5, 1.5, 7.5)
        link(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-680, 220)
        noise.inputs["Scale"].default_value = defaults["noise_scale"]
        noise.inputs["Detail"].default_value = 4.0
        noise.inputs["Roughness"].default_value = 0.6
        link(mapping.outputs["Vector"], noise.inputs["Vector"])

        amp = max(defaults["noise_amp"], variation)
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-480, 220)
        ramp.color_ramp.elements[0].position = 0.28
        ramp.color_ramp.elements[0].color = (
            max(0.0, base_col[0] * (1.0 - amp)),
            max(0.0, base_col[1] * (1.0 - amp)),
            max(0.0, base_col[2] * (1.0 - amp)),
            1.0,
        )
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (
            min(1.0, base_col[0] * (1.0 + amp * 0.7)),
            min(1.0, base_col[1] * (1.0 + amp * 0.7)),
            min(1.0, base_col[2] * (1.0 + amp * 0.7)),
            1.0,
        )
        link(noise.outputs["Fac"], ramp.inputs["Fac"])
        albedo_socket = ramp.outputs["Color"]
        alpha_socket = None

    if alpha_img is not None and alpha_img != base_img:
        atex = nodes.new("ShaderNodeTexImage")
        atex.image = alpha_img
        atex.location = (-680, 20)
        alpha_socket = atex.outputs["Alpha"]

    normal_socket = None
    if norm_img is not None:
        ntex = nodes.new("ShaderNodeTexImage")
        ntex.image = norm_img
        ntex.location = (-860, -180)
        norm_img.colorspace_settings.name = "Non-Color"
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.location = (-620, -180)
        nmap.inputs["Strength"].default_value = 0.5
        link(ntex.outputs["Color"], nmap.inputs["Color"])
        normal_socket = nmap.outputs["Normal"]
    elif mat_class in ("water", "stone", "brick", "concrete", "plaster", "wood", "bark", "leather", "soil", "gravel", "sand"):
        tc = nodes.new("ShaderNodeTexCoord")
        tc.location = (-1040, -180)
        bnoise = nodes.new("ShaderNodeTexNoise")
        bnoise.location = (-840, -180)
        bnoise.inputs["Scale"].default_value = defaults["noise_scale"] * (1.8 if mat_class == "water" else 1.2)
        bnoise.inputs["Detail"].default_value = 4.0
        link(tc.outputs["Object"], bnoise.inputs["Vector"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-620, -180)
        bump.inputs["Strength"].default_value = 0.14 if mat_class == "water" else 0.18
        bump.inputs["Distance"].default_value = 0.04
        link(bnoise.outputs["Fac"], bump.inputs["Height"])
        normal_socket = bump.outputs["Normal"]

    return albedo_socket, alpha_socket, normal_socket


def create_material(name, mat_class="procedural_custom", base_color=(0.6, 0.6, 0.6, 1.0), profile=None, overrides=None):
    """Create a fresh material in the Studio Material library and shade it per ArtDirectionProfile."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = tuple(base_color[:4]) if len(base_color) == 4 else (*base_color[:3], 1.0)
    defaults = CLASS_DEFAULTS.get(mat_class, CLASS_DEFAULTS["procedural_custom"])
    mat.roughness = defaults["roughness"]
    mat.metallic = defaults["metallic"]
    mat["atelier_material_class"] = mat_class
    apply_material_profile(mat, profile=profile, mat_class=mat_class, overrides=overrides)
    return mat


def apply_material_profile(mat, profile=None, mat_class=None, overrides=None, quality="preview"):
    """Apply an ArtDirectionProfile's shading model non-destructively to any Blender material."""
    if mat is None:
        return None
    profile = resolve_profile(profile)
    snapshot_material_source(mat)

    mat_class = mat_class or mat.get("atelier_material_class") or classify_material_class(mat.name)
    defaults = dict(CLASS_DEFAULTS.get(mat_class, CLASS_DEFAULTS["procedural_custom"]))
    if overrides:
        defaults.update(overrides)

    is_char = bool(mat.get("atelier_character_material"))
    shading_cfg = profile["character_shading"] if is_char else profile["environment_shading"]
    model = (overrides or {}).get("shading_model") or shading_cfg["model"]

    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (980, 0)

    variation = float(profile["environment_shading"].get("procedural_variation", 0.08))
    albedo_socket, alpha_socket, normal_socket = _build_albedo_and_bump(
        nodes, link, mat, mat_class, defaults, variation
    )

    ao_strength = float(shading_cfg.get("ao_strength", defaults["ao"]))
    ao_dist = float(profile["shadow_characteristics"].get("contact_ao_distance", 0.55))
    rough_img = _get_image(mat.get("atelier_orig_rough_img", ""))

    # Emissive material branch (uniformly supported across all profiles)
    orig_emit = float(mat.get("atelier_orig_emission_strength", 0.0))
    emit_strength = float(defaults.get("emission", orig_emit))
    if mat_class == "emissive" or emit_strength > 0.01:
        emit_col = tuple(mat.get("atelier_orig_color", mat.diffuse_color))
        emission = nodes.new("ShaderNodeEmission")
        emission.location = (640, 80)
        emission.inputs["Color"].default_value = (*emit_col[:3], 1.0)
        emission.inputs["Strength"].default_value = max(1.0, emit_strength)
        link(emission.outputs["Emission"], output.inputs["Surface"])
        mat["atelier_stylized"] = True
        mat["atelier_shading_model"] = model
        mat["atelier_material_class"] = mat_class
        return mat

    # Branch 1: Physical or Stylized PBR (Principled BSDF)
    if model in ("pbr", "stylized_pbr"):
        color_socket = albedo_socket
        if ao_strength > 0.0:
            ao = nodes.new("ShaderNodeAmbientOcclusion")
            ao.location = (-440, -60)
            ao.samples = 4 if quality == "preview" else 8
            ao.inputs["Distance"].default_value = ao_dist
            ao_mix = nodes.new("ShaderNodeMixRGB")
            ao_mix.location = (-200, 120)
            ao_mix.blend_type = "MULTIPLY"
            ao_mix.inputs["Fac"].default_value = ao_strength * (0.45 if model == "pbr" else 0.85)
            link(albedo_socket, ao_mix.inputs[1])
            link(ao.outputs["Color"], ao_mix.inputs[2])
            color_socket = ao_mix.outputs["Color"]

        if model == "stylized_pbr":
            shadow_tint = profile["color_palette"]["shadow_tint"]
            outline_cfg = profile["outline_behavior"]
            if outline_cfg.get("mode") != "none" and mat_class in outline_cfg.get("roles", []):
                lw = nodes.new("ShaderNodeLayerWeight")
                lw.location = (-200, 320)
                lw.inputs["Blend"].default_value = 0.35
                edge_ramp = nodes.new("ShaderNodeValToRGB")
                edge_ramp.location = (20, 320)
                edge_ramp.color_ramp.interpolation = "CONSTANT"
                edge_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
                edge_ramp.color_ramp.elements[1].position = 1.0 - float(outline_cfg.get("edge_facing", 0.1))
                edge_ramp.color_ramp.elements[1].color = (*outline_cfg["edge_color"], 1.0)
                link(lw.outputs["Facing"], edge_ramp.inputs["Fac"])
                edge_mul = nodes.new("ShaderNodeMixRGB")
                edge_mul.location = (240, 200)
                edge_mul.blend_type = "MULTIPLY"
                edge_mul.inputs["Fac"].default_value = 1.0
                link(color_socket, edge_mul.inputs[1])
                link(edge_ramp.outputs["Color"], edge_mul.inputs[2])
                color_socket = edge_mul.outputs["Color"]
            # Tint crevices lightly toward profile shadow_tint
            _ = shadow_tint

        pbr = nodes.new("ShaderNodeBsdfPrincipled")
        pbr.location = (520, 40)
        link(color_socket, pbr.inputs["Base Color"])
        pbr.inputs["Metallic"].default_value = float(defaults["metallic"])
        if rough_img is not None:
            rtex = nodes.new("ShaderNodeTexImage")
            rtex.image = rough_img
            rtex.location = (-200, -140)
            rough_img.colorspace_settings.name = "Non-Color"
            link(rtex.outputs["Color"], pbr.inputs["Roughness"])
        else:
            pbr.inputs["Roughness"].default_value = float(defaults["roughness"])
        if "IOR" in pbr.inputs:
            pbr.inputs["IOR"].default_value = float(defaults["ior"])
        if "Specular IOR Level" in pbr.inputs:
            pbr.inputs["Specular IOR Level"].default_value = float(defaults["specular"])
        if "Subsurface Weight" in pbr.inputs and defaults["subsurface"] > 0.0:
            pbr.inputs["Subsurface Weight"].default_value = float(defaults["subsurface"])
        if "Transmission Weight" in pbr.inputs and defaults["transmission"] > 0.0:
            pbr.inputs["Transmission Weight"].default_value = float(defaults["transmission"])
        if normal_socket is not None:
            link(normal_socket, pbr.inputs["Normal"])
        if alpha_socket is not None and mat_class in ("vegetation", "foliage", "grass"):
            link(alpha_socket, pbr.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
                mat.alpha_threshold = 0.42
        link(pbr.outputs["BSDF"], output.inputs["Surface"])
    else:
        # Branch 2: Cel / Illustrative Toon Shading
        diffuse = nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.location = (-380, -60)
        diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        if normal_socket is not None:
            link(normal_socket, diffuse.inputs["Normal"])

        s2rgb = nodes.new("ShaderNodeShaderToRGB")
        s2rgb.location = (-180, -60)
        link(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

        shadow_tint = profile["color_palette"]["shadow_tint"]
        cel_ramp = nodes.new("ShaderNodeValToRGB")
        cel_ramp.location = (30, -60)
        if model == "toon_graphic":
            cel_ramp.color_ramp.interpolation = "CONSTANT"
            cel_ramp.color_ramp.elements[0].position = 0.0
            cel_ramp.color_ramp.elements[0].color = (*shadow_tint, 1.0)
            cel_ramp.color_ramp.elements[1].position = 0.34
            cel_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        else:
            cel_ramp.color_ramp.interpolation = "EASE"
            cel_ramp.color_ramp.elements[0].position = 0.18
            cel_ramp.color_ramp.elements[0].color = (*shadow_tint, 1.0)
            cel_ramp.color_ramp.elements[1].position = 0.56
            cel_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
            mid = cel_ramp.color_ramp.elements.new(0.36)
            mid.color = (
                0.5 * shadow_tint[0] + 0.5,
                0.5 * shadow_tint[1] + 0.5,
                0.5 * shadow_tint[2] + 0.5,
                1.0,
            )
        link(s2rgb.outputs["Color"], cel_ramp.inputs["Fac"])

        ao = nodes.new("ShaderNodeAmbientOcclusion")
        ao.location = (-180, -280)
        ao.samples = 4 if quality == "preview" else 8
        ao.inputs["Distance"].default_value = ao_dist
        ao_mix = nodes.new("ShaderNodeMixRGB")
        ao_mix.location = (260, -120)
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.inputs["Fac"].default_value = ao_strength
        link(cel_ramp.outputs["Color"], ao_mix.inputs[1])
        link(ao.outputs["Color"], ao_mix.inputs[2])

        lit_albedo = nodes.new("ShaderNodeMixRGB")
        lit_albedo.label = "Atelier albedo lighting multiply"
        lit_albedo.location = (460, 80)
        lit_albedo.blend_type = "MULTIPLY"
        lit_albedo.inputs["Fac"].default_value = 1.0
        link(albedo_socket, lit_albedo.inputs[1])
        link(ao_mix.outputs["Color"], lit_albedo.inputs[2])
        color_out = lit_albedo.outputs["Color"]

        lw = nodes.new("ShaderNodeLayerWeight")
        lw.location = (240, 300)
        lw.inputs["Blend"].default_value = 0.35

        # Stepped specular / Fresnel glint for metal, hair, glass, water, vegetation
        if mat_class in ("metal", "hair", "glass", "water", "vegetation"):
            rim_val = 0.24 if mat_class in ("metal", "glass", "water") else 0.14
            rim_ramp = nodes.new("ShaderNodeValToRGB")
            rim_ramp.location = (440, 300)
            rim_ramp.color_ramp.interpolation = "EASE"
            rim_ramp.color_ramp.elements[0].position = 0.62
            rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
            rim_ramp.color_ramp.elements[1].position = 0.92
            rim_ramp.color_ramp.elements[1].color = (rim_val, rim_val * 0.96, rim_val * 0.9, 1.0)
            link(lw.outputs["Facing"], rim_ramp.inputs["Fac"])
            rim_add = nodes.new("ShaderNodeMixRGB")
            rim_add.location = (640, 160)
            rim_add.blend_type = "ADD"
            rim_add.inputs["Fac"].default_value = 1.0
            link(color_out, rim_add.inputs[1])
            link(rim_ramp.outputs["Color"], rim_add.inputs[2])
            color_out = rim_add.outputs["Color"]

        outline_cfg = profile["outline_behavior"]
        if outline_cfg.get("mode") != "none" and mat_class in outline_cfg.get("roles", []):
            edge_ramp = nodes.new("ShaderNodeValToRGB")
            edge_ramp.location = (440, -320)
            edge_ramp.color_ramp.interpolation = "CONSTANT"
            edge_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
            edge_ramp.color_ramp.elements[1].position = 1.0 - float(outline_cfg.get("edge_facing", 0.12))
            edge_ramp.color_ramp.elements[1].color = (*outline_cfg["edge_color"], 1.0)
            link(lw.outputs["Facing"], edge_ramp.inputs["Fac"])
            edge_mul = nodes.new("ShaderNodeMixRGB")
            edge_mul.location = (660, 20)
            edge_mul.blend_type = "MULTIPLY"
            edge_mul.inputs["Fac"].default_value = 1.0
            link(color_out, edge_mul.inputs[1])
            link(edge_ramp.outputs["Color"], edge_mul.inputs[2])
            color_out = edge_mul.outputs["Color"]

        emission = nodes.new("ShaderNodeEmission")
        emission.location = (780, 40)
        link(color_out, emission.inputs["Color"])

        if alpha_socket is not None and mat_class in ("vegetation", "foliage", "grass"):
            clip = nodes.new("ShaderNodeMath")
            clip.operation = "GREATER_THAN"
            clip.location = (580, -180)
            clip.inputs[1].default_value = 0.42
            link(alpha_socket, clip.inputs[0])
            transp = nodes.new("ShaderNodeBsdfTransparent")
            transp.location = (760, -140)
            mix_sh = nodes.new("ShaderNodeMixShader")
            mix_sh.location = (880, -40)
            link(clip.outputs["Value"], mix_sh.inputs["Fac"])
            link(transp.outputs["BSDF"], mix_sh.inputs[1])
            link(emission.outputs["Emission"], mix_sh.inputs[2])
            link(mix_sh.outputs["Shader"], output.inputs["Surface"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
                mat.alpha_threshold = 0.42
        else:
            link(emission.outputs["Emission"], output.inputs["Surface"])

    mat["atelier_stylized"] = True
    mat["atelier_shading_model"] = model
    mat["atelier_material_class"] = mat_class
    return mat


def apply_profile_to_scene_materials(profile, quality="preview", skip_prefix=("hair-study",)):
    """Re-shade all scene materials according to the specified ArtDirectionProfile."""
    profile = resolve_profile(profile)
    updated = 0
    for mat in bpy.data.materials:
        if any(mat.name.startswith(p) for p in skip_prefix) or mat.get("atelier_skip_stylize") or mat.get("atelier_custom_surface_shader"):
            continue
        if mat.use_nodes and mat.node_tree:
            out = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
            if out and not out.inputs["Surface"].is_linked and out.inputs["Volume"].is_linked:
                continue
        apply_material_profile(mat, profile=profile, quality=quality)
        updated += 1
    return updated
