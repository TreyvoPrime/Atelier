from pathlib import Path

import bpy


def load_objects(path):
    """Load a local asset with Blender's shipping importers and return its objects."""
    path = Path(path).resolve()
    ext = path.suffix.lower()
    before = set(bpy.context.scene.objects)
    if ext in (".gltf", ".glb"):
        bpy.ops.import_scene.gltf(filepath=str(path), bone_heuristic="BLENDER", bone_shape_scale_factor=0)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == ".blend":
        with bpy.data.libraries.load(str(path), link=False) as (source, dest):
            dest.objects = list(source.objects)
        for obj in dest.objects:
            if obj is not None:
                bpy.context.scene.collection.objects.link(obj)
    else:
        raise ValueError(f"Unsupported asset extension {ext}. Prepare VRM via its manifest first.")
    return sorted(set(bpy.context.scene.objects) - before, key=lambda obj: obj.name)
