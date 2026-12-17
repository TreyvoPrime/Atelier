import os

import bpy

from cinematography.frame import frame
from geometry.character import import_character
from lighting.studio import illuminate
from materials.cel import shade
from engine.plate import composite

_COLOR_PASS_MAP = (
    ("Image", "Combined"),
    ("Mist", "Mist"),
    ("DiffCol", "Albedo"),
    ("Emit", "Emit"),
)

_DATA_PASS_MAP = (
    ("Depth", "Depth"),
    ("Normal", "Normal"),
    ("Vector", "Vector"),
    ("CryptoMaterial00", "CryptoMaterial00"),
    ("CryptoObject00", "CryptoObject00"),
)

_LOSSLESS_EXR_CODECS = frozenset({"ZIP", "ZIPS", "PIZ", "RLE", "NONE", "ZSTD"})


def get_exr_pass_plan(*, split_passes=True, color_codec="DWAA", data_codec="ZIP"):
    """Return the MultiLayer EXR split profile used by configure_exr_passes().

    Utility/data passes (Depth, Normal, Vector, Cryptomatte) are isolated into
    32-bit FLOAT lossless storage so lossy DCT codecs cannot corrupt ID hashes
    or band Z-depth buffers.
    """
    color_codec_norm = str(color_codec).strip().upper()
    data_codec_norm = str(data_codec).strip().upper()
    if split_passes and data_codec_norm not in _LOSSLESS_EXR_CODECS:
        raise ValueError(
            f"data_codec '{data_codec}' must be lossless ({sorted(_LOSSLESS_EXR_CODECS)}) "
            "for Depth/Normal/Vector/Cryptomatte passes."
        )
    if not split_passes:
        return {
            "combined": {
                "node_name": "AtelierEXROutput",
                "color_depth": "16",
                "exr_codec": color_codec_norm,
                "passes": _COLOR_PASS_MAP + _DATA_PASS_MAP,
                "subdir": "",
            }
        }
    return {
        "color": {
            "node_name": "AtelierEXROutput",
            "color_depth": "16",
            "exr_codec": color_codec_norm,
            "passes": _COLOR_PASS_MAP,
            "subdir": "color",
        },
        "data": {
            "node_name": "AtelierEXRDataOutput",
            "color_depth": "32",
            "exr_codec": data_codec_norm,
            "passes": _DATA_PASS_MAP,
            "subdir": "data",
        },
    }


def _configure_exr_node(nodes, link, rl, *, node_name, base_path, color_depth, exr_codec, pass_map):
    out_node = nodes.get(node_name) or nodes.new("CompositorNodeOutputFile")
    out_node.name = node_name
    out_node.base_path = str(base_path)
    out_node.format.file_format = "OPEN_EXR_MULTILAYER"
    out_node.format.color_depth = color_depth
    out_node.format.exr_codec = exr_codec
    out_node.file_slots.clear()
    for sock_name, slot_name in pass_map:
        if sock_name in rl.outputs:
            out_node.file_slots.new(slot_name)
            link(rl.outputs[sock_name], out_node.inputs[slot_name])
    return out_node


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


def configure_exr_passes(scene, exr_dir, *, split_passes=True, color_codec="DWAA", data_codec="ZIP"):
    """Enable beauty and utility/data passes into split MultiLayer EXR OutputFile nodes.

    By default, color passes (Combined, Mist, Albedo, Emit) write to 16-bit HALF DWAA
    under ``<exr_dir>/color`` while utility/data passes (Depth, Normal, Vector,
    CryptoMaterial00, CryptoObject00) write to 32-bit FLOAT lossless ZIP under
    ``<exr_dir>/data``. Returns the primary ``AtelierEXROutput`` node for compatibility.
    """
    plan = get_exr_pass_plan(
        split_passes=split_passes,
        color_codec=color_codec,
        data_codec=data_codec,
    )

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

    exr_root = str(exr_dir)
    primary_node = None
    for spec in plan.values():
        target_dir = os.path.join(exr_root, spec["subdir"]) if spec["subdir"] else exr_root
        node = _configure_exr_node(
            nodes,
            link,
            rl,
            node_name=spec["node_name"],
            base_path=target_dir,
            color_depth=spec["color_depth"],
            exr_codec=spec["exr_codec"],
            pass_map=spec["passes"],
        )
        if spec["node_name"] == "AtelierEXROutput":
            primary_node = node
    return primary_node


def render(path, asset, manifest, style, variant, camera, light, light_name, quality, lens, *, exr_dir=None):
    scene = build(asset, manifest, style, variant, camera, light, quality, lens)
    write_frame(scene, path, light, light_name, exr_dir=exr_dir)


def write_frame(
    scene,
    path,
    light,
    light_name,
    contacts=(),
    exr_dir=None,
    *,
    split_exr_passes=True,
    exr_color_codec="DWAA",
    exr_data_codec="ZIP",
):
    if exr_dir is not None:
        configure_exr_passes(
            scene,
            exr_dir,
            split_passes=split_exr_passes,
            color_codec=exr_color_codec,
            data_codec=exr_data_codec,
        )
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    composite(path, light, light_name, contacts)
