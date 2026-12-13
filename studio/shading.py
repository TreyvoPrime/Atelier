"""Anime-inspired stylized environment shading and texture resolution."""
from pathlib import Path
import re

import bpy


IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".bmp", ".webp"}

ROLE_KEYWORDS = (
    ("foliage", ("leaf", "leaves", "vine", "bush", "grass", "clover", "fern", "pine", "moss")),
    ("flower", ("flower", "petal", "rose", "blossom")),
    ("wood", ("wood", "bark", "timber", "log", "plank", "furniture")),
    ("roof", ("tile", "roof", "slate", "shingle", "thatch")),
    ("stone", ("brick", "stone", "rock", "cobble", "ruin", "wall_stone")),
    ("plaster", ("plaster", "stucco", "light", "cream")),
    ("metal", ("metal", "iron", "steel", "bronze", "gold", "anvil")),
    ("cloth", ("cloth", "banner", "fabric", "awning", "tent", "wear")),
    ("glass", ("glass", "window")),
    ("road", ("road", "path", "dirt", "gravel")),
    ("ground", ("ground", "terrain", "soil", "meadow")),
)

ROLE_PROFILES = {
    "plaster": {"shadow_tint": (0.58, 0.56, 0.72), "mid_cut": 0.28, "lit_cut": 0.58, "ao": 0.42, "noise_scale": 6.0, "noise_amp": 0.06, "normal": 0.22, "rim": 0.04, "outline": False},
    "stone": {"shadow_tint": (0.48, 0.48, 0.64), "mid_cut": 0.25, "lit_cut": 0.55, "ao": 0.52, "noise_scale": 10.0, "noise_amp": 0.11, "normal": 0.38, "rim": 0.05, "outline": True},
    "wood": {"shadow_tint": (0.50, 0.44, 0.58), "mid_cut": 0.26, "lit_cut": 0.56, "ao": 0.45, "noise_scale": 14.0, "noise_amp": 0.09, "normal": 0.30, "rim": 0.06, "outline": True},
    "roof": {"shadow_tint": (0.46, 0.44, 0.62), "mid_cut": 0.24, "lit_cut": 0.54, "ao": 0.45, "noise_scale": 9.0, "noise_amp": 0.08, "normal": 0.32, "rim": 0.10, "outline": True},
    "foliage": {"shadow_tint": (0.46, 0.56, 0.64), "mid_cut": 0.18, "lit_cut": 0.48, "ao": 0.35, "noise_scale": 8.0, "noise_amp": 0.10, "normal": 0.15, "rim": 0.16, "outline": False},
    "flower": {"shadow_tint": (0.62, 0.54, 0.68), "mid_cut": 0.20, "lit_cut": 0.46, "ao": 0.25, "noise_scale": 6.0, "noise_amp": 0.05, "normal": 0.10, "rim": 0.18, "outline": False},
    "metal": {"shadow_tint": (0.42, 0.44, 0.58), "mid_cut": 0.22, "lit_cut": 0.52, "ao": 0.48, "noise_scale": 12.0, "noise_amp": 0.07, "normal": 0.30, "rim": 0.24, "outline": True},
    "cloth": {"shadow_tint": (0.52, 0.46, 0.64), "mid_cut": 0.24, "lit_cut": 0.54, "ao": 0.38, "noise_scale": 16.0, "noise_amp": 0.05, "normal": 0.18, "rim": 0.10, "outline": True},
    "glass": {"shadow_tint": (0.42, 0.50, 0.68), "mid_cut": 0.30, "lit_cut": 0.65, "ao": 0.20, "noise_scale": 4.0, "noise_amp": 0.02, "normal": 0.05, "rim": 0.28, "outline": False},
    "road": {"shadow_tint": (0.52, 0.50, 0.65), "mid_cut": 0.24, "lit_cut": 0.56, "ao": 0.42, "noise_scale": 5.5, "noise_amp": 0.12, "normal": 0.25, "rim": 0.02, "outline": False},
    "ground": {"shadow_tint": (0.48, 0.54, 0.64), "mid_cut": 0.22, "lit_cut": 0.52, "ao": 0.40, "noise_scale": 3.5, "noise_amp": 0.14, "normal": 0.20, "rim": 0.03, "outline": False},
    "prop": {"shadow_tint": (0.50, 0.48, 0.64), "mid_cut": 0.25, "lit_cut": 0.55, "ao": 0.44, "noise_scale": 10.0, "noise_amp": 0.06, "normal": 0.25, "rim": 0.08, "outline": True},
}


def build_texture_index(root, paths=None, include_inactive=False):
    """Index texture files under root, preferring standard Textures/ folders and excluding revoked Slavic packs."""
    root = Path(root).resolve()
    index = {}
    if not root.is_dir():
        return index
    candidates = []
    for path in (root.rglob("*") if paths is None else paths):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
            continue
        low = path.relative_to(root).as_posix().casefold()
        if not include_inactive and "slavic" in low:
            continue
        # Deprioritize engine-specific flipped normal folders unless no standard one exists.
        priority = 2 if ("godot" in low or "unreal" in low) else (0 if "textures" in low else 1)
        candidates.append((priority, path))
    candidates.sort(key=lambda item: (item[0], len(str(item[1])), str(item[1]).casefold(), str(item[1])))
    for _, path in candidates:
        index.setdefault(path.name.lower(), path)
    return index


def _clean_image_key(image):
    raw = bpy.path.abspath(image.filepath) if image.filepath else ""
    if raw:
        name = Path(raw.replace("\\", "/")).name
    else:
        name = re.sub(r"\.\d{3}$", "", image.name)
    return name.lower()


def relink_images(texture_index, extra_dirs=(), images=None):
    """Resolve missing Blender Image filepaths against texture_index and extra_dirs."""
    relinked = 0
    missing = []
    for img in (bpy.data.images if images is None else images):
        if img.packed_file is not None or img.source in {"GENERATED", "VIEWER"}:
            continue
        current = Path(bpy.path.abspath(img.filepath)) if img.filepath else None
        if current and current.is_file():
            continue
        key = _clean_image_key(img)
        target = None
        for folder in extra_dirs:
            candidate = Path(folder) / key
            if candidate.is_file():
                target = candidate
                break
        if target is None:
            target = texture_index.get(key)
        if target is not None:
            img.filepath = str(target)
            img.reload()
            relinked += 1
        else:
            missing.append(img.name)
    return {"relinked": relinked, "missing": missing}


def classify_role(name):
    """Infer semantic environment material role from material name."""
    low = name.lower()
    for role, keywords in ROLE_KEYWORDS:
        if any(word in low for word in keywords):
            return role
    return "prop"


def _find_image_input(socket):
    """Walk upstream through a socket to find the first TEX_IMAGE node."""
    if not socket or not socket.is_linked:
        return None
    node = socket.links[0].from_node
    if node.type == "TEX_IMAGE":
        return node
    for inp in node.inputs:
        if inp.is_linked:
            found = _find_image_input(inp)
            if found is not None:
                return found
    return None


def _has_authored_pbr_graph(nodes, pbr):
    """Detect whether Principled BSDF carries authored PBR maps or multi-node procedural shaders worth preserving."""
    if pbr is None:
        return False
    for sock_name in ("Normal", "Roughness", "Metallic", "Emission Color", "Bump"):
        inp = pbr.inputs.get(sock_name)
        if inp and inp.is_linked:
            return True
    base_inp = pbr.inputs.get("Base Color")
    if base_inp and base_inp.is_linked:
        src_node = base_inp.links[0].from_node
        # Preserve multi-node chains / Mix / ValToRGB / SeparateColor even on procedural materials
        if src_node.type not in ("TEX_IMAGE",):
            return True
    return len(nodes) > 4


def _preserve_pbr_enhance(mat, pbr, role, profile, quality="preview"):
    """Non-destructively inject subtle AO depth and calibrate specular/roughness while keeping all PBR maps intact."""
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new

    has_ao = any(n.type == "AMBIENT_OCCLUSION" for n in nodes)
    base_inp = pbr.inputs.get("Base Color")
    if base_inp is not None and not has_ao:
        ao = nodes.new("ShaderNodeAmbientOcclusion")
        ao.location = (-420, -240)
        ao.samples = 4 if quality == "preview" else 8
        ao.inputs["Distance"].default_value = 0.55

        ao_mix = nodes.new("ShaderNodeMix")
        ao_mix.data_type = "RGBA"
        ao_mix.blend_type = "MULTIPLY"
        ao_mix.location = (-180, 120)
        ao_mix.inputs["Factor"].default_value = min(0.38, float(profile.get("ao", 0.36)))
        if base_inp.is_linked:
            src_sock = base_inp.links[0].from_socket
            link(src_sock, ao_mix.inputs[6])
        else:
            ao_mix.inputs[6].default_value = tuple(base_inp.default_value)
        link(ao.outputs["Color"], ao_mix.inputs[7])
        link(ao_mix.outputs[2], base_inp)

    r_inp = pbr.inputs.get("Roughness")
    if r_inp is not None and role != "metal":
        if r_inp.is_linked:
            src_r = r_inp.links[0].from_socket
            if r_inp.links[0].from_node.type != "MAP_RANGE":
                rm = nodes.new("ShaderNodeMapRange")
                rm.clamp = True
                rm.inputs["To Min"].default_value = 0.38 if role in ("glass", "roof") else 0.52
                rm.inputs["To Max"].default_value = 0.94
                link(src_r, rm.inputs["Value"])
                link(rm.outputs["Result"], r_inp)
        else:
            min_r = 0.22 if role == "glass" else (0.48 if role == "wood" else 0.62)
            r_inp.default_value = max(min_r, float(r_inp.default_value))

    if "Specular IOR Level" in pbr.inputs and role not in ("metal", "glass"):
        pbr.inputs["Specular IOR Level"].default_value = min(0.38, float(pbr.inputs["Specular IOR Level"].default_value))

    mat["atelier_stylized"] = True
    mat["atelier_role"] = role
    mat["atelier_material_mode"] = "pbr_preserved"
    return mat


def stylize_material(mat, role=None, shadow_tint=None, quality="preview", force=False, preserve_pbr=True):
    """Non-destructively enhance authored PBR materials or convert bare diffuse surfaces to anime cel shaders."""
    if mat is None or (mat.get("atelier_stylized") and not force):
        return mat
    role = role or classify_role(mat.name)
    profile = ROLE_PROFILES.get(role, ROLE_PROFILES["prop"])
    tint = shadow_tint or profile["shadow_tint"]

    had_nodes = mat.use_nodes
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new

    pbr = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None) if had_nodes else None
    if preserve_pbr and not force and had_nodes and _has_authored_pbr_graph(nodes, pbr):
        return _preserve_pbr_enhance(mat, pbr, role, profile, quality=quality)

    base_color_val = tuple(mat.diffuse_color)
    base_tex_img = None
    normal_tex_img = None
    alpha_tex_img = None

    if pbr is not None:
        base_inp = pbr.inputs.get("Base Color")
        if base_inp:
            base_color_val = tuple(base_inp.default_value)
            base_tex_node = _find_image_input(base_inp)
            if base_tex_node and base_tex_node.image:
                base_tex_img = base_tex_node.image
        norm_inp = pbr.inputs.get("Normal")
        if norm_inp:
            norm_tex_node = _find_image_input(norm_inp)
            if norm_tex_node and norm_tex_node.image:
                normal_tex_img = norm_tex_node.image
        alpha_inp = pbr.inputs.get("Alpha")
        if alpha_inp:
            alpha_tex_node = _find_image_input(alpha_inp)
            if alpha_tex_node and alpha_tex_node.image:
                alpha_tex_img = alpha_tex_node.image

    # Rebuild clean anime cel node graph
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (900, 0)

    # 1. Albedo source (authored texture or procedural stylized grain)
    if base_tex_img is not None:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = base_tex_img
        tex.location = (-600, 260)
        albedo_socket = tex.outputs["Color"]
        alpha_socket = tex.outputs["Alpha"]
    else:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-950, 240)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-740, 240)
        noise.inputs["Scale"].default_value = profile["noise_scale"]
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.55
        link(tex_coord.outputs["Object"], noise.inputs["Vector"])

        amp = profile["noise_amp"]
        ramp_tex = nodes.new("ShaderNodeValToRGB")
        ramp_tex.location = (-520, 240)
        ramp_tex.color_ramp.elements[0].position = 0.30
        ramp_tex.color_ramp.elements[0].color = (
            max(0.0, base_color_val[0] * (1.0 - amp)),
            max(0.0, base_color_val[1] * (1.0 - amp)),
            max(0.0, base_color_val[2] * (1.0 - amp)),
            1.0,
        )
        ramp_tex.color_ramp.elements[1].position = 0.72
        ramp_tex.color_ramp.elements[1].color = (
            min(1.0, base_color_val[0] * (1.0 + amp * 0.7)),
            min(1.0, base_color_val[1] * (1.0 + amp * 0.7)),
            min(1.0, base_color_val[2] * (1.0 + amp * 0.7)),
            1.0,
        )
        link(noise.outputs["Fac"], ramp_tex.inputs["Fac"])
        albedo_socket = ramp_tex.outputs["Color"]
        alpha_socket = None

    # 2. Diffuse lighting -> ShaderToRGB -> Stylized multi-band cel ramp
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.location = (-450, -60)
    diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    if normal_tex_img is not None:
        norm_tex = nodes.new("ShaderNodeTexImage")
        norm_tex.image = normal_tex_img
        norm_tex.location = (-860, -140)
        if norm_tex.image:
            norm_tex.image.colorspace_settings.name = "Non-Color"
        norm_map = nodes.new("ShaderNodeNormalMap")
        norm_map.location = (-640, -140)
        norm_map.inputs["Strength"].default_value = profile["normal"]
        link(norm_tex.outputs["Color"], norm_map.inputs["Color"])
        link(norm_map.outputs["Normal"], diffuse.inputs["Normal"])

    s2rgb = nodes.new("ShaderNodeShaderToRGB")
    s2rgb.location = (-240, -60)
    link(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

    cel_ramp = nodes.new("ShaderNodeValToRGB")
    cel_ramp.location = (-20, -60)
    cel_ramp.color_ramp.interpolation = "EASE"
    el0 = cel_ramp.color_ramp.elements[0]
    el0.position = max(0.02, profile["mid_cut"] - 0.06)
    el0.color = (*tint, 1.0)
    el1 = cel_ramp.color_ramp.elements[1]
    el1.position = profile["lit_cut"]
    el1.color = (1.0, 1.0, 1.0, 1.0)
    mid = cel_ramp.color_ramp.elements.new(profile["mid_cut"] + 0.12)
    mid.color = (
        0.5 * tint[0] + 0.5,
        0.5 * tint[1] + 0.5,
        0.5 * tint[2] + 0.5,
        1.0,
    )
    link(s2rgb.outputs["Color"], cel_ramp.inputs["Fac"])

    # 3. Ambient Occlusion / Contact Shadow darkening
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-240, -280)
    ao.samples = 4 if quality == "preview" else 8
    ao.inputs["Distance"].default_value = 0.55

    ao_mix = nodes.new("ShaderNodeMixRGB")
    ao_mix.location = (220, -120)
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Fac"].default_value = profile["ao"]
    link(cel_ramp.outputs["Color"], ao_mix.inputs[1])
    link(ao.outputs["Color"], ao_mix.inputs[2])

    # 4. Multiply Albedo x Cel+AO Light
    lit_albedo = nodes.new("ShaderNodeMixRGB")
    lit_albedo.location = (420, 80)
    lit_albedo.blend_type = "MULTIPLY"
    lit_albedo.inputs["Fac"].default_value = 1.0
    link(albedo_socket, lit_albedo.inputs[1])
    link(ao_mix.outputs["Color"], lit_albedo.inputs[2])
    color_out = lit_albedo.outputs["Color"]

    # 5. Subtle rim highlight / selective grazing outline
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.location = (200, 300)
    lw.inputs["Blend"].default_value = 0.35

    if profile["rim"] > 0.0:
        rim_ramp = nodes.new("ShaderNodeValToRGB")
        rim_ramp.location = (420, 300)
        rim_ramp.color_ramp.interpolation = "EASE"
        rim_ramp.color_ramp.elements[0].position = 0.62
        rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        rim_ramp.color_ramp.elements[1].position = 0.92
        rim_val = profile["rim"]
        rim_ramp.color_ramp.elements[1].color = (rim_val, rim_val * 0.96, rim_val * 0.88, 1.0)
        link(lw.outputs["Facing"], rim_ramp.inputs["Fac"])

        rim_add = nodes.new("ShaderNodeMixRGB")
        rim_add.location = (620, 160)
        rim_add.blend_type = "ADD"
        rim_add.inputs["Fac"].default_value = 1.0
        link(color_out, rim_add.inputs[1])
        link(rim_ramp.outputs["Color"], rim_add.inputs[2])
        color_out = rim_add.outputs["Color"]

    if profile["outline"]:
        edge_ramp = nodes.new("ShaderNodeValToRGB")
        edge_ramp.location = (420, -320)
        edge_ramp.color_ramp.interpolation = "CONSTANT"
        edge_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
        edge_ramp.color_ramp.elements[1].position = 0.89
        edge_ramp.color_ramp.elements[1].color = (0.34, 0.30, 0.40, 1.0)
        link(lw.outputs["Facing"], edge_ramp.inputs["Fac"])

        edge_mul = nodes.new("ShaderNodeMixRGB")
        edge_mul.location = (660, 40)
        edge_mul.blend_type = "MULTIPLY"
        edge_mul.inputs["Fac"].default_value = 1.0
        link(color_out, edge_mul.inputs[1])
        link(edge_ramp.outputs["Color"], edge_mul.inputs[2])
        color_out = edge_mul.outputs["Color"]

    emission = nodes.new("ShaderNodeEmission")
    emission.location = (740, 40)
    link(color_out, emission.inputs["Color"])

    # 6. Alpha cutout for foliage / flowers / vines
    use_alpha = role in ("foliage", "flower") and (alpha_tex_img is not None or base_tex_img is not None)
    if use_alpha:
        if alpha_tex_img is not None and alpha_tex_img != base_tex_img:
            atex = nodes.new("ShaderNodeTexImage")
            atex.image = alpha_tex_img
            atex.location = (-600, 40)
            alpha_socket = atex.outputs["Alpha"]
        if alpha_socket is not None:
            clip = nodes.new("ShaderNodeMath")
            clip.operation = "GREATER_THAN"
            clip.location = (540, -180)
            clip.inputs[1].default_value = 0.42
            link(alpha_socket, clip.inputs[0])

            transp = nodes.new("ShaderNodeBsdfTransparent")
            transp.location = (740, -140)
            mix_sh = nodes.new("ShaderNodeMixShader")
            mix_sh.location = (840, -40)
            link(clip.outputs["Value"], mix_sh.inputs["Fac"])
            link(transp.outputs["BSDF"], mix_sh.inputs[1])
            link(emission.outputs["Emission"], mix_sh.inputs[2])
            link(mix_sh.outputs["Shader"], output.inputs["Surface"])
        else:
            link(emission.outputs["Emission"], output.inputs["Surface"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "CLIP"
        if hasattr(mat, "alpha_threshold"):
            mat.alpha_threshold = 0.42
    else:
        link(emission.outputs["Emission"], output.inputs["Surface"])

    mat["atelier_stylized"] = True
    mat["atelier_role"] = role
    return mat


def stylize_scene_materials(shadow_tint=None, quality="preview", skip_prefix=("hair-study",)):
    """Stylize all non-character environment materials in the current Blender data."""
    count = 0
    for mat in bpy.data.materials:
        if any(mat.name.startswith(prefix) for prefix in skip_prefix):
            continue
        if mat.get("atelier_skip_stylize"):
            continue
        stylize_material(mat, shadow_tint=shadow_tint, quality=quality)
        count += 1
    return count
