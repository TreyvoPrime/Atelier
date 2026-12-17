"""Build A, B and E from the same shot, material and library systems as The Letter."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

from engine.spec import digest
from production.living_capital import PLAN, streets
from production.radawn_exterior import District
from studio.character_importer import import_rigged_glb
from studio.cinema import bind_shots, sky
from studio.inspector import inspect_stage
from studio.kit_stage import assemble
from studio.rose_assets import _apply_wind_sway, resolve_asset_root
from studio.shading import stylize_material

OUT = Path("build/letter").resolve()
STUDIES = {
    "capital": PLAN["camera"],
    "crown": ((1.4, -32, 15.5), (0, 30, 14.8), 28, 4),
    "market": ((0.6, -7, 1.53), (-0.34, 1.8, 1.42), 31, 4),
    "grove": ((0.68, -2.35, 0.64), (0, 0, 0.39), 54, 4),
}


def extras(name, s, folder):
    root = (resolve_asset_root() / "Character_Assets" if (resolve_asset_root() / "Character_Assets").is_dir() else resolve_asset_root() / "Meshy_Assets")
    records = []
    if name in ("market", "capital"):
        for i, (asset, x, y, a) in enumerate(
            [
                ("baker_rigged", -2.54, 2.12, 0),
                ("elderly_merchant_rigged", 2.54, 2.08, -15),
                ("nobleman_walking_talk", -1.88, -0.4, 85),
                ("noblewoman_walking_talk", 3.55, -1.28, -94),
                ("young_boy_walking", 0.84, 3.1, -65),
            ]
        ):
            if name == "capital":
                x, y, a = [
                    (-3.55, 0, -20),
                    (-2.75, 10, -20),
                    (-1.4, 1, 80),
                    (3.7, 4, -90),
                    (2, 11, -75),
                ][i]
            path = root / (asset + ".glb")
            alt = import_rigged_glb(
                path,
                s.collection,
                location=(x, y, 0),
                rotation_deg=a,
                height_m=1.28 if i == 4 else 1.72,
                anim_end_frame=96,
                phase_offset_frames=i * 4,
            )
            if i < 2:
                from mathutils import Quaternion

                from production.letter_cast import rotate

                for b in alt["armature"].pose.bones:
                    if "upper_arm" in b.name:
                        rotate(
                            b,
                            Quaternion((0, 1, 0), 1.14 if ".L" in b.name else -1.14),
                            1,
                        )
            else:
                obj = alt["root"]
                obj.keyframe_insert("location", frame=1)
                obj.location.x += 3.9 if i == 2 else -3.62
                obj.keyframe_insert("location", frame=96)
                for fc in obj.animation_data.action.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation = "LINEAR"
            records.append(
                {
                    "asset": asset,
                    "sha256": digest(path),
                    "nla": alt["nla_strip"] is not None,
                }
            )
    elif name == "grove":
        path = root / "crimson_rose.glb"
        bpy.ops.import_scene.gltf(filepath=str(path))
        group = list(bpy.context.selected_objects)
        mesh = [o for o in group if o.type == "MESH" and len(o.data.vertices) > 50]
        pts = [o.matrix_world @ Vector(c) for o in mesh for c in o.bound_box]
        bounds = list(zip(*pts))
        anchor = bpy.data.objects.new("Rose", None)
        s.collection.objects.link(anchor)
        for o in group:
            if o.parent is None:
                o.parent = anchor
        scale = 0.67 / (max(bounds[2]) - min(bounds[2]))
        anchor.scale = (scale,) * 3
        anchor.location = tuple(-scale * (min(b) + max(b)) / 2 for b in bounds[:2]) + (
            0.04 - scale * min(bounds[2]),
        )
        _apply_wind_sway(anchor, {"sway": True}, 0.68, 96, 24)
        records.append({"asset": path.name, "sha256": digest(path)})
    (folder / "featured.json").write_text(json.dumps(records, indent=2))


def build(name):
    folder = OUT / name
    folder.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    s.render.resolution_percentage = 100
    s.view_settings.look = "AgX - Medium High Contrast"
    s.eevee.taa_render_samples = 6
    spec = streets() if name == "capital" else getattr(District(41), name)()
    assemble(s, spec, folder)
    extras(name, s, folder)
    for o in s.objects:
        if o.type == "EMPTY" and not o.name.startswith("Kit-"):
            _apply_wind_sway(o, {"name": o.name}, 0.65, 96, 24)
    for mat in bpy.data.materials:
        if mat.users:
            if name == "capital" and mat.use_nodes:
                palette = PLAN["palette"]
                tint = next(
                    (
                        palette[key]
                        for prefix, key in [
                            ("MI_Banner", "awning"),
                            ("MI_UnevenBrick", "limestone"),
                            ("MI_RoundTiles.002", "slate"),
                        ]
                        if mat.name.startswith(prefix)
                    ),
                    None,
                )
                if tint:
                    tree = mat.node_tree
                    shader = next(
                        (n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None
                    )
                    if shader:
                        color = shader.inputs["Base Color"]
                        if color.is_linked:
                            mix = tree.nodes.new("ShaderNodeMixRGB")
                            mix.blend_type = (
                                "MULTIPLY" if "Banner" in mat.name else "MIX"
                            )
                            mix.inputs[0].default_value = (
                                0.98 if "Banner" in mat.name else 0.47
                            )
                            mix.inputs[2].default_value = (*tint, 1)
                            tree.links.new(color.links[0].from_socket, mix.inputs[1])
                            tree.links.new(mix.outputs[0], color)
                        else:
                            color.default_value = (*tint, 1)
            stylize_material(mat, quality="final")
    sky({"hour": 15, "weather": "clear"})
    s.objects["Sun"].rotation_euler = (
        Vector((0.58, 0.55, -0.71)).to_track_quat("-Z", "Y").to_euler()
    )

    s.world.mist_settings.start = 5
    if name == "capital":
        s.objects["Sun"].rotation_euler = (
            Vector(PLAN["sun"]).to_track_quat("-Z", "Y").to_euler()
        )
        (folder / "districts.json").write_text(json.dumps(PLAN, indent=2))
    if name in ("crown", "capital"):
        # Use depth from the active camera rather than an infinite volume.
        s.view_layers[0].use_pass_mist = True
        s.world.mist_settings.start = 15
        s.world.mist_settings.depth = 110
        s.world.mist_settings.falloff = "LINEAR"
        s.use_nodes = True
        tree = s.node_tree
        source = next(n for n in tree.nodes if n.type == "R_LAYERS")
        output = next(n for n in tree.nodes if n.type == "COMPOSITE")
        mix = tree.nodes.new("CompositorNodeMixRGB")
        strength = tree.nodes.new("CompositorNodeMath")
        strength.operation = "MULTIPLY"
        strength.inputs[1].default_value = 0.21 if name == "capital" else 0.39
        tree.links.new(source.outputs["Mist"], strength.inputs[0])
        tree.links.new(strength.outputs[0], mix.inputs[0])
        tree.links.new(source.outputs["Image"], mix.inputs[1])
        mix.inputs[2].default_value = (0.43, 0.58, 0.76, 1)
        tree.links.new(mix.outputs[0], output.inputs[0])
    eye, aim, lens, t = STUDIES[name]
    shot = {
        "id": name,
        "subject": None,
        "transition": "cut",
        "eye": eye,
        "aim": aim,
        "lens": lens,
        "seconds": t,
        "movement": "push",
        "distance": {"capital": 0.52, "crown": 2, "market": 0.6, "grove": 0.22}[name],
    }
    if name == "grove":
        shot["aperture"] = 4.5
    bind_shots(s, {"fps": 24, "shots": [shot]})
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "stage.blend"))


def render(name):
    folder = OUT / name
    bpy.ops.wm.open_mainfile(filepath=str(folder / "stage.blend"))
    s = bpy.context.scene
    if name == "capital":
        s.render.resolution_percentage = 40
    paths = []
    for f in (1, 48, 96):
        s.frame_set(f)
        path = folder / f"{f}.png"
        s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        paths.append(path)
    check = inspect_stage(s, paths, quality="preview")
    check["stage"] = digest(folder / "stage.blend")
    (folder / "inspection.json").write_text(json.dumps(check, indent=2))


def preview(name):
    """Render the production curves at half resolution for motion review."""
    from production.letter_evidence import ffmpeg
    from studio.performance_review import inspect_sequence

    folder = OUT / name
    review = json.loads((folder / "inspection.json").read_text())
    if not review["passed"] or review.get("stage") != digest(folder / "stage.blend"):
        raise ValueError("Recheck the updated study stills before motion review")
    bpy.ops.wm.open_mainfile(filepath=str(folder / "stage.blend"))
    scene = bpy.context.scene
    scene.render.resolution_percentage = 50
    scene.eevee.taa_render_samples = 3
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 5
    scene.render.filepath = str(folder / "motion_")
    bpy.ops.render.render(animation=True)
    paths = [folder / f"motion_{f:04d}.png" for f in range(1, 97)]
    result = inspect_sequence(paths, (960, 540))
    (folder / "motion.json").write_text(json.dumps(result, indent=2))
    if result["issues"]:
        raise ValueError(result["issues"][:5])
    ffmpeg(
        "-framerate",
        24,
        "-start_number",
        1,
        "-i",
        folder / "motion_%04d.png",
        "-vcodec",
        "libx264",
        "-crf",
        17,
        "-pix_fmt",
        "yuv420p",
        folder / "motion.mp4",
    )


if __name__ == "__main__":
    for name in sys.argv[2:]:
        {"build": build, "render": render, "preview": preview}[sys.argv[1]](name)
