import json
import math

import bpy
from mathutils import Vector

from engine.spec import digest
from production.letter import OUT
from production.letter_audio import LINES
from rigging.dialogue import fit
from studio.character_importer import import_rigged_glb
from studio.contact_motion import ease
from studio.rose_assets import resolve_asset_root


def surface(name, verts, faces, rgb):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.roughness = 0.83
    mesh.materials.append(mat)
    return o


def letter(s, rig):
    paper = surface(
        "Linen paper",
        [
            (-0.116, -0.073, 0),
            (0.116, -0.073, 0),
            (0.116, 0.073, 0),
            (-0.116, 0.073, 0),
            (-0.116, 0.073, 0.003),
            (0.116, 0.073, 0.003),
            (0, -0.026, 0.005),
        ],
        [(0, 1, 2, 3), (4, 6, 5)],
        (0.84, 0.67, 0.42),
    )
    paper.modifiers.new("Fold", "SOLIDIFY").thickness = 0.001
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.017, depth=0.005)
    seal = bpy.context.object
    seal.name = "Wax seal"
    seal.parent = paper
    seal.location = (0, -0.021, 0.006)
    mat = bpy.data.materials.new("Oxblood")
    mat.diffuse_color = (0.31, 0.008, 0.012, 1)
    seal.data.materials.append(mat)
    seal.modifiers.new("Edge", "BEVEL").width = 0.001
    chair = next(
        o
        for o in s.objects
        if o.type == "EMPTY"
        and o.name.startswith("Chair_1")
        and abs(o.location.x + 0.81) < 0.01
        and abs(o.location.y) < 0.01
    )
    for f in (1, 86, 116):
        chair.location.y = 0.72 if f < 100 else 0
        chair.keyframe_insert("location", frame=f)
    return grip(s, rig, paper)


def grip(s, rig, paper):
    for f in range(1, 144):
        s.frame_set(f)
        tip = rig.matrix_world @ rig.pose.bones["hand.R"].tail
        t = ease((f - 93) / 25)
        paper.rotation_euler = (0, 1.38 * (1 - t), -0.19)
        pivot = paper.rotation_euler.to_matrix() @ Vector((-0.084, 0.009, 0.004))
        paper.location = tip - pivot
        # Rotate around the grip. Ensure the lower corner clears the table.
        floor = 0.762 + 0.116 * abs(math.sin(paper.rotation_euler.y))
        if paper.location.x > -0.59:
            paper.location.z = max(floor, paper.location.z)
        if f >= 133:
            paper.location.z += (0.762 - paper.location.z) * ease((f - 133) / 10)
        for key in ("location", "rotation_euler"):
            paper.keyframe_insert(key, frame=f)
    return list(paper.location)


def finish():
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "cast.blend"))
    s = bpy.context.scene
    report = {}
    for role, landmarks in [
        ("Rosery", (1.446, 1.50, 0.037, -0.116, [69, 154, 231, 303, 418])),
        ("Kordian", (1.665, 1.723, 0.037, -0.058, [42, 126, 199, 316, 364, 460])),
    ]:
        cues = [
            (1 + round(t * 24), OUT / f"line{i}.wav", line)
            for i, (t, r, line) in enumerate(LINES)
            if r == role
        ]
        report[role] = fit(s.objects[role], *landmarks, cues)
    (OUT / "tracks.json").write_text(json.dumps(report))
    print("release", letter(s, s.objects["Kordian body"]))
    cast = json.loads((OUT / "cast.json").read_text())
    for n, x, y, rot in [
        ("baker_rigged", -4.38, 3.58, 15),
        ("nobleman_rigged", -4.53, 1.68, 168),
        ("noblewoman_rigged", -3.72, 1.44, 47),
    ]:
        path = resolve_asset_root() / "Meshy_Assets" / (n + ".glb")
        actor = import_rigged_glb(
            path,
            s.collection,
            location=(x, y, 0),
            rotation_deg=rot,
            height_m=1.71,
            name=n,
        )
        arm = actor["armature"]
        if arm:
            for p in arm.pose.bones:
                if "upper_arm" in p.name:
                    from mathutils import Quaternion

                    from production.letter_cast import rotate

                    rotate(
                        p, Quaternion((0, 1, 0), 1.14 if ".L" in p.name else -1.14), 1
                    )
                if p.name == "spine.005":
                    for f in range(1, 481, 12):
                        p.rotation_mode = "XYZ"
                        p.rotation_euler.x = 0.08 * math.sin(f * 0.14 + x)
                        p.rotation_euler.y = 0.25 * math.sin(f * 0.06 + 2 * x)
                        p.keyframe_insert("rotation_euler", frame=f)
        cast.append({"path": path.name, "sha256": digest(path)})
    (OUT / "ensemble.json").write_text(json.dumps(cast, indent=2))
    for i, (start, _, _) in enumerate(LINES):
        o = bpy.data.sounds.load(str(OUT / f"line{i}.wav"))
        bpy.ops.object.speaker_add()
        speaker = bpy.context.object
        speaker.data.sound = o
        speaker.data.attenuation = 0
        for strip in speaker.animation_data.nla_tracks[0].strips:
            strip.frame_start = 1 + round(start * 24)
    from production.letter_detail import detail

    detail(s, report)
    s.frame_set(149)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "stage.blend"))


if __name__ == "__main__":
    finish()
