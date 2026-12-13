"""Place qualified library meshes by measured base centre, in metres."""

import json
from math import isfinite, radians

import bpy
from mathutils import Vector

from studio.rose_assets import add_assets


def qualify(placements):
    rows = list(placements)
    if not rows:
        raise ValueError("Empty district")
    for name, pos, dims, yaw in rows:
        if (
            not name
            or len(pos) != 3
            or len(dims) != 3
            or not all(isfinite(a) for a in (*pos, *dims, yaw))
            or min(dims) <= 0
        ):
            raise ValueError(f"Invalid modular placement {name}")
    return rows


def assemble(scene, placements, folder, *, revisions=None):
    placements = qualify(placements)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "placements.json").write_text(json.dumps(placements, allow_nan=False))
    names = list(dict.fromkeys(row[0] for row in placements))
    recipe = {
        "assets": [
            {
                "file": n + ".fbx",
                "name": "Kit-" + n,
                "position": [0, 0, 0],
                "refine": False,
            }
            for n in names
        ]
    }
    (folder / "kit.json").write_text(json.dumps(recipe, indent=2))
    manifest = add_assets(scene, "kit.json", folder, stylize=False)
    bpy.context.view_layer.update()
    templates = {}
    for rec, n in zip(manifest, names):
        if revisions is not None and rec["sha256"] != revisions.get(rec["file"]):
            raise ValueError(f"Unapproved source revision for {n}")
        root = bpy.data.objects[rec["name"]]
        meshes = [o for o in root.children_recursive if o.type == "MESH"]
        points = [o.matrix_world @ Vector(v) for o in meshes for v in o.bound_box]
        if not points or any(
            not o.data.materials or not o.data.polygons for o in meshes
        ):
            raise ValueError("Incomplete mesh: " + n)
        for obj in meshes:
            for material in obj.data.materials:
                if not material:
                    raise ValueError("Unassigned material on " + n)
                if not material.use_nodes:
                    continue
                textures = [
                    node
                    for node in material.node_tree.nodes
                    if node.type == "TEX_IMAGE"
                ]
                if any(not node.image or node.image.size[0] == 0 for node in textures):
                    raise ValueError("Missing texture on " + n)
                if textures and not obj.data.uv_layers:
                    raise ValueError("Textured mesh without UVs: " + n)
        lo = Vector(map(min, zip(*points)))
        hi = Vector(map(max, zip(*points)))
        size = hi - lo
        rec.update(
            bounds=list(size),
            instances=0,
            materials=sorted({m.name for o in meshes for m in o.data.materials if m}),
        )
        templates[n] = (
            rec,
            meshes,
            size,
            Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)),
        )
    for name, pos, dims, yaw in placements:
        rec, meshes, size, base = templates[name]
        if min(dims) <= 0 or min(size) < 1e-6:
            raise ValueError((name, dims, size))
        anchor = bpy.data.objects.new(name, None)
        scene.collection.objects.link(anchor)
        anchor.location = pos
        anchor.rotation_euler.z = radians(yaw)
        anchor.scale = [a / b for a, b in zip(dims, size)]
        rec["instances"] += 1
        for o in meshes:
            copy = o.copy()
            scene.collection.objects.link(copy)
            copy.parent = anchor
            copy.matrix_parent_inverse.identity()
            copy.matrix_basis = o.matrix_world.copy()
            copy.location -= base
    for rec, meshes, _, _ in templates.values():
        for o in meshes:
            o.hide_render = True
            o.hide_set(True)
    (folder / "asset-sources.json").write_text(json.dumps(manifest, indent=2))
    return manifest
