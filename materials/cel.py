from math import radians

from mathutils import Matrix, Vector

from engine.spec import thresholds


def shade(mat, role, style, variant, light, anchor, height, yaw, integration=None):
    """Keep the imported glTF base-color and alpha networks including UV transforms."""
    mat.use_nodes = True
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    pbr = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if pbr is None:
        raise ValueError(f"Material {mat.name} needs a Principled base-color/alpha source for cel conversion")
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    def transfer(source, target):
        if source.is_linked:
            link(source.links[0].from_socket, target)
        else:
            target.default_value = source.default_value

    def multiply(a, b):
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        link(a, mix.inputs[1])
        link(b, mix.inputs[2])
        return mix.outputs[0]

    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (1, 1, 1, 1)
    rgb = nodes.new("ShaderNodeShaderToRGB")
    link(diffuse.outputs[0], rgb.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    illumination = rgb.outputs[0]
    if role == "face" and not integration:
        # A broad light plane suppresses distracting nose and lash cast shadows.
        position = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
        relative = nodes.new("ShaderNodeVectorMath")
        relative.operation = "SUBTRACT"
        link(position, relative.inputs[0])
        relative.inputs[1].default_value = anchor
        plane = nodes.new("ShaderNodeVectorMath")
        plane.operation = "DOT_PRODUCT"
        link(relative.outputs[0], plane.inputs[0])
        key = Matrix.Rotation(radians(yaw), 3, "Z") @ Vector(light["direction"])
        key.z = 0
        plane.inputs[1].default_value = key.normalized()
        level = nodes.new("ShaderNodeMath")
        level.operation = "MULTIPLY_ADD"
        link(plane.outputs["Value"], level.inputs[0])
        level.inputs[1].default_value = 1 / (height * style["face_light_extent"])
        level.inputs[2].default_value = style["face_light_bias"]
        mix = nodes.new("ShaderNodeMixRGB")
        mix.inputs[0].default_value = style["face_mesh_shading"]
        link(level.outputs[0], mix.inputs[1])
        link(illumination, mix.inputs[2])
        illumination = mix.outputs[0]
    link(illumination, ramp.inputs[0])
    stops = ramp.color_ramp
    stops.interpolation = "CONSTANT"
    stops.elements.remove(stops.elements[1])
    cuts = thresholds(style, variant)
    skin = role in ("face", "skin")
    colors = [style["skin_shadow"] if skin else style["shadow"]]
    if len(cuts) == 2:
        colors.append(style["skin_midtone"] if skin else style["midtone"])
    colors.append(style["lit"])
    for i, (position, color) in enumerate(zip([0] + cuts, colors)):
        factor = style["skin_threshold_scale"] if skin else 1
        stop = stops.elements.new(position * factor) if i else stops.elements[0]
        floor = style["eye_light_floor"] if role in ("eye", "ink") else 0
        stop.color = (*[max(floor, c) * t for c, t in zip(color, light["tint"])], 1)
    softness = style.get("cloth_band_softness", 0) if role == "cloth" else 0
    if softness:
        stops.interpolation = "EASE"
        for index, cut in enumerate(cuts):
            stop = stops.elements.new(cut - softness)
            stop.color = (*[c * t for c, t in zip(colors[index], light["tint"])], 1)
    base = nodes.new("ShaderNodeMixRGB")
    base.blend_type = "MULTIPLY"
    base.inputs[0].default_value = 1
    transfer(pbr.inputs["Base Color"], base.inputs[1])
    link(ramp.outputs[0], base.inputs[2])
    color = base.outputs[0]
    facing = nodes.new("ShaderNodeLayerWeight").outputs["Facing"]
    if role == "hair":
        glint = nodes.new("ShaderNodeMath")
        glint.operation = "GREATER_THAN"
        gloss_lobe = nodes.new("ShaderNodeBsdfGlossy")
        gloss_lobe.inputs["Roughness"].default_value = style["hair_roughness"]
        reflected = nodes.new("ShaderNodeShaderToRGB")
        link(gloss_lobe.outputs[0], reflected.inputs[0])
        link(reflected.outputs[0], glint.inputs[0])
        glint.inputs[1].default_value = style["hair_glint_threshold"]
        gloss = nodes.new("ShaderNodeMixRGB")
        gloss.blend_type = "SCREEN"
        link(glint.outputs[0], gloss.inputs[0])
        link(color, gloss.inputs[1])
        gloss.inputs[2].default_value = (*style["hair_glint"], 1)
        color = gloss.outputs[0]
    if not integration and role in style["outline_roles"]:
        edge = nodes.new("ShaderNodeValToRGB")
        edge.color_ramp.interpolation = "CONSTANT"
        edge.color_ramp.elements[0].color = (1, 1, 1, 1)
        edge.color_ramp.elements[1].position = 1 - style["edge_facing"]
        edge.color_ramp.elements[1].color = (*style["edge_color"], 1)
        link(facing, edge.inputs[0])
        color = multiply(color, edge.outputs[0])
    if integration:
        # Preserve cel bands while receiving the live light color and cast shadows.
        response = nodes.new("ShaderNodeMixRGB")
        response.inputs[0].default_value = .78
        response.inputs[1].default_value = (1, 1, 1, 1)
        link(illumination, response.inputs[2])
        color = multiply(color, response.outputs[0])
        ao = nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = min(.24, height * .09)
        ao.samples = 4
        contact = nodes.new("ShaderNodeMixRGB")
        contact.inputs[0].default_value = integration["ambient_occlusion"]
        contact.inputs[1].default_value = (1, 1, 1, 1)
        link(ao.outputs["Color"], contact.inputs[2])
        color = multiply(color, contact.outputs[0])
    emission = nodes.new("ShaderNodeEmission")
    link(color, emission.inputs[0])
    alpha = nodes.new("ShaderNodeMixShader")
    transfer(pbr.inputs["Alpha"], alpha.inputs[0])
    link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], alpha.inputs[1])
    surface = emission.outputs[0]
    if integration:
        # The original BSDF retains texture, normal and roughness connections.
        # Its Fresnel highlights follow lights and environment reflections.
        blend = nodes.new("ShaderNodeMixShader")
        blend.label = "Scene reflections and indirect light"
        blend.inputs[0].default_value = integration["physical_mix"]
        link(surface, blend.inputs[1])
        link(pbr.outputs[0], blend.inputs[2])
        surface = blend.outputs[0]
        specular = pbr.inputs["Specular IOR Level"]
        if not specular.is_linked:
            specular.default_value = integration["edge_reflection"]
        if role in ("hair", "cloth"):
            coat = pbr.inputs["Coat Weight"]
            if not coat.is_linked:
                coat.default_value = integration["wet"] * .45
                for frame, wet in integration.get("wet_keys", []):
                    coat.default_value = wet * .45
                    coat.keyframe_insert("default_value", frame=frame)
        mat["atelier_character_material"] = role
        mat["atelier_integrated"] = True
    link(surface, alpha.inputs[2])
    link(alpha.outputs[0], output.inputs["Surface"])
