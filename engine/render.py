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


def render(path, asset, manifest, style, variant, camera, light, light_name, quality, lens):
    scene = build(asset, manifest, style, variant, camera, light, quality, lens)
    write_frame(scene, path, light, light_name)


def write_frame(scene, path, light, light_name, contacts=()):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    composite(path, light, light_name, contacts)
