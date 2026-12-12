"""Render a short, data-driven character performance with a stock EEVEE scene."""
import argparse
from math import cos, tau
from pathlib import Path
import subprocess

import bpy

from animation.performance import Performance, sample
from engine.render import build, write_frame
from engine.spec import ROOT, asset_record, read
from production.assets import prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    config = read("benchmarks/scenes.json")
    name = config["character"]
    record = asset_record(name)
    shot = read("animation/sunset.json")
    binding = read(f"assets/characters/{name}-performance.json")
    light = read("lighting/rigs.json")["sunset"]
    style = read("styles/ink.json")
    style.update(read("animation/finish.json"))
    camera = read("cinematography/cameras.json")["hero"]
    quality = {"size": [768, 480] if args.final else [384, 240],
               "samples": 24 if args.final else 6}
    scene = build(prepare(record), record, style, "three-tone", camera,
                  light, quality, config["lens_mm"])
    performance = Performance(scene, binding)
    lens = scene.camera.data
    fps = shot["fps"]
    for index in range(shot["seconds"] * fps):
        time = index / fps
        scene.frame_set(index + 1)
        channels = {name: sample(keys, time) for name, keys in shot["channels"].items()}
        channels["breath"] = .5 - .5 * cos(tau * time / 3.4)
        performance.apply(channels)
        lens.lens = config["lens_mm"] * (1 + .045 * channels["camera"])
        bpy.context.view_layer.update()
        write_frame(scene, args.output / f"frame-{index:04}.png", light, "sunset")
    subprocess.run(["ffmpeg", "-v", "error", "-framerate", str(fps), "-i",
                    str(args.output / "frame-%04d.png"), "-c:v", "libx264",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(args.output / "sunset.mp4")], check=True)


if __name__ == "__main__":
    main()
