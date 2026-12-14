"""Buildsona V1: native Blender 4.5 modular architectural kit.

Run with Blender --background --python buildsona/v1.py -- --output build/buildsona
All dimensions are meters; X = width, Y = depth, Z = up. Ground pivots.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

VERSION = "1.0.0"
PALETTE = {
    "stone": (0.48, 0.43, 0.36),
    "stone_light": (0.65, 0.58, 0.47),
    "stone_dark": (0.33, 0.29, 0.25),
    "mortar": (0.24, 0.21, 0.18),
    "wood": (0.24, 0.12, 0.065),
    "wood_light": (0.41, 0.24, 0.13),
    "iron": (0.12, 0.14, 0.16),
    "glass": (0.16, 0.34, 0.40),
    "roof": (0.27, 0.095, 0.105),
    "plaster": (0.72, 0.65, 0.51),
}
MATS = {}
ASSETS = []


def material(name, rgb):
    m = bpy.data.materials.new("BS_" + name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    n = m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value = (*rgb, 1)
    n.inputs["Roughness"].default_value = 0.82 if name != "glass" else 0.28
    n.inputs["Metallic"].default_value = 0.65 if name == "iron" else 0.0
    return m


def box(label, center, size, mat, bevel=0.025):
    if min(size) <= 0:
        raise ValueError(f"Invalid dimensions: {label}: {size}")
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object
    o.name = label
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(MATS[mat])
    if bevel > 0:
        b = o.modifiers.new("Artisan edge", "BEVEL")
        b.width = min(bevel, min(size) * 0.20)
        b.segments = 2
        b.limit_method = "ANGLE"
        w = o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return o


def mesh(label, verts, faces, mat):
    data = bpy.data.meshes.new(label)
    data.from_pydata(verts, [], faces)
    data.update()
    o = bpy.data.objects.new(label, data)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(MATS[mat])
    return o


def socket(kind, position, normal):
    return {"kind": kind, "position": position, "normal": normal}


def register(name, category, size, sockets, fn):
    collection = bpy.data.collections.new("BS_" + name)
    bpy.context.scene.collection.children.link(collection)
    before = set(bpy.data.objects)
    root = bpy.data.objects.new("BS_" + name + "_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root["buildsona_version"] = VERSION
    root["asset_id"] = name
    fn()
    parts = sorted(set(bpy.data.objects) - before - {root}, key=lambda o: o.name)
    if not parts:
        raise ValueError("Empty asset " + name)
    for o in parts:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
        o.parent = root
    for i, s in enumerate(sockets):
        o = bpy.data.objects.new(f"{name}_socket_{i}_{s['kind']}", None)
        collection.objects.link(o)
        o.parent = root
        o.location = s["position"]
        o.rotation_euler = Vector(s["normal"]).to_track_quat("Z", "Y").to_euler()
        o.empty_display_type = "ARROWS"
        o.empty_display_size = 0.16
        o.hide_render = True
        o["kind"] = s["kind"]
    collection.asset_mark()
    collection.asset_data.description = f"Buildsona {VERSION} | {category} | meters"
    root["nominal_dimensions_m"] = [float(v) for v in size]
    ASSETS.append({"id": name, "category": category, "collection": collection.name,
                   "dimensions_m": size, "sockets": sockets,
                   "mesh_objects": len(parts), "source": "native"})
    # Keep library components out of the review scene; instance collections later.
    bpy.context.scene.collection.children.unlink(collection)
    collection.use_fake_user = True
    return collection


def wall_sockets(width=3, height=3):
    return [socket("wall_edge", (-width/2, 0, 0), (-1,0,0)),
            socket("wall_edge", (width/2, 0, 0), (1,0,0)),
            socket("base", (0,0,0), (0,0,-1)),
            socket("top", (0,0,height), (0,0,1))]


def masonry(x0, x1, z0, z1, depth=0.32, seed=1):
    """Segmented masonry with real gaps and controlled color variation."""
    if x1 <= x0 or z1 <= z0:
        return
    box("mortar core", ((x0+x1)/2, 0, (z0+z1)/2),
        (x1-x0, depth-0.045, z1-z0), "mortar", 0.008)
    rng = random.Random(seed)
    rows = max(1, round((z1-z0)/0.30))
    h = (z1-z0)/rows
    for row in range(rows):
        x = x0
        while x < x1 - 1e-6:
            step = min(x1-x, (0.30 if row%2 and x==x0 else rng.uniform(0.48,0.73)))
            if x1-x-step < 0.13:
                step = x1-x
            gap = min(0.016, step*0.12, h*0.12)
            mat = rng.choices(["stone","stone_light","stone_dark"], [7,2,1])[0]
            box("stone course", (x+step/2,0,z0+(row+0.5)*h),
                (step-gap,depth,h-gap),mat,0.026)
            x += step


def wall(opening=None):
    if opening is None:
        masonry(-1.5,1.5,0,3)
    else:
        width, bottom, top = opening
        masonry(-1.5,-width/2,0,3,seed=2)
        masonry(width/2,1.5,0,3,seed=3)
        masonry(-width/2,width/2,0,bottom,seed=4)
        masonry(-width/2,width/2,top,3,seed=5)
    box("top coping",(0,0,2.94),(3,0.39,0.12),"stone_light",0.018)


def timber_wall():
    box("plaster core",(0,0,1.5),(3,0.30,3),"plaster",0.018)
    for x in (-1.42,0,1.42):
        box("upright",(x,-0.17,1.5),(0.15,0.11,3),"wood",0.018)
    for z in (0.09,1.5,2.91):
        box("rail",(0,-0.17,z),(3,0.11,0.16),"wood",0.018)
    for x, tilt in ((-0.71,-0.72),(0.71,0.72)):
        o = box("brace",(x,-0.18,2.2),(0.12,0.10,1.70),"wood_light",0.012)
        o.rotation_euler.y = tilt


def floor():
    box("floor substrate",(0,0,0.075),(3,3,0.15),"wood",0.015)
    for i in range(10):
        for j in range(2):
            box("floor plank",(-1.35+i*0.30,-0.75+j*1.5,0.18),
                (0.287,1.487,0.08),"wood_light" if (i+j)%3 else "wood",0.012)


def fence():
    for x in (-1.395,1.395):
        box("post",(x,0,0.60),(0.16,0.16,1.20),"wood",0.025)
        box("cap",(x,0,1.21),(0.21,0.21,0.12),"wood_light",0.022)
    for z in (0.25,0.90):
        box("rail",(0,0,z),(2.79,0.12,0.13),"wood_light",0.018)
    for i in range(9):
        box("picket",(-1.2+i*0.30,0,0.61),(0.09,0.09,0.96),"wood",0.012)


def window():
    # Fits 1.20 x 1.35 aperture; ground pivot corresponds to sill.
    for x in (-0.54,0.54):
        box("jamb",(x,0,0.675),(0.12,0.32,1.35),"wood",0.014)
    for z in (0.06,1.29):
        box("frame rail",(0,0,z),(1.08,0.32,0.12),"wood",0.014)
    for x in (-0.24,0.24):
        for z in (0.36,0.99):
            box("colored glass",(x,0,z),(0.45,0.035,0.56),"glass",0.006)
    box("mullion",(0,0,0.675),(0.08,0.14,1.11),"wood_light",0.009)
    box("transom",(0,0,0.675),(0.96,0.14,0.08),"wood_light",0.009)
    box("sill",(0,0,0.03),(1.28,0.44,0.06),"stone_light",0.015)


def door():
    # Fits 1.20 x 2.20 aperture. Static leaf in V1.
    for x in (-0.54,0.54):
        box("door jamb",(x,0,1.1),(0.12,0.32,2.2),"stone_light",0.02)
    box("lintel",(0,0,2.14),(1.08,0.32,0.12),"stone_light",0.02)
    for i in range(6):
        box("door plank",(-0.375+i*0.15,0,1.0),(0.145,0.13,1.98),
            "wood" if i%2 else "wood_light",0.012)
    for z in (0.35,1.65):
        box("iron strap",(0,-0.082,z),(0.90,0.035,0.09),"iron",0.009)
    box("handle",(0.32,-0.12,1.05),(0.11,0.10,0.10),"iron",0.02)


def column():
    for z, side, h in ((0.12,0.66,0.24),(0.31,0.52,0.14),
                       (2.69,0.52,0.14),(2.88,0.66,0.24)):
        box("molding",(0,0,z),(side,side,h),"stone_light",0.035)
    for i in range(7):
        box("shaft block",(0,0,0.38+(i+0.5)*0.32),(0.39,0.39,0.309),
            "stone" if i%3 else "stone_light",0.025)


def roof():
    # Two sloped solid panels. Width 3, depth 3; eaves at local z=0.
    for side in (-1,1):
        o = box("roof underlay",(side*0.75,0,0.60),(1.92,3,0.12),"wood",0.02)
        o.rotation_euler.y = side*math.atan2(1.2,1.5)
        # Individual tiles follow the slope and slightly overlap.
        for row in range(5):
            x = side*(0.15+0.30*row)
            for j in range(10):
                t = box("roof tile",(x,-1.35+j*0.30,1.2-0.8*abs(x)+0.085),
                        (0.40,0.295,0.09),"roof",0.016)
                t.rotation_euler.y = side*math.atan2(1.2,1.5)
    box("ridge",(0,0,1.29),(0.16,3,0.15),"roof",0.03)


def stairs():
    for i in range(6):
        h = (i+1)*0.18
        box("step",(0,-0.75+i*0.30,h/2),(1.5,0.30,h),"stone",0.022)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    ASSETS.clear()
    for k,v in PALETTE.items():
        MATS[k] = material(k,v)
    w = wall_sockets()
    register("wall_stone_3m","walls",(3,.39,3),w,wall)
    register("wall_timber_3m","walls",(3,.45,3),w,timber_wall)
    register("wall_window_3m","walls",(3,.39,3),w+[socket("window_1p2x1p35",(0,0,.9),(0,-1,0))],
             lambda: wall((1.2,.9,2.25)))
    register("wall_door_3m","walls",(3,.39,3),w+[socket("door_1p2x2p2",(0,0,0),(0,-1,0))],
             lambda: wall((1.2,0,2.2)))
    register("floor_3m","floors",(3,3,.22),[socket("base",(0,0,0),(0,0,-1)),
             socket("top",(0,0,.22),(0,0,1))]+[
             socket("floor_edge",p,n) for p,n in [
             ((-1.5,0,0),(-1,0,0)),((1.5,0,0),(1,0,0)),
             ((0,-1.5,0),(0,-1,0)),((0,1.5,0),(0,1,0))]],floor)
    register("fence_3m","fences",(3,.21,1.27),
             [socket("fence_edge",(-1.5,0,0),(-1,0,0)),socket("fence_edge",(1.5,0,0),(1,0,0))],fence)
    register("window_1p2x1p35","windows",(1.28,.44,1.35),
             [socket("window_1p2x1p35",(0,0,0),(0,1,0))],window)
    register("door_1p2x2p2","doors",(1.2,.32,2.2),
             [socket("door_1p2x2p2",(0,0,0),(0,1,0))],door)
    register("column_3m","structure",(.66,.66,3),
             [socket("base",(0,0,0),(0,0,-1)),socket("top",(0,0,3),(0,0,1))],column)
    register("roof_gable_3m","roofs",(3,3,1.37),
             [socket("base",(0,0,0),(0,0,-1))],roof)
    register("stairs_6","stairs",(1.5,1.8,1.08),
             [socket("base",(0,-.9,0),(0,-1,0)),socket("top",(0,.9,1.08),(0,1,0))],stairs)


def instance(asset_id, position, rotation=0):
    c = bpy.data.collections["BS_"+asset_id]
    o = bpy.data.objects.new("Preview_"+asset_id,None)
    bpy.context.scene.collection.objects.link(o)
    o.instance_type = "COLLECTION"
    o.instance_collection = c
    o.location = position
    o.rotation_euler.z = rotation
    return o


def validate():
    ids = set()
    for a in ASSETS:
        assert a["id"] not in ids
        ids.add(a["id"])
        assert min(a["dimensions_m"]) > 0
        c = bpy.data.collections[a["collection"]]
        meshes = [o for o in c.objects if o.type == "MESH"]
        assert len(meshes) == a["mesh_objects"] > 0
        for o in meshes:
            assert len(o.data.vertices) >= 4 and len(o.data.polygons) >= 4
            assert len(o.data.materials) > 0
            assert all(math.isfinite(v) for p in o.data.vertices for v in p.co)
        for s in a["sockets"]:
            assert abs(sum(v*v for v in s["normal"])-1) < 1e-6
    assert len(ids) == 11
    return {"assets":len(ids),"mesh_objects":sum(a["mesh_objects"] for a in ASSETS),
            "checks":"passed", "scope":"basic mesh/material/socket integrity only"}


def review_scene():
    # Gallery plus integrated facade to check matching openings visually.
    for i,a in enumerate(ASSETS):
        instance(a["id"],((i%4-1.5)*4.1,(i//4)*4.8,0))
    x,y = 0,-5
    instance("wall_window_3m",(x-1.5,y,0))
    instance("window_1p2x1p35",(x-1.5,y,.9))
    instance("wall_door_3m",(x+1.5,y,0))
    instance("door_1p2x2p2",(x+1.5,y,0))
    instance("column_3m",(x-3.15,y,0))
    instance("column_3m",(x+3.15,y,0))
    box("Studio ground",(0,3,-.13),(25,24,.20),"stone_dark",0.01)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new("Buildsona review world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.30,.35,.45,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .38
    for label,pos,power,size in (("Key",(-8,-10,14),4200,8),("Fill",(8,-2,9),2200,7),
                                  ("Rim",(2,12,12),3300,6)):
        bpy.ops.object.light_add(type="AREA",location=pos)
        o=bpy.context.object
        o.name=label
        o.data.energy=power
        o.data.shape="DISK"
        o.data.size=size
        o.rotation_euler=(Vector((0,3,1))-o.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add(location=(16,-23,21))
    cam=bpy.context.object
    cam.rotation_euler=(Vector((0,3,1))-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO"
    cam.data.ortho_scale=25
    scene.camera=cam


def main():
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="build/buildsona")
    p.add_argument("--render",action="store_true")
    args=p.parse_args(argv)
    out=Path(args.output).resolve()
    out.mkdir(parents=True,exist_ok=True)
    build()
    report=validate()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"buildsona_library.blend"))
    (out/"manifest.json").write_text(json.dumps({"version":VERSION,"units":"meters",
        "axes":"X width, Y depth, Z up","assets":ASSETS,"validation":report},indent=2)+"\n",encoding="utf-8")
    review_scene()
    bpy.context.scene.render.filepath=str(out/"review.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"buildsona_review.blend"))
    if args.render:
        bpy.ops.render.render(write_still=True)
    print("BUILDSONA",json.dumps(report))


if __name__ == "__main__":
    main()
