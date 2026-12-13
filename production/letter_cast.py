import json

import bpy
from mathutils import Matrix

from engine.spec import digest
from production.letter import OUT
from rigging.portrait_skin import bind
from studio.rose_assets import resolve_asset_root
from studio.table_performance import rotate

__all__ = ["act", "load", "rotate"]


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


def act(rig, ros):
    from production.letter_score import load
    from studio.table_performance import perform

    score, bindings = load()
    name = rig["lead"]
    perform(
        rig, bindings["actors"][name], [c for c in score.cues if c.actor == name], score
    )


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "ward.blend"))
    s = bpy.context.scene
    for i, (rig, mesh) in enumerate(load()):
        rig["lead"] = mesh.name
        act(rig, i)
    s.frame_set(149)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "cast.blend"))
