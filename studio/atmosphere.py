"""Editable Eevee atmosphere layers for persistent Blender stages."""
import argparse
import json
from math import cos, pi, sin, radians, isfinite
from pathlib import Path
from random import Random
import re

from engine.spec import read, digest, validate_record

DEFAULT = dict(hour=12, cloud=.08, fog=0, wet=0, snow=0, wind=.3,
               exposure=0, temperature=6500, moon=.8, particle="none", quality="preview", interior=False)
RANGES = dict(hour=(0,24), cloud=(0,1), fog=(0,.15), wet=(0,1), snow=(0,1),
              wind=(-8,8), exposure=(-4,4), temperature=(2500,9500), moon=(0,1))
PARTICLES = {"none", "rain", "snow", "dust", "leaves", "petals"}
QUALITY = {"draft": (12, 96), "preview": (24, 384), "detail": (64, 1200),
           "production": (48, 864), "cinematic": (96, 1800)}


def spatial_settings(values):
    for name, default, low, high in (
        ("origin", (0, 0, 0), -100000, 100000),
        ("fog_extent", (120, 120, 12.2), .1, 10000),
        ("particle_extent", (26, 24, 16), .1, 1000),
    ):
        components = values.get(name, default)
        if (not isinstance(components, (list, tuple)) or len(components) != 3
                or any(type(v) not in (int, float) or not low <= v <= high for v in components)):
            raise ValueError(f"Invalid {name}")
    for name, low, high in (("seed", 0, 2**32-1), ("particle_count", 0, 5000)):
        if name in values and (type(values[name]) is not int or not low <= values[name] <= high):
            raise ValueError(f"Invalid {name}")
    if type(values.get("layered_fog", False)) is not bool:
        raise ValueError("Invalid layered_fog")


def direct(text):
    """Translate a controlled English vocabulary into an editable recipe."""
    text = text.lower()
    rules = [
        ("candle|fireplace|lantern", "candlelit"), ("snow|winter", "winter"),
        ("rain|storm", "rainstorm"), ("mist|fog", "mist"),
        ("sunrise|early morning", "sunrise"), ("overcast", "overcast"),
        ("sunset|golden hour", "golden_hour"), ("silhouette", "silhouette"),
        ("moon|night", "moonlit"), ("midday|clear sky", "midday"),
    ]
    preset = next((name for pattern,name in rules if re.search(pattern,text)), None)
    result = {"preset":preset} if preset else {}
    for pattern, key, value in [
        ("wet street|wet ground", "wet", .72), ("gentle wind", "wind", .5),
        ("muted", "exposure", -.25), ("drifting fog", "fog", .02),
        ("falling leaves", "particle", "leaves"), ("petals", "particle", "petals"),
        ("dust", "particle", "dust"),
    ]:
        if re.search(pattern,text):
            result[key] = value
    if not result:
        raise ValueError("No supported atmosphere cue found")
    return result


def resolve(recipe):
    values = dict(recipe)
    preset = values.pop("preset", None)
    if preset:
        values = {**read("cinematography/atmosphere.json")[preset], **values}
    unknown = values.keys() - DEFAULT.keys() - {"fixtures","transition","hdri","origin","fog_extent","particle_extent",
                                                       "seed","particle_count","layered_fog"}
    if unknown:
        raise ValueError(f"Unknown atmosphere fields: {sorted(unknown)}")
    result = {**DEFAULT, **values}
    for key,(low,high) in RANGES.items():
        value = result[key]
        if type(value) not in (float,int) or not isfinite(value) or not low <= value <= high:
            raise ValueError(f"Invalid atmosphere value for {key}")
    if result["particle"] not in PARTICLES or result["quality"] not in QUALITY:
        raise ValueError("Invalid particle or quality")
    spatial_settings(result)
    return result


def apply(scene, recipe, base):
    import bpy
    from mathutils import Vector
    from studio.architecture import linear
    settings = resolve(recipe)
    if scene.get("atelier_atmosphere"):
        raise ValueError("Start from a stage without an atmosphere layer")
    transition = settings.get("transition")
    endpoints = [(1,settings)]
    if transition:
        end = transition["frame"]
        changes = transition["to"]
        if type(end) is not int or end <= 1 or changes.keys() - RANGES.keys():
            raise ValueError("Transition needs an end frame and numeric atmosphere changes")
        endpoints.append((end,resolve({**settings,**changes})))
    if scene.render.engine != "BLENDER_EEVEE_NEXT":
        raise ValueError("The atmosphere layer requires an Eevee stage")
    group = bpy.data.collections.new("Atelier Atmosphere")
    scene.collection.children.link(group)
    volume_samples, default_particle_count = QUALITY[settings["quality"]]
    scene.eevee.volumetric_samples = volume_samples
    scene["atelier_atmosphere"] = json.dumps(settings)
    for obj in scene.objects:
        if obj.type == "LIGHT" and obj.name == "Sun":
            obj.hide_render = True

    def object_(name, data, location):
        obj = bpy.data.objects.new(name,data)
        group.objects.link(obj)
        obj.location = location
        return obj

    def light(name, kind, location, aim, color, energy, size):
        data = bpy.data.lights.new(name,kind)
        data.color, data.energy = color, energy
        if kind == "AREA":
            data.size = size
        elif kind in {"POINT","SPOT"}:
            data.shadow_soft_size = size
        obj = object_(name,data,location)
        obj.rotation_euler = Vector(aim).to_track_quat("-Z","Y").to_euler()
        return obj

    scene.world = bpy.data.worlds.new("Atelier Sky")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    nodes, links = tree.nodes, tree.links
    ambient = nodes["Background"]
    visible = nodes.new("ShaderNodeBackground")
    direction = nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    mapping = nodes.new("ShaderNodeVectorMath")
    mapping.operation = "ADD"
    links.new(direction,mapping.inputs[0])
    clouds = nodes.new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 6
    links.new(mapping.outputs[0],clouds.inputs["Vector"])
    edge = nodes.new("ShaderNodeMath")
    edge.operation = "GREATER_THAN"
    links.new(clouds.outputs["Fac"],edge.inputs[0])
    tint = nodes.new("ShaderNodeMixRGB")
    links.new(edge.outputs[0],tint.inputs[0])
    stars = nodes.new("ShaderNodeTexVoronoi")
    stars.inputs["Scale"].default_value = 72
    links.new(direction,stars.inputs["Vector"])
    points = nodes.new("ShaderNodeMath")
    points.operation = "LESS_THAN"
    links.new(stars.outputs["Distance"],points.inputs[0])
    moon = nodes.new("ShaderNodeVectorMath")
    moon.operation = "DISTANCE"
    moon.inputs[1].default_value = (.131,.923,.362)
    links.new(direction,moon.inputs[0])
    disk = nodes.new("ShaderNodeMath")
    disk.operation = "LESS_THAN"
    links.new(moon.outputs["Value"],disk.inputs[0])
    phase = nodes.new("ShaderNodeVectorMath")
    phase.operation = "DISTANCE"
    links.new(direction,phase.inputs[0])
    mask = nodes.new("ShaderNodeMath")
    mask.operation = "GREATER_THAN"
    mask.inputs[1].default_value = .035
    links.new(phase.outputs["Value"],mask.inputs[0])
    crescent = nodes.new("ShaderNodeMath")
    crescent.operation = "MULTIPLY"
    links.new(disk.outputs[0],crescent.inputs[0])
    links.new(mask.outputs[0],crescent.inputs[1])
    celestial = nodes.new("ShaderNodeMath")
    celestial.operation = "MAXIMUM"
    links.new(points.outputs[0],celestial.inputs[0])
    links.new(crescent.outputs[0],celestial.inputs[1])
    sky_color = nodes.new("ShaderNodeMixRGB")
    sky_color.inputs[2].default_value = (.72,.82,1,1)
    links.new(celestial.outputs[0],sky_color.inputs[0])
    links.new(tint.outputs[0],sky_color.inputs[1])
    links.new(sky_color.outputs[0],visible.inputs[0])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"],mix.inputs[0])
    links.new(ambient.outputs[0],mix.inputs[1])
    links.new(visible.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes["World Output"].inputs["Surface"])
    if hdr := settings.get("hdri"):
        record = validate_record(hdr["record"])
        path = (base / hdr["file"]).resolve()
        if not path.is_relative_to(base.resolve()) or path.suffix.lower() not in (".hdr",".exr") or digest(path) != record["sha256"]:
            raise ValueError("HDRI path or digest mismatch")
        texture = nodes.new("ShaderNodeTexEnvironment")
        texture.image = bpy.data.images.load(str(path))
        texture.image.pack()
        links.new(texture.outputs[0],ambient.inputs[0])

    sun = light("Atmosphere Key","SUN",(0,0,0),(0,1,-1),(1,1,1),1,0)
    origin = Vector(settings.get("origin",(0,0,0)))
    if settings["interior"]:
        light("Candle bounce","POINT",origin+Vector((0,0,1.4)),(0,0,-1),(1,.34,.09),38,.12)
    for fixture in settings.get("fixtures",[]):
        kind = fixture["kind"]
        color, power, size, source = {
            "window":((.68,.8,1),500,1.5,"AREA"),
            "candle":((1,.36,.11),24,.08,"POINT"),
            "lantern":((1,.61,.27),90,.18,"POINT"),
            "fireplace":((1,.29,.08),300,.42,"POINT"),
            "rim":((.55,.71,1),350,1.2,"AREA"),
            "shaft":((1,.82,.58),1100,.08,"SPOT"),
        }[kind]
        lamp = light(kind.title(),source,fixture["position"],fixture.get("direction",(0,0,-1)),
                     color,fixture.get("power",power),size)
        if kind in {"fireplace","candle"}:
            driver = lamp.data.driver_add("energy").driver
            driver.expression = f"{lamp.data.energy}*(1+0.07*sin(frame*.83)+0.03*sin(frame*2.17))"

    def material(name):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        return mat

    def mesh_object(name, verts, faces, mat, location):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(mat)
        return object_(name,mesh,location)

    fog = material("Atmospheric scattering")
    fog.node_tree.nodes.remove(fog.node_tree.nodes["Principled BSDF"])
    volume = fog.node_tree.nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Anisotropy"].default_value = .38
    volume.inputs["Emission Color"].default_value = (.49,.64,.84,1)
    fog.node_tree.links.new(volume.outputs[0],fog.node_tree.nodes["Material Output"].inputs["Volume"])
    density = volume.inputs["Density"]
    if settings.get("layered_fog", False):
        nodes, links = fog.node_tree.nodes, fog.node_tree.links
        coords = nodes.new("ShaderNodeTexCoord").outputs["Generated"]
        height = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coords, height.inputs[0])
        falloff = nodes.new("ShaderNodeMapRange")
        falloff.inputs["To Min"].default_value = 1.0
        falloff.inputs["To Max"].default_value = 0.0
        links.new(height.outputs["Z"], falloff.inputs["Value"])
        texture = nodes.new("ShaderNodeTexNoise")
        texture.inputs["Scale"].default_value = 4.0
        links.new(coords, texture.inputs["Vector"])
        strata = nodes.new("ShaderNodeMath")
        strata.operation = "MULTIPLY"
        links.new(falloff.outputs[0], strata.inputs[0])
        links.new(texture.outputs["Fac"], strata.inputs[1])
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        links.new(strata.outputs[0], strength.inputs[0])
        links.new(strength.outputs[0], density)
        density = strength.inputs[1]
    if any(value["fog"] for _, value in endpoints):
        w, d, h = settings.get("fog_extent", (120, 120, 12.2))
        verts = [(x*w/2, y*d/2, z) for z in (-.2, h-.2)
                 for x, y in [(-1,-1), (1,-1), (1,1), (-1,1)]]
        mesh_object("Low atmosphere", verts,
                    [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
                    fog, origin)

    surfaces = []
    for name in ("ground","road","roof","slate","stone","leaf","wood"):
        mat = bpy.data.materials.get(name)
        if not mat:
            continue
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        if shader:
            surfaces.append((shader,tuple(mat.diffuse_color),name))

    scene.use_nodes = True
    comp = scene.node_tree
    output = next((node for node in comp.nodes if node.type == "COMPOSITE"),None)
    if output is None:
        output = comp.nodes.new("CompositorNodeComposite")
    socket = output.inputs["Image"]
    upstream = socket.links[0].from_socket if socket.is_linked else comp.nodes.new("CompositorNodeRLayers").outputs["Image"]
    grade = comp.nodes.new("CompositorNodeExposure")
    comp.links.new(upstream,grade.inputs["Image"])
    comp.links.new(grade.outputs[0],socket)

    def key(socket, value, frame):
        socket.default_value = value
        socket.keyframe_insert("default_value",frame=frame)

    for frame,state in endpoints:
        scene["atmosphere_wind"] = state["wind"]
        scene.keyframe_insert(data_path='["atmosphere_wind"]',frame=frame)
        angle = (state["hour"]-12)*pi/12
        day = cos(angle)
        sun.rotation_euler = Vector((sin(angle),.48,-max(.18,day) if day > 0 else .55)).to_track_quat("-Z","Y").to_euler()
        sun.keyframe_insert("rotation_euler",frame=frame)
        warmth = (6500-state["temperature"])/4000
        base_color = (1,.57+.4*day,.30+.65*day) if day>0 else (.48,.65,1)
        sun.data.color = tuple(max(.05,min(1,c+shift*warmth))
                               for c,shift in zip(base_color,(.22,.05,-.32)))
        sun.data.energy = ((.16+3.3*day**.55)*(1-.79*state["cloud"]) if day>0
                           else .62*state["moon"]*(1-.75*state["cloud"]))
        if state["interior"]:
            sun.data.energy *= .16
        sun.data.angle = radians(2+14*state["cloud"])
        for prop in ("color","energy","angle"):
            sun.data.keyframe_insert(prop,frame=frame)
        sky = "a8cce9" if day>.38 else "f4ad85" if day>-.12 else "172746"
        key(tint.inputs[1],(*linear(sky),1),frame)
        key(tint.inputs[2],(*linear("c1c7cf" if day>0 else "333d56"),1),frame)
        visible_night = day < -.12
        key(points.inputs[1],.065*(1-state["cloud"]) if visible_night else 0,frame)
        key(disk.inputs[1],.035 if visible_night and state["moon"] else 0,frame)
        key(phase.inputs[1],(.131+.075*state["moon"],.923,.362),frame)
        key(edge.inputs[1],.83-.45*state["cloud"],frame)
        key(ambient.inputs[0],(*linear("a4b9d4" if day>0 else "36466e"),1),frame)
        key(ambient.inputs[1],.32+.55*max(0,day),frame)
        key(density,state["fog"],frame)
        key(volume.inputs["Emission Strength"],state["fog"]*.12,frame)
        key(grade.inputs["Exposure"],state["exposure"],frame)
        for shader,color,name in surfaces:
            wet = state["wet"]
            snow = state["snow"]*.86 if name in ("ground","roof","slate","leaf") else state["snow"]*.33
            result = tuple(c*(1-.45*wet)*(1-snow)+s*snow for c,s in zip(color,linear("e2edfb")))
            key(shader.inputs["Base Color"],(*result,1),frame)
            key(shader.inputs["Roughness"],.93-.65*wet*(1-snow),frame)

    if settings["particle"] == "rain":
        for shader,_,name in surfaces:
            if name != "road":
                continue
            nodes = shader.id_data.nodes
            wave = nodes.new("ShaderNodeTexVoronoi")
            wave.inputs["Scale"].default_value = 180
            rings = nodes.new("ShaderNodeMath")
            rings.operation = "PINGPONG"
            wave.id_data.links.new(wave.outputs["Distance"],rings.inputs[0])
            motion = rings.inputs[1].driver_add("default_value").driver
            motion.expression = ".13 + .045*sin(frame*.8)"
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Distance"].default_value = .012
            wave.id_data.links.new(rings.outputs[0],bump.inputs["Height"])
            wave.id_data.links.new(bump.outputs[0],shader.inputs["Normal"])
            for frame,state in endpoints:
                key(bump.inputs["Strength"],state["wet"]*.25,frame)

    try:
        from terrain.weather import apply_atmosphere_weather
        apply_atmosphere_weather(scene, settings, endpoints)
    except Exception:
        pass

    def wind_driver(curve, expression):
        driver = curve.driver
        variable = driver.variables.new()
        variable.name = "wind"
        variable.targets[0].id_type = "SCENE"
        variable.targets[0].id = scene
        variable.targets[0].data_path = '["atmosphere_wind"]'
        driver.expression = expression

    wind_driver(mapping.inputs[1].driver_add("default_value",0),"frame*wind*.0013")
    for obj in list(scene.objects):
        amplitude = obj.get("atelier_wind")
        if amplitude is None and obj.name.startswith(("Crown","Pennant pleat")):
            amplitude = .045
        if isinstance(amplitude,(int,float)) and isfinite(amplitude):
            wind_driver(obj.driver_add("delta_location",1),
                        f"wind*{amplitude}*sin(frame*.14+{obj.location.x})")

    particle = settings["particle"]
    if particle != "none":
        rng = Random(settings.get("seed", 711))
        mat = material(particle.title())
        shader = mat.node_tree.nodes["Principled BSDF"]
        color = {"rain":(.47,.63,.79),"snow":(.92,.97,1),"dust":(.65,.48,.29),
                 "petals":(.9,.34,.43),"leaves":(.54,.26,.06)}[particle]
        shader.inputs["Base Color"].default_value = (*color,1)
        shader.inputs["Emission Color"].default_value = (*color,1)
        shader.inputs["Emission Strength"].default_value = .55 if particle == "rain" else .25
        width,height,speed = {"rain":(.023,.38,10),"snow":(.032,.048,1.1),
                            "dust":(.012,.02,.25),"petals":(.045,.06,.65),"leaves":(.063,.1,1.4)}[particle]
        count = settings.get("particle_count", default_particle_count)
        bands = min(count, 24)
        range_x, range_y, height_span = settings.get("particle_extent", (26, 24, 16))
        seconds_per_frame = scene.render.fps_base / scene.render.fps
        field_low = origin.z + height * 1.45
        for band in range(bands):
            verts, faces = [], []
            for _ in range(count // bands + (band < count % bands)):
                x = rng.uniform(-range_x/2, range_x/2)
                y = rng.uniform(-range_y/2, range_y/2)
                scale = rng.uniform(.57, 1.4)
                angle = rng.uniform(0, 2*pi)
                ax, ay = cos(angle)*width*scale, sin(angle)*width*scale
                tilt = height * rng.uniform(-.19, .19)
                h = height * scale
                i = len(verts)
                verts.extend([(x-ax, y-ay, tilt), (x+tilt, y, h),
                              (x+ax, y+ay, -tilt), (x-tilt, y, -h)])
                faces.append((i, i+1, i+2, i+3))
            obj = mesh_object(f"{particle} band {band}", verts, faces, mat, origin)
            rate = speed * seconds_per_frame * rng.uniform(.7, 1.3)
            phase = height_span * (band + rng.random()) / bands
            driver = obj.driver_add("location", 2).driver
            driver.expression = f"{field_low} + ({phase} - (frame-1)*{rate}) % {height_span}"
            drift = rng.uniform(.18, .57)
            rate = seconds_per_frame * rng.uniform(.45, 1.2)
            wind_driver(obj.driver_add("location",0),
                        f"{origin.x} + wind*{drift}*sin((frame-1)*{rate}+{phase})")
    scene.frame_set(scene.frame_current)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",type=Path,nargs="?")
    parser.add_argument("output",type=Path,nargs="?")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--recipe",type=Path)
    source.add_argument("--describe")
    parser.add_argument("--still",action="store_true")
    parser.add_argument("--frame",type=int,default=1)
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding="utf-8-sig")) if args.recipe else direct(args.describe)
    resolve(recipe)
    if args.stage is None:
        print(json.dumps(recipe,indent=2))
        return
    if args.output is None or args.output.exists() or (args.still and args.output.with_suffix(".png").exists()):
        parser.error("Choose an unused output path")
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(args.stage.resolve()),use_scripts=False)
    scene = bpy.context.scene
    apply(scene,recipe,args.recipe.parent if args.recipe else args.stage.parent)
    scene.frame_set(args.frame)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)
    if args.still:
        scene.render.resolution_percentage = 50
        scene.eevee.taa_render_samples = 8
        scene.render.filepath = str(args.output.with_suffix(".png").resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
