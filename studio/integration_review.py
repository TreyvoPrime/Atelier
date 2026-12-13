"""Render small whole-scene lighting comparisons on an existing street stage."""

import argparse
from pathlib import Path
import json
from time import perf_counter

import bpy
from mathutils import Vector
from studio.atmosphere import apply
from studio.cinema import cast_characters
from studio.integration import contact_report
from studio.architecture import Kit
from engine.spec import read


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--character", default="hair-study")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    results = {}
    for label, hour, cloud in [
        ("daylight", 12, 0.06),
        ("sunset", 17, 0.15),
        ("night", 23, 0.1),
        ("forest", 10, 0.38),
        ("indoor", 14, 0.25),
        ("overcast", 12, 0.96),
    ]:
        start = perf_counter()
        bpy.ops.wm.open_mainfile(filepath=str(args.stage.resolve()), use_scripts=False)
        scene = bpy.context.scene
        scene.timeline_markers.clear()
        scene.frame_set(1)
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.render.resolution_x, scene.render.resolution_y = 480, 360
        scene.render.resolution_percentage = 100
        scene.eevee.taa_render_samples = 6
        scene.render.image_settings.file_format = "PNG"
        world = read("productions/roses/radawn.json")
        kit = Kit(world)
        if label == "forest":
            from studio.rose_assets import add_assets

            for obj in list(scene.objects):
                if obj.type == "MESH":
                    bpy.data.objects.remove(obj, do_unlink=True)
            kit.piece("Clearing", (0, 0, -.15), (60, 60, .30), "ground")
            recipe = read("productions/roses/lakstin-cinematic-assets.json")
            trees = [a for a in recipe["assets"] if "CommonTree" in a["file"]]
            placements = [
                dict(
                    trees[i % len(trees)],
                    position=[x, y, 0],
                    scale=0.96,
                    rotation=i * 53,
                )
                for i, (x, y) in enumerate(
                    [(-1.6, -0.2), (1.6, 0), (-0.55, 1.5), (0.8, 2), (-2, 2)]
                )
            ]
            bush = next(a for a in recipe["assets"] if "Bush_Common" in a["file"])
            for i in range(18):
                placements.append(dict(bush, position=[(i % 9 - 4)*.73, .6 + (i//9)*2, 0],
                                       scale=.72 + .18*(i%4), rotation=43*i))
            (out / "grove.json").write_text(json.dumps(dict(assets=placements)))
            add_assets(scene, "grove.json", out)
        if label == "indoor":
            for x in (-2, 2):
                kit.piece("Side wall", (x, -1, 1.6), (0.13, 6, 3.2), "wood")
            kit.piece("Back wall", (0, 1, 1.6), (4, 0.16, 3.2), "plaster")
            kit.piece("Ceiling", (0, -1, 3.2), (4, 6, 0.15), "wood")
            for x in (-1, 0, 1):
                kit.piece("Beam", (x, 0.85, 1.6), (0.14, 0.15, 3.2), "wood")
        fixtures = []
        if label in ("indoor", "night"):
            fixtures.append(dict(kind="lantern", position=[-1, -2.6, 2], power=65))
        apply(
            scene,
            dict(
                hour=hour,
                cloud=cloud,
                interior=label == "indoor",
                fixtures=fixtures,
                fog=0.009 if label == "forest" else 0,
            ),
            out,
        )
        cast_characters(
            scene, [dict(id=args.character, position=[0, -1.5, 0], facing=0)], world
        )
        rig = next(o for o in scene.objects if o.get("role") == "production character")
        cam = bpy.data.objects.new("ECIS review", bpy.data.cameras.new("ECIS review"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.location = (0.55, -5.3, 1.2)
        cam.rotation_euler = (
            (Vector((0, -1.5, 0.86)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        cam.data.lens = 43
        bpy.context.view_layer.update()
        scene.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True)
        results[label] = dict(
            contact=contact_report(scene, rig, 0.035),
            seconds=round(perf_counter() - start, 2),
        )
        (out / "report.json").write_text(json.dumps(results, indent=2))

    cards = "".join(
        f'<figure><img src="{key}.png" alt="{key}"><figcaption>{key.title()}</figcaption></figure>'
        for key in results
    )
    (out / "index.html").write_text(
        """<!doctype html><meta charset="utf-8"><title>Character lighting review</title>
    <style>body{background:#19181e;color:#eee;font:16px system-ui;margin:3%}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px}
    figure{margin:0}img{width:100%}figcaption{padding:.35em 0}</style>
    <h1>Character lighting review</h1><main>"""
        + cards
        + "</main>",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
