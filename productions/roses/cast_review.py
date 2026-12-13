"""Run from Atelier with python -m productions.roses.cast_review."""

from pathlib import Path
import bpy
from mathutils import Vector
from studio.references import PROJECT, checkout
import shutil, json, hashlib

folder = Path("build/cast-look").resolve()
base = folder.parent / "rosery-portrait/Rosery.blend"


def render(key, output, soft, src):
    bpy.ops.wm.open_mainfile(filepath=str(base), use_scripts=False)
    scene = bpy.context.scene
    if key != "rosery":
        for obj in list(scene.objects):
            if obj.type not in ("LIGHT", "CAMERA"):
                bpy.data.objects.remove(obj, do_unlink=True)
        bpy.ops.import_scene.gltf(filepath=str(src))
        bpy.context.view_layer.update()
        pts = [
            o.matrix_world @ Vector(p)
            for o in scene.objects
            if o.type == "MESH"
            for p in o.bound_box
        ]
        top = max(p.z for p in pts)
        scale = 1.65 / (top - min(p.z for p in pts))
        offset = Vector(
            (
                (max(p.x for p in pts) + min(p.x for p in pts)) / 2,
                (max(p.y for p in pts) + min(p.y for p in pts)) / 2,
                top,
            )
        )
        for obj in scene.objects:
            if not obj.parent and obj.type not in ("LIGHT", "CAMERA"):
                obj.location = (obj.location - offset) * scale + Vector(
                    (0, -0.05, 1.65)
                )
                obj.scale *= scale
    if soft:
        light = bpy.data.lights.new("Portrait fill", "AREA")
        light.energy = 37
        light.size = 2
        obj = bpy.data.objects.new("Portrait fill", light)
        scene.collection.objects.link(obj)
        obj.location = (0.35, -1.3, 1.42)
        obj.rotation_euler = (
            (Vector((0, -0.1, 1.45)) - obj.location).to_track_quat("-Z", "Y").to_euler()
        )
        scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (
            0.19,
            0.19,
            0.26,
            1,
        )
        for ob in scene.objects:
            if ob.type == "LIGHT" and ob != obj and ob.location.y < 0:
                ob.data.energy *= 0.55
    scene.render.resolution_x = 440
    scene.render.resolution_y = 540
    scene.camera.location = (0, -1.48, 1.4)
    scene.render.filepath = str(output / (key + ".png"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--rosery", type=Path, default=base)
    base = parser.parse_args().rosery.resolve()
    from tempfile import mkdtemp
    from html import escape

    output = Path(mkdtemp(prefix="review-", dir=folder))
    cast = json.loads((PROJECT / "cast_review.json").read_text(encoding="utf8"))
    cards = []
    for actor in cast:
        key = actor["id"]
        if key == "astera":
            rev, spec = checkout(PROJECT / "library", key)
            src = (
                PROJECT
                / "library"
                / (spec["evidence"]["front"]["sha256"] + "-aligned.png")
            )
            shutil.copyfile(src, output / "astera.png")
            actor["revision"] = rev
            actor["aliases"] = json.loads(
                (PROJECT / "project.json").read_text(encoding="utf8")
            )["characters"][key]["aliases"]
        src = (
            base if key == "rosery" else folder / actor.get("source_file", key + ".glb")
        )
        for setting in ("key", "fill"):
            dest = output / setting
            dest.mkdir(exist_ok=True)
            render(key, dest, setting == "fill", src)
        label = "Rigged study" if key == "rosery" else "Unrigged GLB"
        if key == "astera":
            label += ' &middot; <a style="color:inherit" href="astera.png">View original artwork</a>'
        actor["sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
        path = "fill/" + key + ".png"
        cards.append(
            f"""<article><img src="{path}" alt="{escape(actor["name"])}"><h2>{escape(actor["name"])}</h2><small>{label}</small><p>{escape(actor["role"])}</p><p>{escape(actor["note"])}</p></article>"""
        )
    (output / "sources.json").write_text(json.dumps(cast, indent=2))
    (output / "index.html").write_text(
        """<!doctype html><meta charset=utf-8><title>Even Roses Die | Cast review</title>
 <style>body{background:#17151b;color:#fff1dc;font:16px/1.5 system-ui;margin:4%}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:18px}img{width:100%;aspect-ratio:440/540;object-fit:contain;background:#737486;border-radius:6px}small{color:#edbe80}h2{margin:10px 0 0}button{padding:10px 18px;background:#ffd7ab;border:0;border-radius:6px;cursor:pointer}</style>
 <h1>Even Roses Die &nbsp; / &nbsp; Cast review</h1>
 <button onclick="change('key')">Original light</button> <button onclick="change('fill')">Soft fill</button>
 <p>Compare eye readability, cheek shadows and cloth trim. Portraits are normalized for framing. Heights are not canonical.</p>
 <main>"""
        + "".join(cards)
        + """</main><script>function change(mode){for(const img of document.images)img.src=img.getAttribute('src').replace(/^(key|fill)\\//,mode+'/')}</script>""",
        encoding="utf8",
    )
    print(output)
