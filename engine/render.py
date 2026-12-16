import bpy

from cinematography.frame import frame
from geometry.character import import_character
from lighting.studio import illuminate
from materials.cel import shade
from engine.plate import composite


def build(asset, manifest, style, variant, camera, light, quality, lens):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = quality["size"]
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = quality["samples"]
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = style["view"]
    scene.view_settings.exposure = light["exposure"]
    scene.view_settings.gamma = style["gamma"]
    height, bottom, anchor, roles = import_character(asset, manifest)
    for mat, role in roles.items():
        shade(mat, role, style, variant, light, anchor, height, manifest["front_degrees"])
    frame(scene, camera, manifest["front_degrees"], lens, height, bottom, anchor)
    illuminate(scene, light, manifest["front_degrees"])
    return scene


def configure_exr_passes(scene, exr_dir):
    """Enable Depth, Mist, Normal, Vector, Albedo, Emit & Cryptomatte into a MultiLayer EXR OutputFile node."""
    vl = scene.view_layers[0]
    vl.use_pass_z = True
    vl.use_pass_mist = True
    vl.use_pass_normal = True
    vl.use_pass_vector = True
    vl.use_pass_diffuse_color = True
    vl.use_pass_emit = True
    vl.use_pass_cryptomatte_material = True
    vl.use_pass_cryptomatte_object = True
    vl.pass_cryptomatte_depth = 6

    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    link = tree.links.new
    rl = next((n for n in nodes if n.type == "R_LAYERS"), None) or nodes.new("CompositorNodeRLayers")
    comp = next((n for n in nodes if n.type == "COMPOSITE"), None) or nodes.new("CompositorNodeComposite")
    if not comp.inputs["Image"].is_linked:
        link(rl.outputs["Image"], comp.inputs["Image"])

    out_node = nodes.get("AtelierEXROutput") or nodes.new("CompositorNodeOutputFile")
    out_node.name = "AtelierEXROutput"
    out_node.base_path = str(exr_dir)
    out_node.format.file_format = "OPEN_EXR_MULTILAYER"
    out_node.format.color_depth = "16"
    out_node.format.exr_codec = "DWAA"
    out_node.file_slots.clear()

    pass_map = [
        ("Image", "Combined"),
        ("Depth", "Depth"),
        ("Mist", "Mist"),
        ("Normal", "Normal"),
        ("Vector", "Vector"),
        ("DiffCol", "Albedo"),
        ("Emit", "Emit"),
        ("CryptoMaterial00", "CryptoMaterial00"),
        ("CryptoObject00", "CryptoObject00"),
    ]
    for sock_name, slot_name in pass_map:
        if sock_name in rl.outputs:
            out_node.file_slots.new(slot_name)
            link(rl.outputs[sock_name], out_node.inputs[slot_name])
    return out_node


def render(path, asset, manifest, style, variant, camera, light, light_name, quality, lens, *, exr_dir=None):
    scene = build(asset, manifest, style, variant, camera, light, quality, lens)
    write_frame(scene, path, light, light_name, exr_dir=exr_dir)


def write_frame(scene, path, light, light_name, contacts=(), exr_dir=None):
    if exr_dir is not None:
        configure_exr_passes(scene, exr_dir)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    composite(path, light, light_name, contacts)
