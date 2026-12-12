from math import radians
import bpy
from mathutils import Matrix, Vector


def illuminate(scene, preset, yaw):
    scene.world = bpy.data.worlds.new("Ambient fill")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = preset["fill"]
    for label, direction, strength in (
        ("Key", preset["direction"], preset["energy"]),
        ("Bounce", [-x for x in preset["direction"]], preset["fill"]),
    ):
        sun = bpy.data.lights.new(label, "SUN")
        sun.energy = strength
        obj = bpy.data.objects.new(label, sun)
        scene.collection.objects.link(obj)
        vector = Matrix.Rotation(radians(yaw), 3, "Z") @ Vector(direction)
        obj.rotation_euler = (-vector).to_track_quat("-Z", "Y").to_euler()
