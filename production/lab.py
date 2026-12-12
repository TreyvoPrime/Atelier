import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import bpy
from PIL import Image, ImageDraw, __version__ as pillow_version

from engine.render import render
from engine.spec import ROOT, asset_record, read
from production.assets import prepare


def fingerprint(settings):
    key = hashlib.sha256(json.dumps(settings, sort_keys=True).encode())
    for directory in ("engine", "geometry", "materials", "lighting", "cinematography", "production"):
        for path in sorted((ROOT / directory).glob("*.py")):
            key.update(path.read_bytes())
    return key.hexdigest()


def run(shot, variant, quality):
    spec = read("benchmarks/scenes.json")
    record = asset_record(spec["character"])
    asset = prepare(record)
    camera_id, light_name = spec["shots"][shot]
    camera = read("cinematography/cameras.json")[camera_id]
    light = read("lighting/rigs.json")[light_name]
    style = read("styles/" + spec["style"] + ".json")
    expression = read("expressions/" + record["expression"] + ".json") if record.get("expression") else {}
    quality_settings = dict(spec[quality])
    if shot == "hero" and quality == "preview":
        quality_settings["size"] = spec["hero_preview_size"]
    settings = [record, expression, style, variant, camera, light, light_name, quality_settings,
                spec["lens_mm"], bpy.app.version_string, pillow_version]
    cache = ROOT / ".cache" / "frames"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / (fingerprint(settings) + ".png")
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            png = Path(tmp) / "frame.png"
            render(png, asset, record, style, variant, camera, light, light_name, quality_settings, spec["lens_mm"])
            with Image.open(png) as image:
                image.verify()
            os.replace(png, target)
    else:
        print("Cached", shot, variant)
    return target


def sheet(shots, variants):
    cells = [[run(shot, variant, "preview") for shot in shots] for variant in variants]
    w, h = read("benchmarks/scenes.json")["preview"]["size"]
    sheet = Image.new("RGB", (w * len(shots), (h + 28) * len(variants)), "#292830")
    draw = ImageDraw.Draw(sheet)
    for row, paths in enumerate(cells):
        for column, path in enumerate(paths):
            x, y = column*w, row*(h+28)
            with Image.open(path) as image:
                sheet.paste(image, (x, y))
            draw.text((x+8, y+h+6), f"{shots[column]}  /  {variants[row]}", fill="white")
    sheet.save(ROOT / "benchmarks/contact-sheet.png")


def main():
    parser = argparse.ArgumentParser()
    spec = read("benchmarks/scenes.json")
    parser.add_argument("shot", choices=[*spec["shots"], "suite"])
    variants = list(read("styles/" + spec["style"] + ".json")["bands"])
    parser.add_argument("--variant", choices=variants, default=variants[-1])
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    if args.shot == "suite":
        sheet([s for s in spec["shots"] if s != "hero"], variants)
    else:
        quality = "final" if args.final else "preview"
        result = run(args.shot, args.variant, quality)
        shutil.copyfile(result, ROOT / f"benchmarks/{args.shot}-{quality}.png")


if __name__ == "__main__":
    main()
