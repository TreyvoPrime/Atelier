"""Run within Blender 4.5+; imports into a copy of an existing stage, or a simple test scene.
blender -b -t 2 --python tools/qualify_wardrobe5.py -- asset.glb output.blend [existing-stage.blend]
This script is not executed in the CPU-only development environment.
"""
import sys,json,math
from pathlib import Path
import bpy
from mathutils import Vector

def main():
    args=sys.argv[sys.argv.index('--')+1:];toon='--toon' in args;args=[x for x in args if x!='--toon'];source,out=map(Path,args[:2]);stage=Path(args[2]) if len(args)>2 else None
    if not source.is_file() or out.exists() or out.with_suffix('.json').exists() or (stage and not stage.is_file()):raise RuntimeError('Input missing or output already exists')
    if stage:bpy.ops.wm.open_mainfile(filepath=str(stage.resolve()))
    else:bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.render.fps=24;before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(source.resolve()));objects=list(set(bpy.data.objects)-before);arms=[o for o in objects if o.type=='ARMATURE'];meshes=[o for o in objects if o.type=='MESH']
    if len(arms)!=1 or len(arms[0].data.bones)<40 or not meshes:raise RuntimeError('Missing rig or meshes')
    collection=bpy.data.collections.new('Persona_Wardrobe5_Review');scene.collection.children.link(collection)
    for obj in objects:
        for col in list(obj.users_collection):col.objects.unlink(obj)
        collection.objects.link(obj)
    # Select only the baked cloth clip from glTF NLA tracks, on armature and shape keys.
    selected=[]
    for owner in [*objects,*[o.data.shape_keys for o in meshes if o.data.shape_keys]]:
        ad=owner.animation_data
        if not ad:continue
        found=False
        for track in ad.nla_tracks:
            match='Wardrobe5_physics_baked' in track.name or any(s.action and 'Wardrobe5_physics_baked' in s.action.name for s in track.strips);track.mute=not match;found|=match
        if found:ad.action=None;selected.append(owner.name)
        elif ad.action and 'Wardrobe5_physics_baked' in ad.action.name:selected.append(owner.name)
    if not selected:raise RuntimeError('Baked animation not active; inspect Blender glTF NLA import')
    converted=[]
    if toon:
        sys.path.insert(0,str(Path(__file__).resolve().parent));from ink_wardrobe import apply
        scene.render.engine='BLENDER_EEVEE';converted=apply(objects)
    # Animate only emissive motif materials. Existing base color texture and PBR remain intact.
    materials={m for o in meshes for m in o.data.materials if m};pulses=0
    for mat in materials:
        if not mat.use_nodes:continue
        for node in mat.node_tree.nodes:
            if node.type!='BSDF_PRINCIPLED':continue
            e=node.inputs.get('Emission Color');strength=node.inputs.get('Emission Strength')
            if not e or not strength or not e.is_linked:continue
            for frame in range(1,26):strength.default_value=.12+.73*(.5-.5*math.cos((frame-1)/24*math.tau/1.5));strength.keyframe_insert(data_path='default_value',frame=frame)
            pulses+=1
    def verts(frame):
        scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get();return {o.name:[tuple(o.evaluated_get(dg).matrix_world@v.co) for v in o.evaluated_get(dg).data.vertices] for o in meshes}
    a,b=verts(1),verts(13);motion=max((Vector(x)-Vector(y)).length for k in a for x,y in zip(a[k],b[k]));
    if motion<.005:raise RuntimeError('No animated deformation detected')
    if not stage:
        bpy.ops.object.camera_add(location=(2.8,-4.8,2.5));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,.98))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.5;scene.camera=cam
        for loc,power,size in [((2,-3,4),650,4),((-3,-1,2),350,3),((1,3,3),450,2)]:
            bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;light.rotation_euler=(Vector((0,0,1))-light.location).to_track_quat('-Z','Y').to_euler()
        scene.render.engine='BLENDER_EEVEE';scene.render.resolution_x=960;scene.render.resolution_y=540;scene.render.resolution_percentage=100
    if not scene.camera:raise RuntimeError('Stage has no active camera')
    out.parent.mkdir(parents=True,exist_ok=True);scene.frame_set(13);scene.render.filepath=str(out.with_suffix('.png').resolve());bpy.ops.render.render(write_still=True);bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()));out.with_suffix('.json').write_text(json.dumps({'stage':str(stage) if stage else 'synthetic','selected_animation_owners':selected,'bone_count':len(arms[0].data.bones),'max_sampled_motion_m':motion,'animated_emissive_materials':pulses,'toon_materials':converted,'native_render':True,'artistic_approval':False},indent=2))
if __name__=='__main__':main()
