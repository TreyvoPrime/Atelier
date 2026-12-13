from math import cos, pi, sin

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from production.letter_finish import surface


def face(mesh, tracks, ros):
    rig = mesh.find_armature()
    head = "spine.005" if ros else "head"
    bvh = BVHTree.FromPolygons(
        [v.co for v in mesh.data.vertices], [p.vertices[:] for p in mesh.data.polygons]
    )

    def project(x, z, offset):
        point = bvh.ray_cast(Vector((x, -0.3, z)), Vector((0, 1, 0)))[0]
        if point is None:
            raise ValueError("Unbound face landmark")
        return (x, point.y - offset, z)

    def oval(name, x, z, w, h, color, offset):
        points = [project(x, z, offset)]
        for i in range(32):
            a = i * pi / 16
            points.append(project(x + w * cos(a), z + h * sin(a), offset))
        o = surface(
            name, points, [(0, i + 1, 1 + (i + 1) % 32) for i in range(32)], color
        )
        o.parent = rig
        o.vertex_groups.new(name=head).add(list(range(33)), 1, "REPLACE")
        o.modifiers.new("Follow", "ARMATURE").object = rig
        return o

    z = 1.446 if ros else 1.665
    mouth = oval("Lip interior", 0, z, 0.0125, 0.00085, (0.15, 0.029, 0.035), 0.0024)
    mouth.shape_key_add(name="Basis")
    key = mouth.shape_key_add(name="Separation")
    for v in key.data:
        a = (v.co.z - z) / 0.00085
        v.co.z += 0.005 * a - 0.0036
        v.co.y -= 0.0014
    for track in tracks:
        for row in [
            {"frame": track["timeline"][0]["frame"] - 1, "jawOpen": 0},
            *track["timeline"],
            {"frame": track["timeline"][-1]["frame"] + 1, "jawOpen": 0},
        ]:
            key.value = min(row["jawOpen"] * 1.8, 1)
            key.keyframe_insert("value", frame=row["frame"])
    if ros:
        for x in (-0.036, 0.037):
            for name, dx, dz, w, h, color, offset in [
                ("Iris", 0, 0, 0.009, 0.009, (0.18, 0.024, 0.039), 0.002),
                ("Pupil", 0, 0.001, 0.0047, 0.007, (0.018, 0.005, 0.014), 0.0028),
                ("Catchlight", -0.003, 0.004, 0.002, 0.002, (1, 0.89, 0.79), 0.0037),
            ]:
                o = oval(name, x + dx, 1.499 + dz, w, h, color, offset)
                o.shape_key_add(name="Basis")
                for n in ("blink", "glance"):
                    k = o.shape_key_add(name=n, from_mix=False)
                    for v in k.data:
                        if n == "blink":
                            v.co.z = 1.50
                        else:
                            v.co.x += 0.003
                    driver = k.driver_add("value").driver
                    driver.type = "AVERAGE"
                    var = driver.variables.new()
                    var.type = "SINGLE_PROP"
                    var.targets[0].id_type = "KEY"
                    var.targets[0].id = mesh.data.shape_keys
                    var.targets[0].data_path = f'key_blocks["{n}"].value'


def detail(s, report):
    for name in report:
        face(s.objects[name], report[name], name == "Rosery")
    for x in (-2.9, -1.07, 1.08, 2.87):
        cloth = surface(
            "Madder linen",
            [
                (
                    x + (i / 32 - 0.5) * (0.34 + 0.26 * (j / 12) ** 2),
                    4.52 + 0.055 * sin(i * 0.81),
                    3.32 - j * 0.204 + 0.021 * sin(i * 0.71) * j / 12,
                )
                for j in range(13)
                for i in range(33)
            ],
            [
                (k, k + 1, k + 34, k + 33)
                for j in range(12)
                for i in range(32)
                for k in [j * 33 + i]
            ],
            (0.26, 0.027, 0.044),
        )
        cloth.shape_key_add(name="Still")
        key = cloth.shape_key_add(name="Draft")
        for v in key.data:
            v.co.y -= 0.17 * (1 - v.co.z / 3.32) ** 2
        for f in range(1, 501, 12):
            key.value = 0.5 + 0.46 * sin(0.09 * f + x)
            key.keyframe_insert("value", frame=f)
    for o in s.objects:
        if o.type == "LIGHT" and o.data.type == "SUN":
            o.data.color = (1, 0.73, 0.42)
            o.data.energy = 4
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.34
    from studio.shading import stylize_material

    for mat in bpy.data.materials:
        if mat.users:
            stylize_material(mat, quality="final")
    s.eevee.taa_render_samples = 8
    s.render.use_persistent_data = True
    s.render.image_settings.file_format = "PNG"
