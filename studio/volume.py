"""Fit editable quad sections to registered front/profile drawings in a guide file."""
import argparse
from math import cos, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageFilter

from studio.references import PROJECT, checkout


def bleed(image):
    """Pad the painted edge into UV gutters without changing source files."""
    rgba = np.array(image)
    pixels = rgba[:, :, :3].copy()
    for row, valid in zip(pixels, rgba[:, :, 3] > 100):
        indices = np.flatnonzero(valid)
        if len(indices):
            x = np.arange(len(row))
            for channel in range(3):
                row[:, channel] = np.interp(x, indices, row[indices, channel])
    valid_rows = np.flatnonzero((rgba[:, :, 3] > 100).any(axis=1))
    pixels[:valid_rows[0]] = pixels[valid_rows[0]]
    pixels[valid_rows[-1]+1:] = pixels[valid_rows[-1]]
    return Image.fromarray(pixels)

# Measured section boundaries in the normalized 512 x 768 guide space.
CUTS = {
    "kordian": [(160, 65), (200, 63), (260, 61), (310, 64), (360, 87), (418, 92)],
    "syren": [(135, 70), (180, 72), (230, 76), (270, 73), (310, 86), (410, 98)],
    "astera": [(150, 59), (200, 61), (240, 66), (300, 65), (360, 96), (400, 103)],
}
HEMS = {"kordian": 407, "syren": 464, "astera": 638}
VIEWS = ("front", "profile_left", "back", "profile_right")


def material(view, path):
    mat = bpy.data.materials.new("Paint | " + view)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(path))
    texture.image.pack()
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    texture.location.x = -450
    emission.location.x = -150
    mat.node_tree.links.new(texture.outputs[0], emission.inputs[0])
    mat.node_tree.links.new(emission.outputs[0], output.inputs[0])
    return mat


def limits(mask, y, lo=0, hi=512):
    row = np.flatnonzero(mask[y, lo:hi])
    if len(row) < 2:
        return None
    return lo + row[0], lo + row[-1]


def fit_head(rows, masks):
    """Constrain the skull using the dense crown, ignoring isolated hair tips."""
    top = rows[0, 0]
    scale = masks[0].shape[0] / 768
    band = rows[(rows[:, 0] >= top + 24*scale) & (rows[:, 0] <= top + 61*scale)]
    if len(band) < 4:
        return
    center = np.median((band[:, 1] + band[:, 2]) / 2)
    width = np.median(band[:, 2] - band[:, 1])
    # A spike in one profile must not expand the entire circumference.
    radius = min(.47 * width, 44 * scale)
    depth = min(.5 * np.median(band[:, 4] - band[:, 3]), 1.12 * radius)
    # Start the dome at the continuous hair mass, below fine stray strands.
    first = next((r[0] for r in rows if r[2]-r[1] >= .36*width), top)
    top = min(first, top+12*scale)
    crown = top + 42 * scale
    depth_center = np.median((band[:, 3]+band[:, 4])/2)
    for row in rows:
        y, a, b, c, d = row
        t = (y - crown) / scale
        if t >= 67:
            break
        fade = np.clip((67-t) / 23, 0, 1)
        dome = np.sqrt(max(.008, 1 - (min(t, 0) / 42)**2))
        taper = 1 - .24 * np.clip((t - 10) / 36, 0, 1)
        half = min((b-a)/2, radius * dome * taper)
        other = limits(masks[3], int(y))
        opposite = (other[1]-other[0])/2 if other else (d-c)/2
        length = min((d-c)/2, opposite+3*scale, depth*dome)
        mid = np.clip((a+b)/2, center-2*scale, center+2*scale)
        side_mid = np.clip((c+d)/2, depth_center-3*scale, depth_center+3*scale)
        target = np.array([mid-half, mid+half, side_mid-length, side_mid+length])
        row[1:] += (target-row[1:])*fade


def sections(name, masks, part, side):
    cuts = np.array(CUTS[name])
    start, stop = {"body": (12, HEMS[name]), "arm": (cuts[0, 0], cuts[-1, 0]),
                   "leg": (HEMS[name]-24, 755)}[part]
    rows = []
    for y in range(start, stop+1, 2):
        split = int(np.interp(y, *cuts.T))
        lo, hi = 0, 512
        if part == "body" and cuts[0, 0] <= y <= cuts[-1, 0]:
            lo, hi = 256-split, 256+split
        if part == "arm":
            lo, hi = (0, 256-split) if side < 0 else (256+split, 512)
        if part == "leg":
            edge = 165 if y < 430 else 135
            lo, hi = (edge, 256) if side < 0 else (256, 512-edge)
        if part == "body" and name == "syren" and 380 <= y <= 425:
            lo, hi = 159, 352
        if part == "body" and name == "astera" and 290 <= y < 410:
            lo, hi = 178-int((y-290)*.14), 338+int((y-290)*.15)
        front = limits(masks[0], y, lo, hi)
        profile = limits(masks[1], y)
        if not front or not profile:
            continue
        a, b = front
        c, d = profile
        if part == "arm":
            mid = {"kordian": 253, "syren": 261, "astera": 236}[name]
            radius = min((b-a)*.56, 32)
            c, d = mid-radius, mid+radius
        if part == "arm" and y > 275:
            center = {"kordian": 124, "syren": 122, "astera": 108}[name]
            if name == "astera" and side > 0:
                center = 122
            center = 256 + side * (center - max(0, 342-y)*.23)
            a, b = max(a, center-18), min(b, center+18)
            if b <= a:
                continue
        if name == "kordian" and 260 < y < 425 and part == "body":
            d = min(d, 291)
        if part == "leg" and y < 540:
            if name == "syren" and y > 455:
                c = max(c, 226)
            d = min(d, c+94)
        if b-a > 3 and d-c > 3:
            rows.append([y, a, b, c, d])
    rows = np.array(rows, dtype=float)
    for i in range(1, 5):
        rows[:, i] = np.convolve(np.pad(rows[:, i], 2, mode="edge"), [1/9,2/9,3/9,2/9,1/9], "valid")
    if part == "body":
        fit_head(rows, masks)
        rows = rows[np.argmax(rows[:, 2]-rows[:, 1] > 9):]
        # Blend adjacent rings to suppress silhouette chatter from hair locks.
        for column in range(1, 5):
            smooth = np.convolve(np.pad(rows[:, column], 4, mode="edge"),
                                 np.hanning(9)/4, "valid")
            weight = np.clip((rows[0, 0]+114-rows[:, 0])/24, 0, 1)
            rows[:, column] += weight * (smooth-rows[:, column])
        # Round off the last few pixels instead of capping a wide ring.
        y, left, right, near, far = rows[0]
        x, depth = (left+right)/2, (near+far)/2
        cap = []
        for offset, factor in ((4, .08), (3, .48), (2, .73), (1, .90)):
            half_x, half_depth = (right-left)*factor/2, (far-near)*factor/2
            cap.append([y-offset, x-half_x, x+half_x, depth-half_depth, depth+half_depth])
        rows = np.vstack((cap, rows))
    return rows


def loft(name, rows, mats, part, side):
    count = 64 if part == "body" else 32
    vertices, faces, projections = [], [], []
    for row, (y, a, b, c, d) in enumerate(rows):
        for k in range(count):
            angle = k*2*pi/count
            x = (a+b)/2 + (b-a)*.5*sin(angle)
            depth = (c+d)/2 - (d-c)*.5*cos(angle)
            vertices.append(((x-256)/384, (depth-256)/384, (768-y)/384))
            if row:
                i = (row-1)*count+k
                j = (row-1)*count+(k+1)%count
                faces.append((i, i+count, j+count, j))
                view = int((k+.5)*4/count+.5)%4
                if part == "body" and y < rows[0, 0] + 104 and cos((k+.5)*2*pi/count) > .54:
                    view = 0
                projections.append(view)
    faces.extend([tuple(range(count)), tuple(reversed(range(len(vertices)-count, len(vertices))))])
    projections.extend([0, 0])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name="Turnaround")
    for poly, view in zip(mesh.polygons, projections):
        poly.material_index = view
        poly.use_smooth = True
        for loop in poly.loop_indices:
            v = mesh.loops[loop].vertex_index
            x, depth, z = vertices[v]
            u = (x, depth, -x, -depth)[view]
            if part == "body" and view == 0:
                # Retain the front drawing across the temples as the head turns.
                y = rows[v // count, 0]
                fade = np.clip((rows[0, 0]+109-y)/22, 0, 1)
                u *= 1 + .035*fade
            uv.data[loop].uv = (.5+u*.75, z/2)
    return obj


def make(name, destination):
    bpy.ops.wm.open_mainfile(filepath=str(Path("build", name+".blend").resolve()), use_scripts=False)
    evidence = checkout(PROJECT/"library", name)[1]["evidence"]
    masks = []
    for view in VIEWS:
        path = PROJECT/"library"/(evidence[view]["sha256"]+"-aligned.png")
        with Image.open(path) as image:
            masks.append(np.array(image.getchannel("A").filter(ImageFilter.MedianFilter(3))) > 120)
            bleed(image).save(destination / f"{name}-{view}-paint.png")
    mats = [material(view, destination / f"{name}-{view}-paint.png") for view in VIEWS]
    for part, side in [("body", 0), ("arm",-1), ("arm",1), ("leg",-1), ("leg",1)]:
        rows = sections(name, masks, part, side)
        obj = loft(f"{name} | {part} {side:+}", rows, mats, part, side)
        obj["reference_id"] = name
        obj["stage"] = "projected volume study"
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 4
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("Paper")
    scene.world.color = (.73,.69,.68)
    scene.render.resolution_percentage = 50
    scene.render.image_settings.file_format = "PNG"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.color_type = "TEXTURE"
                area.spaces.active.shading.light = "FLAT"
                area.spaces.active.region_3d.view_distance = 3
                area.spaces.active.region_3d.view_location = (0,0,1)
    for cam in bpy.data.cameras:
        cam.show_background_images = False
    audit = bpy.data.objects.new("audit", scene.camera.data.copy())
    scene.collection.objects.link(audit)
    audit.location = (2.5,-4.33,1)
    audit.rotation_euler = (Vector((0,0,1))-audit.location).to_track_quat("-Z","Y").to_euler()
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_overlays = False
    bpy.ops.wm.save_as_mainfile(filepath=str(destination/(name+".blend")), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(destination/(name+".blend")), use_scripts=False)
    scene = bpy.context.scene
    objects = [o for o in scene.objects if o.type == "MESH"]
    assert len(objects) == 5
    assert all(not o.data.validate() for o in objects)
    assert all(image.packed_file for image in bpy.data.images if image.source == "FILE")
    print(name, sum(len(o.data.polygons) for o in objects), "faces verified")
    for view in ("front", "audit", "profile_left", "back"):
        scene.camera = bpy.data.objects[view]
        scene.render.filepath = str(destination/f"{name}-{view}.png")
        bpy.ops.render.render(write_still=True)
    scene.camera = bpy.data.objects["audit"]
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.show_cavity = True
    scene.render.filepath = str(destination/f"{name}-solid.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True)
    for identity in CUTS:
        make(identity, folder)
