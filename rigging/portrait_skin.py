"""Fit a frontal relaxed stance to a supplied joint map, in world metres."""

import bpy
import numpy as np
from mathutils import Matrix


def bind(mesh, joints):
    mesh.data.transform(mesh.matrix_world)
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    data = bpy.data.armatures.new(mesh.name + " body")
    rig = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (start, end, parent) in joints.items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = start, end
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    points = np.empty(len(mesh.data.vertices) * 3, np.float32)
    mesh.data.vertices.foreach_get("co", points)
    x, y, z = points.reshape(-1, 3).T

    def ramp(t):
        a = np.clip(0.5 + t, 0, 1)
        return a * a * (3 - 2 * a)

    def group(name, w):
        g = mesh.vertex_groups.new(name=name)
        bins = np.rint(w * 64).astype(int)
        for k in np.unique(bins):
            if k:
                g.add(np.flatnonzero(bins == k).tolist(), float(k) / 64, "REPLACE")

    arm = (
        ramp(
            (abs(x) - np.interp(z, [0.8, 1.1, 1.42, 1.62], [0.24, 0.205, 0.155, 0.12]))
            / 0.045
        )
        * ramp((z - 0.78) / 0.1)
        * ramp((1.57 - z) / 0.15)
    )
    arm *= ramp((0.11 - y) / 0.08)
    head = ramp((z - 1.51) / 0.11)
    leg = ramp((0.922 - z) / 0.19)
    group("head", (1 - arm) * head)
    group("body", (1 - arm) * (1 - head) * (1 - leg))
    for side, mask in [(".L", x >= 0), (".R", x < 0)]:
        a = arm * mask
        l = leg * (1 - arm) * mask
        elbow = ramp((z - 1.21) / 0.12)
        wrist = ramp((z - 1.00) / 0.08)
        knee = ramp((z - 0.48) / 0.14)
        ankle = ramp((z - 0.105) / 0.075)
        for n, w in [
            ("upper_arm", a * elbow),
            ("forearm", a * (wrist - elbow)),
            ("hand", a * (1 - wrist)),
            ("thigh", l * knee),
            ("shin", l * (ankle - knee)),
            ("foot", l * (1 - ankle)),
        ]:
            group(n + side, w)
    mesh.parent = rig
    m = mesh.modifiers.new("Body", "ARMATURE")
    m.object = rig
    m.use_deform_preserve_volume = True
    return rig
