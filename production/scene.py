"""Validate or render a catalog-driven scene from JSON."""
import argparse
from math import cos, radians, tau
from pathlib import Path
import shutil
import subprocess

from engine.spec import asset_record, read
from production.scene_spec import load_recipe


def timeline(scene, catalog):
    start = 0
    for entry in scene["sequence"]:
        clip = read(catalog["clips"][entry["clip"]])
        end = start + entry["seconds"]
        yield start, end, entry.get("blend", 0), clip
        start = end


def render(scene, catalog, output, quality):
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from animation.performance import Performance, sample
    from engine.render import build, write_frame
    from production.assets import prepare

    encoder = shutil.which("ffmpeg")
    if encoder is None:
        raise ValueError("FFmpeg must be on PATH")
    record = asset_record(scene["character"])
    character = catalog["characters"][scene["character"]]
    binding = read(character["binding"])
    light = read("lighting/rigs.json")[scene["lighting"]]
    plate_name = catalog["environments"][scene["environment"]]
    plate = read("lighting/rigs.json")[plate_name]
    camera = read("cinematography/cameras.json")[scene["camera"]]
    style = read("styles/ink.json") | read("animation/finish.json")
    shots = list(timeline(scene, catalog))
    defaults = dict.fromkeys(binding["joints"] | binding["morphs"], 0.0)
    expression = character["expression_channel"]
    defaults.update(camera=0, travel=0, lift=0, heading=0)

    def evaluate(shot, time):
        start, end, _, clip = shot
        local = min(1, max(0, (time - start) / (end - start))) * clip["seconds"]
        values = defaults | {name: sample(keys, local) for name, keys in clip["channels"].items()
                             if name in defaults}
        values[expression] = min(1, values[expression] + character["expressions"][scene["expression"]])
        values["breath"] = .5 - .5 * cos(tau * time / 3.4)
        return values

    output = output.resolve()
    if output.exists():
        raise ValueError("Choose a new output directory")
    stage = build(prepare(record), record, style, "three-tone", camera,
                  light, catalog["quality"][quality], 65)
    performance = Performance(stage, binding)
    rig, = [obj for obj in stage.objects if obj.type == "ARMATURE"]
    rig_origin = rig.location.copy()
    rig.rotation_mode = "XYZ"
    heading_origin = rig.rotation_euler.z
    foot_bones = []
    if scene["camera"] == "full":
        foot_bones = [rig.pose.bones[name] for name in binding.get("contacts", [])]
    ground_level = min(((rig.matrix_world @ bone.head).z for bone in foot_bones), default=0)
    output.mkdir(parents=True)
    fps = scene["fps"]
    stage.render.fps = fps
    stage.frame_end = scene["duration"] * fps
    current = 0
    travel_offset = 0
    for frame in range(stage.frame_end):
        time = frame / fps
        if time >= shots[current][1]:
            previous = shots[current]
            travel_offset += evaluate(previous, previous[1])["travel"]
            current += 1
        shot = shots[current]
        values = evaluate(shot, time)
        values["travel"] += travel_offset
        elapsed = time - shot[0]
        if current and elapsed < shot[2]:
            previous = evaluate(shots[current - 1], shot[0])
            previous["travel"] = travel_offset
            t = elapsed / shot[2]
            amount = t*t*(3-2*t)
            values = {key: old + (values[key] - old)*amount for key, old in previous.items()}
        stage.frame_set(frame + 1)
        performance.apply(values)
        rig.rotation_euler.z = heading_origin + radians(values["heading"])
        rig.location.x = rig_origin.x + values["travel"]
        rig.location.z = rig_origin.z + values["lift"]
        stage.camera.data.lens = 65 * (1 + .045 * values["camera"])
        bpy.context.view_layer.update()
        contacts = []
        for foot in foot_bones:
            point = rig.matrix_world @ foot.head
            altitude = max(0, point.z - ground_level)
            point.z = ground_level - .045
            screen = world_to_camera_view(stage, stage.camera, point)
            contacts.append((screen.x, 1 - screen.y, altitude))
        write_frame(stage, output / f"frame-{frame:04}.png", plate, plate_name, contacts)
    subprocess.run([encoder, "-v", "error", "-framerate", str(fps), "-i",
                    str(output / "frame-%04d.png"), "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(output / "scene.mp4")], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", type=Path)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--quality", choices=("preview", "final"), default="preview")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        scene, catalog = load_recipe(args.scene)
        if args.validate:
            print(f"Valid scene: {scene['duration']} seconds at {scene['fps']} fps")
        elif args.output is None:
            parser.error("--output is required when rendering")
        else:
            render(scene, catalog, args.output, args.quality)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Scene error: {exc}\n")


if __name__ == "__main__":
    main()
