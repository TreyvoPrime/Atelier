import json
from math import cos, pi, radians, sin

import bpy
from mathutils import Matrix, Quaternion, Vector

from engine.spec import digest
from production.letter import OUT
from rigging.portrait_skin import bind
from studio.contact_motion import ease, solve
from studio.rose_assets import resolve_asset_root


def load():
    root = resolve_asset_root()
    from pathlib import Path

    from studio.performance_review import check_sources

    source = (
        Path(__file__).resolve().parents[1] / "productions/roses/letter/models.json"
    )
    records = json.loads(source.read_text())
    faults = check_sources(root, records)
    if faults:
        raise ValueError(
            f"Actor mesh revision changed. Refit rig landmarks before using {faults}"
        )
    roles = {row["role"]: root / row["file"] for row in records}
    paths = [roles["Kordian"], roles["Rosery"]]
    (OUT / "cast.json").write_text(
        json.dumps(
            [
                {"path": p.relative_to(root).as_posix(), "sha256": digest(p)}
                for p in paths
            ],
            indent=2,
        )
    )
    bpy.ops.import_scene.gltf(filepath=str(paths[0]))
    k = bpy.data.objects["Mesh_0"]
    k.name = "Kordian"
    k.location.z += 0.952
    bpy.context.view_layer.update()
    joints = {
        "body": ((0, 0, 0.94), (0, 0, 1.51), None),
        "head": ((0, 0, 1.51), (0, 0, 1.85), "body"),
    }
    for side, d in [(".L", 1), (".R", -1)]:
        for names, pts in [
            (
                ["upper_arm", "forearm", "hand"],
                [
                    (0.174, 0, 1.45),
                    (0.25, 0, 1.21),
                    (0.29, -0.04, 1),
                    (0.29, -0.05, 0.87),
                ],
            ),
            (
                ["thigh", "shin", "foot"],
                [
                    (0.095, 0, 0.94),
                    (0.11, -0.025, 0.48),
                    (0.12, 0, 0.105),
                    (0.12, -0.15, 0.04),
                ],
            ),
        ]:
            parent = "body"
            for n, p, q in zip(names, pts, pts[1:]):
                joints[n + side] = ((p[0] * d, *p[1:]), (q[0] * d, *q[1:]), parent)
                parent = n + side
    kr = bind(k, joints)
    bpy.ops.import_scene.gltf(filepath=str(paths[1]))
    r = bpy.data.objects["geometry_0"]
    r.name = "Rosery"
    rr = r.find_armature()
    for o in [rr, r]:
        o.animation_data_clear()
    for o in bpy.context.selected_objects:
        if o.name.startswith("Icosphere"):
            o.hide_render = True
    for p in rr.pose.bones:
        p.matrix_basis = Matrix.Identity(4)
    return [(kr, k), (rr, r)]


def rotate(p, q, f):
    rest = p.bone.matrix_local.to_quaternion()
    p.rotation_mode = "QUATERNION"
    p.rotation_quaternion = rest.inverted() @ q @ rest
    p.keyframe_insert("rotation_quaternion", frame=f)


def reach(rig, names, target, pole, f, hand=None):
    bones = [rig.pose.bones[n] for n in names]
    chain = [p.bone.matrix_local for p in bones]
    a, b, c = [m.translation for m in chain]
    length = (a - b).length + (b - c).length
    delta = Vector(target) - a
    end = a + delta.normalized() * min(length - 0.001, delta.length)
    result = solve(chain, end, Vector(pole))
    parent = Quaternion()
    for i, (p, m, orig) in enumerate(zip(bones, result, chain)):
        rot = m.to_quaternion() @ orig.to_quaternion().inverted()
        if i == 2 and hand:
            rot = (p.bone.tail_local - p.bone.head_local).rotation_difference(
                Vector(hand)
            )
        rotate(p, parent.inverted() @ rot, f)
        parent = rot


def act(rig, ros):
    rig.rotation_mode = "XYZ"
    rig.rotation_euler.z = radians(-76 if ros else 76)
    for f in range(1, 481, 2):
        t = f / 24
        seated = 1 if ros else ease((f - 95) / 33)
        progress = min(1, (f - 1) / 88)
        phase = progress * 8 * pi
        walk = 0 if ros else min(1, (1 - progress) * 10)
        drop = (0.393 if ros else 0.462) * seated
        rig.location = (
            0.82 if ros else -0.82 - 2.38 * (1 - progress),
            0,
            -drop + 0.004 * sin(t * 3) + 0.025 * walk * sin(phase) ** 2,
        )
        if not ros:
            rig.rotation_euler.z = radians(90 - 14 * ease((f - 82) / 24))
            rig.keyframe_insert("rotation_euler", frame=f)
        rig.keyframe_insert("location", frame=f)
        look = (
            (ease((f - 135) / 25) - ease((f - 178) / 23) + ease((f - 411) / 34))
            if ros
            else (ease((f - 308) / 21) - ease((f - 345) / 23))
        )
        rotate(
            rig.pose.bones["spine.005" if ros else "head"],
            Quaternion(
                (0, 0, 1), (-0.15 if ros else 0.12) + (0.47 * look if not ros else 0)
            )
            @ Quaternion(
                (1, 0, 0), (0.22 * look - 0.09 if ros else 0.093) + 0.027 * sin(t * 3)
            ),
            f,
        )
        for side, d in [(".L", 1), (".R", -1)]:
            step = d * walk
            stride = ((phase / (2 * pi)) + (0 if d == 1 else 0.5)) % 1
            swing = stride < 0.5
            forward = (
                0.15 - 0.30 * ease(stride * 2)
                if swing
                else -0.15 + 0.30 * (stride - 0.5) * 2
            ) * walk
            lift = 0.12 * walk * sin(2 * pi * stride) if swing else 0
            ankle = (
                d * (0.075 if ros else 0.12),
                -0.035 - 0.36 * seated + forward,
                (0.127 if ros else 0.105)
                + drop
                + lift
                - 0.004 * sin(t * 3)
                - 0.025 * walk * sin(phase) ** 2,
            )
            reach(
                rig, [n + side for n in ("thigh", "shin", "foot")], ankle, (0, -1, 0), f
            )
            amount = (
                (
                    ease((f - 221) / 55)
                    if ros
                    else ease((f - 102) / 40) - ease((f - 165) / 30)
                )
                if d == (-1 if not ros else 1)
                else 0
            )
            dist = 0.09 + seated * 0.23 + 0.115 * amount
            target = (
                d * (0.225 - 0.115 * amount),
                -dist
                + (0.12 * step * cos(phase) if d == 1 else 0)
                + 0.007 * sin(2 * t + d) * seated * (1 - amount),
                (0.99 if ros else 1.04)
                + seated * 0.192
                + (0.024 if ros else 0.016) * amount
                + 0.055 * sin(pi * amount),
            )
            reach(
                rig,
                [n + side for n in ("upper_arm", "forearm", "hand")],
                target,
                (d * 0.36, 0.75, -1),
                f,
                (0, -1, -0.18) if seated else (0, -0.25, -1),
            )


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "ward.blend"))
    s = bpy.context.scene
    for i, (rig, mesh) in enumerate(load()):
        rig["lead"] = mesh.name
        act(rig, i)
    s.frame_set(149)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "cast.blend"))
