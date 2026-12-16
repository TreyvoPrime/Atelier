"""Local 3D set and shot review. Full sequences require a reviewed plan digest."""
import argparse
import json
from math import cos, sin, radians, pi
from pathlib import Path

import bpy
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None
    ImageDraw = None

from engine.spec import ROOT, read, asset_record
from studio.architecture import Kit, linear
from studio.direction import propose, validate, shot_camera, shot_ranges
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


def cast_characters(stage, characters, spec, plan=None):
    """Place rigged, cel-shaded production characters into the 3D environment."""
    from geometry.character import import_character
    from materials.cel import shade
    from production.assets import prepare

    from studio.integration import configure, ground, settle, cloth_motion, garment_physics
    integration = configure(stage, spec, plan or {})
    weather = json.loads(stage.get("atelier_atmosphere", "{}"))
    integration["wet"] = weather.get("wet", 0)
    transition = weather.get("transition") or {}
    if "wet" in transition.get("to", {}):
        integration["wet_keys"] = [(1, integration["wet"]), (transition["frame"], transition["to"]["wet"])]
    if not integration["enabled"]:
        integration = None
    style = read("styles/ink.json") | read("animation/finish.json")
    sun_obj = next((o for o in stage.objects if o.type == "LIGHT" and not o.hide_render and o.data.type == "SUN"), None)
    if sun_obj is not None:
        sun_dir = (sun_obj.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        light_dir = [sun_dir.x, sun_dir.y, sun_dir.z]
        sun_col = tuple(sun_obj.data.color)
    else:
        light_dir = [0.6, -0.5, 0.7]
        sun_col = (1.0, 0.96, 0.92)
    light_cfg = {
        "direction": light_dir,
        "tint": [0.88 + 0.12 * sun_col[0], 0.88 + 0.12 * sun_col[1], 0.88 + 0.12 * sun_col[2]],
    }

    for entry in characters:
        char_id = entry["id"]
        record = asset_record(char_id)
        height, bottom, anchor, roles = import_character(prepare(record), record)
        rig = next(obj for obj in stage.objects if obj.type == "ARMATURE" and obj.get("atelier_id") == record["id"])
        pos = list(entry.get("position", [0, 0, 0]))
        if entry.get("ground", abs(pos[2]) < 1e-4):
            floor = ground(stage, pos, integration["ground_search"] if integration else .48)
            if floor is not None:
                pos[2] = floor
        facing = entry.get("facing", 0)
        rig.location = (pos[0], pos[1], pos[2] - bottom)
        from mathutils import Quaternion
        bind_rotation = rig.matrix_basis.to_quaternion()
        rig.rotation_mode = "QUATERNION"
        rig.rotation_quaternion = Quaternion((0, 0, 1), radians(facing - record["front_degrees"])) @ bind_rotation
        bpy.context.view_layer.update()
        if integration and entry.get("ground", abs(entry.get("position", [0, 0, 0])[2]) < 1e-4):
            rig["foot_bindings"] = json.dumps(entry.get("feet", record.get("feet", {})))
            rig["placement_report"] = json.dumps(settle(stage, rig, integration))
        if integration:
            if entry.get("garments"):
                stage.frame_end = sum(round(shot["seconds"] * plan["fps"]) for shot in plan["shots"]) if plan and plan.get("shots") else stage.frame_end
                garment_physics(stage, rig, entry)
            if entry.get("cloth_motion", not entry.get("garments")):
                cloth_motion(stage, rig, entry, weather.get("wind", .3))
            bpy.context.view_layer.update()
        if entry.get("motion"):
            from studio.contact_motion import bake
            bake(stage, rig, entry["motion"])
        head_bone = rig.pose.bones[record["head"]]
        anchor = rig.matrix_world @ head_bone.head
        if integration:
            light_cfg["tint"] = [1, 1, 1]
        for mat, role in roles.items():
            mat["atelier_skip_stylize"] = True
            shade(mat, role, style, "three-tone", light_cfg, anchor, height, facing, integration)
        rig["director_head"] = record["head"]
        rig["role"] = "production character"


def pose(shot, stage, t, subject=None):
    eye, aim = Vector(shot["eye"]), Vector(shot["aim"])
    if shot["subject"]:
        subject = subject or stage.objects[shot["subject"]]
        origin = subject.matrix_world.translation
        if shot.get("anchor") == "head":
            origin = subject.matrix_world @ subject.pose.bones[subject.original["director_head"]].head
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


def action_camera_for(stage, shot, offset, fps, *, beat=None, profile=None, safe_zone_points=None):
    """Wave 2 hook: build Blender camera rig using studio.action_cinema_bpy."""
    from studio.action_cinema_bpy import apply_action_camera_rig_bpy
    return apply_action_camera_rig_bpy(
        stage,
        shot,
        offset,
        fps,
        beat=beat,
        profile=profile,
        safe_zone_points=safe_zone_points,
    )


def camera_for(stage, shot, offset, fps):
    from studio.action_cinema import ACTION_CAMERA_MOVES
    if shot.get("movement") in ACTION_CAMERA_MOVES:
        res = action_camera_for(stage, shot, offset, fps)
        return res["frames"]
    data = bpy.data.cameras.new(shot["id"])
    obj = bpy.data.objects.new(shot["id"],data)
    stage.collection.objects.link(obj)
    obj["shot_id"] = shot["id"]
    obj["revision"] = shot.get("revision", 1)
    data.type = shot.get("projection", "PERSP")
    data.ortho_scale = shot.get("ortho_scale", 6)
    data.clip_end = shot.get("far", 1000)
    data.clip_start = shot.get("near", .1)
    data.shift_y = shot.get("shift_y", 0)
    data.show_composition_thirds = True
    data.lens = shot["lens"]
    data.sensor_width = shot.get("sensor",36)
    data.shift_x = shot.get("shift",0)
    data.show_safe_areas = True
    data.dof.use_dof = "aperture" in shot
    data.dof.aperture_fstop = shot.get("aperture",5.6)
    count = round(shot["seconds"]*fps)
    previous = None
    graph = bpy.context.evaluated_depsgraph_get()
    subject = None
    if shot["subject"]:
        subject = next((o for o in stage.objects if o.type == "ARMATURE"
                        and o.get("atelier_id") == shot["subject"]), None)
        if subject is None:
            subject = stage.objects[shot["subject"]]
    rotation = None
    for index in range(count):
        t = index/max(1,count-1)
        if subject is not None:
            stage.frame_set(offset + index)
        eye,aim = pose(shot,stage,t,subject.evaluated_get(graph) if subject is not None else None)
        if (aim-eye).length < .001:
            raise ValueError("Camera intersects its target")
        if previous is not None and (eye-previous).length > .000001:
            hit, _, _, _, obstacle, _ = stage.ray_cast(
                graph, previous, (eye-previous).normalized(), distance=(eye-previous).length)
            if hit:
                raise ValueError(f"{shot['id']} crosses {obstacle.name} at frame {offset+index}")
        previous = eye
        obj.location = eye
        obj.rotation_euler = (aim-eye).to_track_quat("-Z","Y").to_euler()
        obj.rotation_euler.rotate_axis("Z",radians(shot.get("roll",0)))
        if rotation is not None:
            obj.rotation_euler.make_compatible(rotation)
        rotation = obj.rotation_euler.copy()
        obj.keyframe_insert("location",frame=offset+index)
        obj.keyframe_insert("rotation_euler",frame=offset+index)
        focus = shot.get("focus", (aim-eye).length) + shot.get("focus_shift",0)*t
        if focus <= 0:
            raise ValueError("Focus distance must stay positive")
        data.dof.focus_distance = focus
        data.dof.keyframe_insert("focus_distance",frame=offset+index)
    marker = stage.timeline_markers.new(shot["id"],frame=offset)
    marker.camera = obj
    return count


def bind_shots(stage, plan):
    validate(plan)
    if any(marker.camera for marker in stage.timeline_markers):
        raise ValueError("Bind shots on a fresh stage to preserve existing camera cuts")
    stage["director_version"] = 2
    stage["director_plan"] = json.dumps(plan, sort_keys=True)
    stage.render.fps = plan["fps"]
    for shot, start, end in shot_ranges(plan):
        camera_for(stage, shot, start, plan["fps"])
        camera = shot_camera(stage, shot["id"])
        camera["start_frame"], camera["end_frame"] = start, end
    stage.frame_end = end
    stage.camera = shot_camera(stage, plan["shots"][0]["id"])
    stage.frame_set(1)


def build(spec, plan, output, base=ROOT, *, quality="preview", blockout=False, profile=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = bpy.context.scene
    if profile is not None and not blockout:
        from studio.graphics_engine import configure_render_engine
        configure_render_engine(stage, profile, tier=quality)
    else:
        stage.render.engine = "BLENDER_EEVEE_NEXT"
        stage.view_settings.view_transform = "AgX"
        stage.view_settings.look = "AgX - Medium High Contrast" if not blockout else "None"
        if quality == "final":
            stage.render.resolution_x, stage.render.resolution_y = 1280, 720
            stage.eevee.taa_render_samples = 32
        else:
            stage.render.resolution_x, stage.render.resolution_y = 480, 270
            stage.eevee.taa_render_samples = 6
    stage.render.fps = plan["fps"]
    stage.render.resolution_percentage = 100
    parcels = layout(spec)
    use_dressing = bool(plan.get("dress")) and not blockout
    Kit(spec, stylized=not blockout, quality=quality).build(parcels, skip_orchard=use_dressing)
    if use_dressing:
        from studio.dressing import dress_settlement
        dressing_stats = dress_settlement(stage, spec, parcels, quality=quality, stylize=True)
        (output / "dressing.json").write_text(json.dumps(dressing_stats, indent=2))
    if plan.get("asset_recipe"):
        from studio.rose_assets import add_assets
        atm = plan.get("atmosphere", {}) if isinstance(plan.get("atmosphere"), dict) else {}
        wind_strength = atm.get("wind", 0.35) if not blockout else 0.0
        total_frames = sum(round(s["seconds"] * plan["fps"]) for s in plan["shots"])
        assets = add_assets(
            stage,
            plan["asset_recipe"],
            base,
            stylize=not blockout,
            quality=quality,
            wind_strength=wind_strength,
            frame_count=total_frames,
            fps=plan["fps"],
        )
        (output/"asset-sources.json").write_text(json.dumps(assets, indent=2))
    if plan.get("medieval_materials") and not blockout:
        from studio.medieval_materials import apply_medieval_pack
        assignments = plan["medieval_materials"]
        apply_medieval_pack(stage, None if assignments is True else assignments, quality=quality)
    if profile is not None and not blockout:
        from studio.material_studio import apply_profile_to_scene_materials
        apply_profile_to_scene_materials(profile, quality=quality)
    if "atmosphere" in plan:
        from studio.atmosphere import apply
        apply(stage,plan["atmosphere"],base)
    else:
        sky(spec)
    if plan.get("blocking"):
        cast(plan["blocking"])
    if plan.get("characters"):
        cast_characters(stage, plan["characters"], spec, plan)
    bpy.context.view_layer.update()
    bind_shots(stage, plan)
    if plan.get("lighting_mode") and not blockout:
        from studio.lighting_director import LightingDirector
        LightingDirector(stage).build_rig("StageRig", mode=plan["lighting_mode"], profile=profile, camera=stage.camera)
    if profile is not None and not blockout:
        from studio.post_process import apply_post_processing
        apply_post_processing(stage, profile, camera=stage.camera)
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
    stage.camera = shot_camera(stage, shot["id"])
    bpy.context.view_layer.update()
    stage.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    result = {"shot":shot["id"], "frame":number, "subjects":{}}
    for obj in stage.objects:
        role = obj.get("role")
        if role not in ("unrigged blocking study", "production character"):
            continue
        children = [c for c in obj.children if c.type == "MESH"] or [obj]
        points = [world_to_camera_view(stage,stage.camera,child.matrix_world @ Vector(corner))
                  for child in children for corner in child.bound_box]
        result["subjects"][obj.name] = {"headroom":round(1-max(p.y for p in points),3),
                                        "horizontal":[round(min(p.x for p in points),3),round(max(p.x for p in points),3)],
                                        "behind_camera":all(p.z<0 for p in points)}
        if role == "production character" and points:
            from studio.integration import light_review
            bounds = (min(p.x for p in points), min(p.y for p in points),
                      max(p.x for p in points), max(p.y for p in points))
            result["subjects"][obj.name]["light_review"] = light_review(path, bounds)
    return result




def build_ai_conditioning_manifest(stage, plan, output, *, scene_intent=None, intensity_plan=None, exr_root=None):
    """Emit per-shot AI video conditioning manifest combining camera, characters, beats & EXR pass paths."""
    fps = int(plan.get("fps", 24))
    shots_out = []
    intensity_effects = (intensity_plan or {}).get("layers", {}).get("effects", [])
    beats = getattr(scene_intent, "emotional_beats", []) if scene_intent else []

    for idx, (shot, start, end) in enumerate(shot_ranges(plan)):
        cam = shot_camera(stage, shot["id"])
        active_chars = [
            obj.get("atelier_id")
            for obj in stage.objects
            if obj.type == "ARMATURE" and obj.get("atelier_id")
        ]
        face_mats = [
            m.name for m in bpy.data.materials
            if m.get("atelier_character_material") in ("face", "eye", "skin", "ink")
        ]
        peak_frames = [
            int(fx["peak"]) for fx in intensity_effects
            if start <= int(fx.get("peak", -1)) <= end
        ]
        beat_meta = None
        if idx < len(beats):
            b = beats[idx]
            beat_meta = {
                "beat_id": b.beat_id,
                "purpose": b.purpose,
                "emotion_arc": [b.start_emotion, b.end_emotion],
                "camera_emphasis": b.camera_emphasis,
            }

        shots_out.append({
            "shot_id": shot["id"],
            "frame_range": [start, end],
            "fps": fps,
            "cadence_step": int(shot.get("step_frames", 2)),
            "camera": {
                "lens_mm": round(cam.data.lens, 2),
                "sensor_mm": round(cam.data.sensor_width, 2),
                "movement": shot.get("movement", "static"),
                "dof_enabled": bool(cam.data.dof.use_dof),
            },
            "characters": active_chars,
            "cryptomatte_face_materials": face_mats,
            "impact_peak_frames": peak_frames,
            "emotional_beat": beat_meta,
            "conditioning_passes": {
                "exr_dir": str(Path(exr_root) / shot["id"] / "exr") if exr_root else None,
                "channels": ["Combined", "Depth", "Mist", "Normal", "Vector", "Albedo", "Emit", "CryptoMaterial00"],
            },
        })

    manifest = {
        "schema_version": "1.0",
        "plan_revision": stage.get("plan_revision"),
        "resolution": [stage.render.resolution_x, stage.render.resolution_y],
        "fps": fps,
        "shots": shots_out,
    }
    dest = Path(output) / "ai_manifest.json"
    dest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("brief",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--quality", choices=("preview", "final"), default="preview")
    parser.add_argument("--blockout", action="store_true")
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
    for key in ("asset_recipe", "dress", "characters", "lighting_mode", "medieval_materials", "integration"):
        if key in brief:
            plan[key] = brief[key]
    profile = None
    if brief.get("art_direction"):
        from studio.art_direction import resolve_profile
        profile = resolve_profile(brief["art_direction"], base_dir=args.brief.parent)
    if "atmosphere" in brief:
        from studio.atmosphere import direct, resolve
        recipe = brief["atmosphere"]
        plan["atmosphere"] = resolve(direct(recipe) if isinstance(recipe,str) else recipe)
    plan["world"] = spec
    audit = {"continuity":validate(plan), "panels":[]}
    output = args.output.resolve()
    output.mkdir(parents=True)
    (output/"plan.json").write_text(json.dumps(plan,indent=2))
    stage = build(spec, plan, output, args.brief.parent, quality=args.quality, blockout=args.blockout, profile=profile)
    tile_w = stage.render.resolution_x
    tile_h = stage.render.resolution_y
    footer = 38
    sheet = Image.new("RGB",(tile_w*2,(tile_h+footer)*((len(plan["shots"])+1)//2)),"#201f25")
    draw = ImageDraw.Draw(sheet)
    offset = 1
    rendered_paths = []
    for index, shot in enumerate(plan["shots"]):
        count = round(shot["seconds"]*plan["fps"])
        path = output/(shot["id"]+".png")
        rendered_paths.append(path)
        audit["panels"].append(panel(stage,shot,offset+count//2,path))
        x, y = index%2*tile_w, index//2*(tile_h+footer)
        with Image.open(path) as im:
            sheet.paste(im,(x,y))
        draw.text((x+10,y+tile_h+6),f"{shot['id']}  /  {shot['seconds']}s   {shot['purpose']}",fill="white")
        offset += count
    sheet.save(output/"board.jpg",quality=94)
    (output/"audit.json").write_text(json.dumps(audit,indent=2))
    from studio.inspector import inspect_stage
    inspection = inspect_stage(stage, rendered_paths, quality=args.quality, profile=profile)
    (output/"inspection.json").write_text(json.dumps(inspection,indent=2))
    build_ai_conditioning_manifest(stage, plan, output)
    from studio.execution import record_board
    record_board(output, plan, inspection, args.blockout)
    print("Draft",fingerprint(plan), "passed=" + str(inspection["passed"]))


if __name__ == "__main__":
    main()
