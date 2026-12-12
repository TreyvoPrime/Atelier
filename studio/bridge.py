"""Build editable orthographic modeling guides using Blender's bundled API."""
import json
from math import radians, sin, cos
from pathlib import Path
from hashlib import sha256

import bpy
from mathutils import Vector

ANGLES = {"front": 0, "profile_left": 90, "profile_right": -90, "back": 180,
          "quarter_left": 45, "quarter_right": -45}


def guides(folder, spec, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene["identity"] = spec["id"]
    scene.render.resolution_x = 512
    scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    for view, record in spec["evidence"].items():
        digest = record["sha256"]
        original = folder / (digest + ".png")
        if sha256(original.read_bytes()).hexdigest() != digest:
            raise ValueError("Corrupt source")
        if view == "concept":
            bpy.data.images.load(str(original)).pack()
            continue
        angle = radians(ANGLES[view])
        axis = Vector((sin(angle), -cos(angle), 0))
        center = Vector((0, 0, 1))
        camera = bpy.data.cameras.new(view)
        camera.type = "ORTHO"
        camera.ortho_scale = 2
        obj = bpy.data.objects.new(view, camera)
        scene.collection.objects.link(obj)
        obj.location = center + axis * 5
        obj.rotation_euler = (-axis).to_track_quat("-Z", "Y").to_euler()
        image = bpy.data.images.load(str(folder / (digest + "-aligned.png")))
        image.pack()
        camera.show_background_images = True
        guide = camera.background_images.new()
        guide.image = image
        guide.alpha = .65
        if view == "front":
            scene.camera = obj
        print("GUIDE", view, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False, use_scripts=False)
    cameras = [c.name for c in bpy.data.cameras if c.background_images and c.background_images[0].image.packed_file]
    if sorted(cameras) != sorted(set(spec["evidence"]) - {"concept"}):
        raise ValueError("Packed view verification failed")
    return {"packed_views": cameras, "bytes": output.stat().st_size}


def inspect_asset(path):
    from geometry.importers import load_objects
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = load_objects(path)
    helpers = {bone.custom_shape for obj in objects if obj.type == "ARMATURE" for bone in obj.pose.bones}
    meshes = []
    for obj in objects:
        if obj.type != "MESH" or obj in helpers:
            continue
        mesh = obj.data
        meshes.append({"object": obj.name, "vertices": len(mesh.vertices), "faces": len(mesh.polygons),
                       "empty_material_slots": sum(m is None for m in mesh.materials),
                       "materials": len(mesh.materials), "unweighted": sum(not any(g.weight > 0 for g in v.groups) for v in mesh.vertices),
                       "shape_keys": len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0})
    if not meshes:
        raise ValueError("Asset contains no meshes")
    return {"meshes": meshes, "rigs": {o.name: len(o.data.bones) for o in objects if o.type == "ARMATURE"}}
