from math import cos, radians, sin
import bpy
from mathutils import Vector


def frame(scene, spec, yaw, lens, height, bottom, anchor):
    angle, projection, span, shift, aim = spec
    bearing = radians(yaw + angle)
    direction = Vector((sin(bearing), -cos(bearing), 0))
    target = Vector((anchor.x, anchor.y, bottom + aim * height))
    camera = bpy.data.cameras.new("Portrait lens")
    obj = bpy.data.objects.new("Camera", camera)
    scene.collection.objects.link(obj)
    camera.type = projection
    camera.lens = lens
    camera.sensor_fit = "HORIZONTAL"
    width = span * height * scene.render.resolution_x / scene.render.resolution_y
    camera.ortho_scale = width
    camera.shift_x = shift
    obj.location = target + direction * (width * lens / camera.sensor_width)
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
