"""Render before/after comparison validating Atelier Medieval Materials PBR + cinematic anime integration."""
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

from studio.art_direction import resolve_profile
from studio.graphics_engine import configure_render_engine
from studio.lighting_director import LightingDirector
from studio.pbr_library import build_pbr_material, ensure_mesh_uvs


def _make_plastic_mat(name, color, roughness=0.25):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    pbr = mat.node_tree.nodes.get("Principled BSDF")
    pbr.inputs["Base Color"].default_value = color
    pbr.inputs["Roughness"].default_value = roughness
    return mat


def _build_showcase(out_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    profile = resolve_profile("cinematic_anime")
    configure_render_engine(scene, profile, tier="preview")
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = 16

    # Ground plaza
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    ground.name = "Plaza"

    # Architectural facade wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 3.0, 2.2))
    wall = bpy.context.active_object
    wall.name = "FacadeWall"
    wall.scale = (7.0, 0.6, 4.4)
    bpy.ops.object.transform_apply(scale=True)

    # Marble columns
    cols = []
    for cx in (-2.4, 2.4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.35, depth=4.0, location=(cx, 2.1, 2.0))
        c = bpy.context.active_object
        c.name = f"Column_{cx}"
        cols.append(c)

    # Bronze dome/ornament
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.1, location=(0.0, 3.0, 4.8))
    dome = bpy.context.active_object
    dome.name = "BronzeDome"

    # Burgundy banner
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(-1.2, 2.65, 2.4))
    banner = bpy.context.active_object
    banner.name = "Banner"
    banner.scale = (0.9, 1.0, 2.2)
    banner.rotation_euler.x = radians(90.0)
    bpy.ops.object.transform_apply(scale=True)

    # Leather trunk/bench
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.4, 1.8, 0.45))
    trunk = bpy.context.active_object
    trunk.name = "LeatherTrunk"
    trunk.scale = (1.3, 0.7, 0.9)
    bpy.ops.object.transform_apply(scale=True)

    objs = [ground, wall, dome, banner, trunk] + cols
    for o in objs:
        ensure_mesh_uvs(o)

    # Camera
    cam_data = bpy.data.cameras.new("CompCam")
    cam_data.lens = 38.0
    cam = bpy.data.objects.new("CompCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.5, -5.8, 2.6)
    cam.rotation_euler = (Vector((0.0, 2.6, 2.1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    # Lighting
    director = LightingDirector(scene)
    director.build_rig("CompRig", mode="exterior_daylight", profile=profile, camera=cam, clear_others=True)

    # 1. BEFORE: simplistic glossy/plastic materials
    ground.data.materials.append(_make_plastic_mat("OldGround", (0.55, 0.56, 0.58, 1.0), 0.30))
    wall.data.materials.append(_make_plastic_mat("OldWall", (0.83, 0.76, 0.65, 1.0), 0.28))
    for c in cols:
        c.data.materials.append(_make_plastic_mat("OldMarble", (0.88, 0.88, 0.90, 1.0), 0.22))
    dome.data.materials.append(_make_plastic_mat("OldBronze", (0.76, 0.58, 0.28, 1.0), 0.25))
    banner.data.materials.append(_make_plastic_mat("OldBanner", (0.52, 0.14, 0.20, 1.0), 0.35))
    trunk.data.materials.append(_make_plastic_mat("OldTrunk", (0.35, 0.22, 0.14, 1.0), 0.32))

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    before_path = out / "before_simplistic.png"
    scene.render.filepath = str(before_path)
    bpy.ops.render.render(write_still=True)

    # 2. AFTER: Atelier Medieval Materials (cinematic_anime variant)
    ground.data.materials[0] = build_pbr_material("Palace_Marble", variant="cinematic_anime", profile=profile)
    wall.data.materials[0] = build_pbr_material("Ivory_Plaster", variant="cinematic_anime", profile=profile)
    for c in cols:
        c.data.materials[0] = build_pbr_material("Palace_Marble", variant="cinematic_anime", profile=profile)
    dome.data.materials[0] = build_pbr_material("Antique_Bronze", variant="cinematic_anime", profile=profile)
    banner.data.materials[0] = build_pbr_material("Burgundy_Cloth", variant="cinematic_anime", profile=profile)
    trunk.data.materials[0] = build_pbr_material("Aged_Leather", variant="cinematic_anime", profile=profile)

    after_path = out / "after_pbr_anime.png"
    scene.render.filepath = str(after_path)
    bpy.ops.render.render(write_still=True)
    print(f"Rendered comparison: {before_path} and {after_path}")


if __name__ == "__main__":
    _build_showcase("build/pbr-comparison")
