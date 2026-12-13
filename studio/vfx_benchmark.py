"""Compare two fog treatments using one editable Blender scene."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import bpy

from studio.atmosphere import apply


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    timings = {}
    for name, layered in (("uniform", False), ("layered", True)):
        bpy.ops.wm.open_mainfile(filepath=str(args.stage.resolve()), use_scripts=False)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.render.resolution_x, scene.render.resolution_y = 640, 360
        scene.render.resolution_percentage = 100
        scene.eevee.taa_render_samples = 8
        scene.frame_set(1)
        recipe = dict(hour=7.5, fog=.025, fog_extent=[125, 125, 14],
                      layered_fog=layered, quality="preview", particle="petals",
                      particle_extent=[12, 20, 8], particle_count=120, seed=843)
        apply(scene, recipe, args.stage.resolve().parent)
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str((args.output / f"{name}.png").resolve())
        start = perf_counter()
        bpy.ops.render.render(write_still=True)
        timings[name] = round(perf_counter() - start, 3)
        if layered:
            scene.frame_end = 24
            bpy.ops.wm.save_as_mainfile(filepath=str((args.output / "benchmark.blend").resolve()))
            scene.render.image_settings.file_format = "FFMPEG"
            scene.render.ffmpeg.format = "MPEG4"
            scene.render.ffmpeg.codec = "H264"
            scene.render.use_file_extension = False
            scene.render.filepath = str((args.output / "layered.mp4").resolve())
            start = perf_counter()
            bpy.ops.render.render(animation=True)
            timings["clip_seconds"] = round(perf_counter() - start, 3)
    (args.output / "timings.json").write_text(json.dumps(timings, indent=2))


if __name__ == "__main__":
    main()
