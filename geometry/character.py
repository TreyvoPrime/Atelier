from math import radians
from fnmatch import fnmatchcase

import bpy
from mathutils import Quaternion, Vector

from engine.spec import read
from geometry.importers import load_objects


def import_character(path, manifest):
    objects = load_objects(path)
    rig, = [obj for obj in objects if obj.type == "ARMATURE"]
    meshes = [obj for obj in objects if obj.type == "MESH" and obj.find_armature() == rig]
    if not meshes:
        raise ValueError("Character requires skin weights bound to the armature")
    rig["atelier_id"] = manifest["id"]
    head = rig.pose.bones[manifest["head"]]
    # World-space shoulder drop, converted into each rest bone's local basis.
    for name, angle in manifest.get("pose", {}).items():
        bone = rig.pose.bones[name]
        basis = (rig.matrix_world @ bone.bone.matrix_local).to_quaternion()
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = Quaternion(basis.inverted() @ Vector((0, 1, 0)), radians(angle))
    keys = {}
    for obj in meshes:
        if obj.data.shape_keys:
            for key in obj.data.shape_keys.key_blocks:
                keys.setdefault(key.name, []).append(key)
    if manifest.get("expression"):
        for name, value in read("expressions/" + manifest["expression"] + ".json").items():
            for key in keys[name]:
                key.value = value
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    bottom, top = min(p.z for p in points), max(p.z for p in points)
    anchor = rig.matrix_world @ head.head
    roles = {mat: next((role for role, pattern in manifest["roles"].items() if fnmatchcase(mat.name, pattern)), "cloth")
             for obj in meshes for mat in obj.data.materials if mat}
    print("Character audit", manifest["id"], len(meshes), len(rig.data.bones), len(keys), len(roles), bottom, top, anchor)
    return top - bottom, bottom, anchor, roles
