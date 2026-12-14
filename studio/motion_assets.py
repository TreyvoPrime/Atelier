"""Explicit opt-in native Blender simulation and approved motion import."""
import hashlib
from pathlib import Path
import bpy


def import_motion_clip(path, *, sha256, rights_note):
    """Import a user-cleared BVH/FBX/glTF on a working scene.
    Requires a pinned digest and operator-supplied rights provenance.
    Does not download or distribute source assets.
    """
    p=Path(path).resolve()
    if not p.is_file() or not rights_note.strip():
        raise ValueError("Provide a local file and actual source/rights provenance")
    digest=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            digest.update(chunk)
    if digest.hexdigest()!=sha256.lower():
        raise ValueError("Motion source digest mismatch")
    before=set(bpy.data.objects)
    ext=p.suffix.lower()
    if ext==".bvh":
        bpy.ops.import_anim.bvh(filepath=str(p))
    elif ext==".fbx":
        bpy.ops.import_scene.fbx(filepath=str(p),use_anim=True)
    elif ext in (".glb",".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(p))
    else:
        raise ValueError("Use a supported approved BVH, FBX or glTF")
    added=set(bpy.data.objects)-before
    rigs=[o for o in added if o.type=="ARMATURE" and o.animation_data and o.animation_data.action]
    if len(rigs)!=1:
        raise ValueError("Expected one imported armature with an active action; inspect working copy")
    return rigs[0],{"source":p.name,"sha256":digest.hexdigest(),"rights_note":rights_note,
                     "action":rigs[0].animation_data.action.name}


def configure_cloth(mesh, *, pin_group, colliders=(), start=1, stop=120,
                    quality=6, distance_m=.008, self_collision=False):
    """Configure native cloth on an explicitly approved mesh working copy.
    Geometry, scale, pin weights, modifier order and playback need validation.
    Does not bake a simulation or claim collision-free output.
    """
    if mesh.type!="MESH" or mesh.vertex_groups.get(pin_group) is None:
        raise ValueError("Provide mesh with authored pin vertex group")
    if mesh.modifiers.get("Atelier Cloth V2") or any(m.type=="CLOTH" for m in mesh.modifiers):
        raise ValueError("Do not overwrite an existing cloth simulation")
    if not 1<=start<stop or not 1<=quality<=12 or not .001<=distance_m<=.05:
        raise ValueError("Invalid cloth review settings")
    if any(c==mesh or c.type!="MESH" for c in colliders):
        raise ValueError("Choose explicit mesh colliders distinct from cloth")
    cloth=mesh.modifiers.new("Atelier Cloth V2","CLOTH")
    cloth.settings.quality=quality
    cloth.settings.vertex_group_mass=pin_group
    cloth.collision_settings.use_collision=True
    cloth.collision_settings.distance_min=distance_m
    cloth.collision_settings.use_self_collision=bool(self_collision)
    cloth.point_cache.frame_start=start
    cloth.point_cache.frame_end=stop
    for obj in colliders:
        if not any(m.type=="COLLISION" for m in obj.modifiers):
            obj.modifiers.new("Atelier Cloth Collider","COLLISION")
    return {"cloth":mesh.name,"pin_group":pin_group,"colliders":[o.name for o in colliders],
            "frames":[start,stop],"cache_baked":False}
