"""Local 3D set and shot review. Full sequences require a reviewed plan digest."""
import argparse
import json
from math import cos, sin, radians, pi
from pathlib import Path

import bpy
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view
from PIL import Image, ImageDraw

from engine.spec import ROOT, read
from studio.architecture import Kit, linear
from studio.direction import propose, validate
from studio.world import fingerprint, layout, check_locks, sample_references


def sky(spec):
    scene = bpy.context.scene
    afternoon = (spec["hour"] - 12)*pi/12
    daylight = max(.03, cos(afternoon))
    overcast = spec["weather"] in ("overcast","rain","fog")
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*linear("b8bec6" if overcast else "a1c7e6"),1)
    bg.inputs["Strength"].default_value = .32+.67*daylight
    sun = bpy.data.lights.new("Sun","SUN")
    sun.energy = (.95 if overcast else 3.8)*daylight**.55
    sun.color = (1,.69+.31*daylight,.47+.53*daylight)
    sun.angle = radians(9 if overcast else 3)
    obj = bpy.data.objects.new("Sun",sun)
    scene.collection.objects.link(obj)
    obj.rotation_euler = Vector((sin(afternoon),.55,-daylight)).to_track_quat("-Z","Y").to_euler()
    if spec["weather"] == "fog":
        tree = scene.world.node_tree
        fog = tree.nodes.new("ShaderNodeVolumeScatter")
        fog.inputs["Density"].default_value = .008
        tree.links.new(fog.outputs[0],tree.nodes["World Output"].inputs["Volume"])


def cast(blocking):
    for name, entry in blocking.items():
        if name not in read("productions/roses/project.json")["characters"]:
            raise ValueError("Unknown character ID")
        source = ROOT / "build/rose-heads-v2" / (name+".blend")
        with bpy.data.libraries.load(str(source), link=False) as (src,dst):
            dst.objects = [key for key in src.objects if key.startswith(name+" | ")]
        if not dst.objects:
            raise ValueError(f"Missing meshes for {name}")
        anchor = bpy.data.objects.new(name,None)
        bpy.context.scene.collection.objects.link(anchor)
        anchor.location = entry["position"]
        anchor.rotation_euler.z = radians(entry["facing"])
        floor = min(c[2] for obj in dst.objects for c in obj.bound_box)
        for obj in dst.objects:
            bpy.context.scene.collection.objects.link(obj)
            obj.parent = anchor
            obj.location.z -= floor
        anchor["role"] = "unrigged blocking study"


def pose(shot, stage, t):
    eye, aim = Vector(shot["eye"]), Vector(shot["aim"])
    if shot["subject"]:
        origin = stage.objects[shot["subject"]].matrix_world.translation
        eye += origin
        aim += origin
    t = t*t*(3-2*t)
    move = shot["movement"]
    delta = shot.get("distance",.5)
    along = (aim-eye).normalized()
    right = along.cross(Vector((0,0,1))).normalized()
    if move in ("push","pull"):
        eye += along*delta*t*(1 if move=="push" else -1)
    elif move in ("crane","pedestal"):
        eye.z += t*delta
        if move=="pedestal":
            aim.z += t*delta
    elif move in ("truck","track"):
        eye += right*delta*t
        if move=="track":
            aim += right*delta*t
    elif move=="orbit":
        offset = eye-aim
        offset.rotate(Euler((0,0,radians(delta)*t)))
        eye = aim+offset
    elif move=="pan":
        aim += right*delta*t
    elif move=="tilt":
        aim.z += delta*t
    return eye,aim


def camera_for(stage, shot, offset, fps):
    data = bpy.data.cameras.new(shot["id"])
    obj = bpy.data.objects.new(shot["id"],data)
    stage.collection.objects.link(obj)
    data.lens = shot["lens"]
    data.sensor_width = shot.get("sensor",36)
    data.shift_x = shot.get("shift",0)
    data.show_safe_areas = True
    data.dof.use_dof = "aperture" in shot
    data.dof.aperture_fstop = shot.get("aperture",5.6)
    count = round(shot["seconds"]*fps)
    previous = None
    graph = bpy.context.evaluated_depsgraph_get()
    for index in range(count):
        t = index/max(1,count-1)
        eye,aim = pose(shot,stage,t)
        if previous is not None and (eye-previous).length > .000001:
            hit, _, _, _, obstacle, _ = stage.ray_cast(
                graph, previous, (eye-previous).normalized(), distance=(eye-previous).length)
            if hit:
                raise ValueError(f"{shot['id']} crosses {obstacle.name} at frame {offset+index}")
        previous = eye
        obj.location = eye
        obj.rotation_euler = (aim-eye).to_track_quat("-Z","Y").to_euler()
        obj.rotation_euler.rotate_axis("Z",radians(shot.get("roll",0)))
        obj.keyframe_insert("location",frame=offset+index)
        obj.keyframe_insert("rotation_euler",frame=offset+index)
        data.dof.focus_distance = (aim-eye).length + shot.get("focus_shift",0)*t
        data.dof.keyframe_insert("focus_distance",frame=offset+index)
    marker = stage.timeline_markers.new(shot["id"],frame=offset)
    marker.camera = obj
    return count


def build(spec, plan, output, base=ROOT):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = bpy.context.scene
    stage.render.engine = "BLENDER_EEVEE_NEXT"
    stage.view_settings.view_transform = "AgX"
    stage.view_settings.look = "AgX - Medium High Contrast"
    stage.render.fps = plan["fps"]
    stage.render.resolution_x, stage.render.resolution_y = 480,270
    stage.render.resolution_percentage = 100
    stage.eevee.taa_render_samples = 6
    parcels = layout(spec)
    Kit(spec).build(parcels)
    if "atmosphere" in plan:
        from studio.atmosphere import apply
        apply(stage,plan["atmosphere"],base)
    else:
        sky(spec)
    cast(plan["blocking"])
    bpy.context.view_layer.update()
    offset = 1
    for shot in plan["shots"]:
        offset += camera_for(stage, shot, offset, plan["fps"])
    stage.frame_end = offset-1
    stage.camera = stage.objects[plan["shots"][0]["id"]]
    stage.frame_set(1)
    stage["world_revision"] = parcels["source"]
    stage["plan_revision"] = fingerprint(plan)
    stage["location"] = spec["id"]
    stage["status"] = "draft"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(output/"stage.blend"),compress=True)
    (output/"layout.json").write_text(json.dumps(parcels,indent=2))
    return stage


def panel(stage, shot, number, path):
    stage.frame_set(number)
    stage.camera = stage.objects[shot["id"]]
    bpy.context.view_layer.update()
    stage.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    result = {"shot":shot["id"], "frame":number, "subjects":{}}
    for obj in stage.objects:
        if obj.get("role") != "unrigged blocking study":
            continue
        points = [world_to_camera_view(stage,stage.camera,child.matrix_world @ Vector(corner))
                  for child in obj.children for corner in child.bound_box]
        result["subjects"][obj.name] = {"headroom":round(1-max(p.y for p in points),3),
                                        "horizontal":[round(min(p.x for p in points),3),round(max(p.x for p in points),3)],
                                        "behind_camera":all(p.z<0 for p in points)}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("brief",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    brief = json.loads(args.brief.read_text(encoding="utf-8-sig"))
    if brief["location"] not in ("lakstin","radawn"):
        parser.error("Unregistered location")
    spec = read(f"productions/roses/{brief['location']}.json")
    if "world" in brief:
        candidate = {**spec, **brief["world"]}
        check_locks(spec, candidate)
        spec = candidate
    if brief.get("references"):
        spec = sample_references(spec, brief["references"], args.brief.parent)
    plan = brief if "shots" in brief else propose(brief,read("cinematography/coverage.json"))
    if "atmosphere" in brief:
        from studio.atmosphere import direct, resolve
        recipe = brief["atmosphere"]
        plan["atmosphere"] = resolve(direct(recipe) if isinstance(recipe,str) else recipe)
    plan["world"] = spec
    audit = {"continuity":validate(plan), "panels":[]}
    output = args.output.resolve()
    output.mkdir(parents=True)
    (output/"plan.json").write_text(json.dumps(plan,indent=2))
    stage = build(spec, plan, output, args.brief.parent)
    sheet = Image.new("RGB",(960,308*((len(plan["shots"])+1)//2)),"#201f25")
    draw = ImageDraw.Draw(sheet)
    offset = 1
    for index, shot in enumerate(plan["shots"]):
        count = round(shot["seconds"]*plan["fps"])
        path = output/(shot["id"]+".png")
        audit["panels"].append(panel(stage,shot,offset+count//2,path))
        x, y = index%2*480, index//2*308
        with Image.open(path) as im:
            sheet.paste(im,(x,y))
        draw.text((x+10,y+276),f"{shot['id']}  /  {shot['seconds']}s   {shot['purpose']}",fill="white")
        offset += count
    sheet.save(output/"board.jpg",quality=94)
    (output/"audit.json").write_text(json.dumps(audit,indent=2))
    print("Draft",fingerprint(plan))


if __name__ == "__main__":
    main()
