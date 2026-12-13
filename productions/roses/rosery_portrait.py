"""Local Rosery portrait study. Run as a script from Atelier with the bpy venv."""

from pathlib import Path
from hashlib import sha256
from math import sin, cos, pi, exp, sqrt
import bpy
from mathutils import Vector, Matrix, geometry

if __name__ != "__main__":
    raise RuntimeError("Run this study in a dedicated Blender Python process")
src = Path("build/rosery-meshy/rosery-skirt-protected.blend").resolve()
if (
    sha256(src.read_bytes()).hexdigest()
    != "c478969c00e6ad4a88ed3d0121dd3ee1d745879b4685b51b86a0b7bdf064f094"
):
    raise ValueError("Portrait placements require the reviewed Rosery bind mesh")
from tempfile import mkdtemp

out = Path(mkdtemp(prefix="rosery-portrait-", dir=src.parent.parent))
print(out)
bpy.ops.wm.open_mainfile(filepath=str(src), use_scripts=False)
s = bpy.context.scene
s.frame_set(1)
m = s.objects["geometry_0"]
r = s.objects["Armature"]
mat = m.active_material


def clamp(v):
    return min(1, max(0, v))


def mix(a, b, t):
    return tuple(x + (y - x) * clamp(t) for x, y in zip(a, b))


# Face mask in bind space
mask = m.data.attributes.new("Complexion", "FLOAT", "POINT")
for v in m.data.vertices:
    x, y, z = v.co
    d = sqrt((x / 0.055) ** 2 + ((z - 1.485) / (0.044 if z > 1.485 else 0.068)) ** 2)
    mask.data[v.index].value = (
        clamp((1.17 - d) * 5) * clamp((-y - 0.102) * 80) * clamp((y + 0.168) * 100)
    )
m.data.update()
bpy.context.view_layer.update()
nt = mat.node_tree
nodes = nt.nodes


def node(t, x, y):
    n = nodes.new("ShaderNode" + t)
    n.location = x, y
    return n


def link(a, b):
    nt.links.new(a, b)


a = node("Attribute", -820, -320)
a.attribute_name = "Complexion"
t = node("HueSaturation", -600, 200)
t.inputs["Saturation"].default_value = 0.89
link(nodes["Image Texture"].outputs[0], t.inputs["Color"])
c = node("MixRGB", -320, 120)
link(a.outputs["Fac"], c.inputs[0])
link(t.outputs[0], c.inputs[1])
c.inputs[2].default_value = (1, 0.69, 0.58, 1)
bs = nodes["Principled BSDF"]
link(c.outputs[0], bs.inputs["Base Color"])
bs.inputs["Roughness"].default_value = 0.78
bs.inputs["Specular IOR Level"].default_value = 0.25
link(c.outputs[0], bs.inputs["Emission Color"])
bs.inputs["Emission Strength"].default_value = 0.065
# Reduce hard shadows from the coarse facial topology.
soft = node("Emission", 240, -360)
soft.inputs["Color"].default_value = (1, 0.647, 0.545, 1)
soft.inputs["Strength"].default_value = 0.92
factor = node("Math", -230, -350)
factor.operation = "MULTIPLY"
factor.inputs[1].default_value = 0.25
link(a.outputs["Fac"], factor.inputs[0])
shader = node("MixShader", 560, 0)
link(factor.outputs[0], shader.inputs[0])
link(bs.outputs[0], shader.inputs[1])
link(soft.outputs[0], shader.inputs[2])
nodes["Material Output"].location = (810, 0)
link(shader.outputs[0], nodes["Material Output"].inputs["Surface"])
detail = bpy.data.materials.new("Rosery | painted features")
detail.use_nodes = True
nt = detail.node_tree
nodes = nt.nodes
attr = node("Attribute", -420, 0)
attr.attribute_name = "Pigment"
b = nodes["Principled BSDF"]
for key in ["Base Color", "Emission Color"]:
    link(attr.outputs[0], b.inputs[key])
b.inputs["Emission Strength"].default_value = 0.14
b.inputs["Roughness"].default_value = 0.84
b.inputs["Specular IOR Level"].default_value = 0
ink = (0.058, 0.019, 0.018)


def surface(name, fn, n=48, k=6):
    pts = []
    cols = []
    faces = []
    weights = []
    for i in range(n + 1):
        for j in range(k + 1):
            x, z, h, col = fn(i / n, j / k)
            ok, p, normal, idx = m.ray_cast(Vector((x, -0.4, z)), Vector((0, 1, 0)))
            if not ok:
                raise ValueError("Facial detail missed mesh")
            tri = [m.data.vertices[l] for l in m.data.polygons[idx].vertices]
            bary = geometry.barycentric_transform(
                p,
                *[v.co for v in tri],
                Vector((1, 0, 0)),
                Vector((0, 1, 0)),
                Vector((0, 0, 1)),
            )
            w = {}
            for v, f in zip(tri, bary):
                for g in v.groups:
                    w[g.group] = w.get(g.group, 0) + g.weight * f
            weights.append(w)
            pts.append((x, p.y - h, z))
            cols.append((*col, 1))
            if i and j:
                l = len(pts) - 1
                faces.append((l - k - 2, l - 1, l, l - k - 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(pts, [], faces)
    if mesh.polygons[0].normal.y > 0:
        mesh.flip_normals()
    for poly in mesh.polygons:
        poly.use_smooth = True
    colors = mesh.color_attributes.new(
        name="Pigment", type="FLOAT_COLOR", domain="POINT"
    )
    colors.data.foreach_set("color", [v for col in cols for v in col])
    o = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(o)
    mesh.materials.append(detail)
    groups = {g.index: o.vertex_groups.new(name=g.name) for g in m.vertex_groups}
    for i, w in enumerate(weights):
        for g, f in w.items():
            if f > 0:
                groups[g].add([i], f, "REPLACE")
    o.modifiers.new("Follow face", "ARMATURE").object = r
    o.parent = r


def border(u):
    arc = sin(pi * u) ** 0.79
    z = 1.486 + 0.005 * u
    return z - 0.0068 * arc, z + 0.009 * arc


for side in (-1, 1):

    def eye(u, v):
        lo, hi = border(u)
        z = lo + (hi - lo) * v
        x = 0.014 + 0.035 * u
        dx = (x - 0.030) / 0.009
        dz = (z - 1.489) / 0.012
        d = sqrt(dx * dx + dz * dz)
        col = mix((0.98, 0.87, 0.83), (0.44, 0.27, 0.33), (v - 0.55) * 2.4)
        iris = mix((0.057, 0.003, 0.015), (0.54, 0.081, 0.074), 0.34 - 0.85 * dz)
        iris = mix(iris, (1, 0.38, 0.19), exp(-(((d - 0.72) * 9) ** 2)) * clamp(-dz))
        iris = mix(iris, ink, (d - 0.79) * 6)
        iris = mix(
            (0.014, 0.002, 0.01), iris, (sqrt((dx * 1.38) ** 2 + dz**2) - 0.39) * 12
        )
        col = mix(col, iris, (1.03 - d) * 17)
        for cx, cy, rad in [
            (-side * 0.42, 0.36, 0.14),
            (side * 0.51, -0.33, 0.092),
            (-side * 0.18, 0.58, 0.06),
        ]:
            col = mix(
                col,
                (1.8, 1.6, 1.5),
                (rad - sqrt((dx - cx) ** 2 + (dz - cy) ** 2)) * 27 + 0.5,
            )
        return side * x, z, 0.00065 + 0.0012 * sin(pi * u) * sin(pi * v), col

    surface("Garnet iris " + str(side), eye, 112, 56)

    def lash(u, v):
        q = min(1, u * 1.14)
        z = border(q)[1] if q < 1 else 1.490 + (u * 1.14 - 1) * 0.027
        thick = (
            0.0004
            + 0.0023 * sin(pi * u) ** 0.68 * u**0.28
            + 0.002 * exp(-(((u - 0.86) / 0.12) ** 2))
        )
        return side * (0.014 + 0.0399 * u), z + thick * (v - 0.26), 0.0022, ink

    surface("Silk lash", lash, 72)
    surface(
        "Waterline",
        lambda u, v: (
            side * (0.015 + 0.034 * u),
            border((0.001 + 0.034 * u) / 0.035)[0] - 0.0008 * v * sin(pi * u),
            0.0012,
            (0.21, 0.055, 0.063),
        ),
    )
    surface(
        "Brow",
        lambda u, v: (
            side * (0.014 + 0.035 * u),
            1.503 + 0.006 * sin(pi * u * 0.86) + 0.002 * v * sin(pi * u),
            0.0006,
            (0.18, 0.041, 0.04),
        ),
    )
surface(
    "Lip line",
    lambda u, v: (
        (u - 0.5) * 0.026,
        1.448 + 0.001 * cos(2 * pi * u) + 0.0014 * v * sin(pi * u),
        0.0008,
        (0.29, 0.064, 0.06),
    ),
)
s.render.engine = "CYCLES"
s.cycles.samples = 5
s.render.resolution_x = 1200
s.render.resolution_y = 675
s.render.resolution_percentage = 100
s.view_settings.view_transform = "Khronos PBR Neutral"
s.world = bpy.data.worlds.new("Pearl")
s.world.use_nodes = True
s.world.node_tree.nodes.get("Background").inputs[0].default_value = (
    0.19,
    0.19,
    0.26,
    1,
)


def look(o, p):
    o.rotation_euler = (Vector(p) - o.location).to_track_quat("-Z", "Y").to_euler()


for name, pos, en, color, size in [
    ("Window", (-1, -1.5, 2.7), 68, (1, 0.85, 0.77), 1.7),
    ("Edge", (0.6, 0.45, 2), 98, (1, 0.66, 0.55), 0.65),
]:
    l = bpy.data.lights.new(name, "AREA")
    l.energy = en
    l.color = color
    l.size = size
    o = bpy.data.objects.new(name, l)
    s.collection.objects.link(o)
    o.location = pos
    look(o, (0, 0, 1.46))
cam = bpy.data.objects.new("Portrait", bpy.data.cameras.new("Portrait"))
s.collection.objects.link(cam)
s.camera = cam
cam.data.lens = 70
cam.location = (0, -1.49144, 1.488)
look(cam, (0, 0, 1.488))


def render(key):
    s.render.filepath = str(out / (key + ".png"))
    bpy.ops.render.render(write_still=True)


def finish(name, color, metal):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    p = material.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = 0.3
    return material


gold = finish("Antique gold", (0.86, 0.42, 0.105), 0.72)
ivory = finish("Ivory silk", (1, 0.87, 0.69), 0.08)
ruby = finish("Rose crystal", (0.57, 0.007, 0.049), 0.42)


def ornament(name, verts, faces, material, bone, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(obj)
    for f in mesh.polygons:
        f.use_smooth = smooth
    obj.vertex_groups.new(name=bone).add(list(range(len(verts))), 1, "REPLACE")
    obj.modifiers.new("Binding", "ARMATURE").object = r
    obj.parent = r
    return obj


def jewel(origin, w, h, depth, material, bone, n=8):
    pts = [origin + Vector((0, -depth, 0))]
    for scale, y in [(0.54, -depth * 0.85), (1, 0), (0.93, 0.003)]:
        for i in range(n):
            a = 2 * pi * i / n
            pts.append(origin + Vector((w * scale * sin(a), y, h * scale * cos(a))))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((0, 1 + j, 1 + i))
        for a in [1, n + 1]:
            faces.append((a + i, a + j, a + n + j, a + n + i))
    ornament("Facets", pts, faces, material, bone)


center = Vector((-0.103, -0.122, 1.548))
for i in range(10):
    a = i * pi / 5 + 0.2
    length = 0.024 if i % 2 == 0 else 0.018
    pts = []
    faces = []
    for j in range(13):
        u = j / 12
        for k in range(7):
            v = k / 3 - 1
            x = 0.007 * v * sin(pi * u) ** 0.68
            z = length * u
            y = 0.006 * (1 if i % 2 else 0) - 0.008 * u + 0.013 * u * u - 0.003 * v * v
            pts.append(
                center
                + Matrix.Rotation(-0.44, 3, "Z")
                @ Matrix.Rotation(a, 3, "Y")
                @ Vector((x, y, z))
            )
            q = len(pts) - 1
            if j * k:
                faces.append((q - 8, q - 7, q, q - 1))
    petal = ornament("Silk petal", pts, faces, ivory, "spine.005", True)
    petal.modifiers.new("Hem", "SOLIDIFY").thickness = 0.00045
jewel(center + Vector((0, -0.003, 0)), 0.005, 0.005, 0.004, gold, "spine.005")
pin = Vector((0, -0.146, 1.35))
jewel(pin, 0.013, 0.018, 0.004, gold, "spine.003", 4)
jewel(pin + Vector((0, -0.003, 0)), 0.009, 0.013, 0.006, ruby, "spine.003", 4)
# Taper the head into the neck while keeping the crown and costume fixed.
for part in s.objects:
    if part.type != "MESH" or part.parent != r:
        continue
    for vertex in part.data.vertices:
        point = vertex.co
        t = clamp((point.z - 1.36) / 0.076)
        t = t * t * (3 - 2 * t)
        # Round off the pinched jaw tip without shifting the mouth.
        chin = (
            clamp((point.z - 1.39) / 0.02)
            * clamp((1.447 - point.z) / 0.026)
            * clamp((-point.y - 0.105) / 0.03)
        )
        point.z += 0.008 * chin * exp(-((point.x / 0.016) ** 2))
        point.x *= 1 - 0.096 * t
        point.z += (1.65 - point.z) * 0.072 * t
    part.data.update()
for sign, side in [(1, "L"), (-1, "R")]:
    arm = r.pose.bones["upper_arm." + side]
    arm.rotation_mode = "XYZ"
    arm.rotation_euler.z = -sign * 0.80
bpy.context.view_layer.update()
s["review_note"] = (
    "Portrait draft. Facial accents use skin weights. No blink or gaze controls."
)
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.shading.type = "MATERIAL"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Rosery.blend"), compress=True)
render("Rosery")
cam.location = (0.64, -1.34, 1.535)
look(cam, (0, -0.08, 1.48))
s.render.resolution_percentage = 65
render("Rosery-angle")
