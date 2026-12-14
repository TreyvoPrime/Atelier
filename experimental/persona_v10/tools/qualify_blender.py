"""Optional native smoke gate. Run in Blender, not the Python diagnostic runtime.
blender -b -t 2 --python tools/qualify_blender.py -- path/character_rigged.glb new-output.blend
This adapter is provided for local qualification and has not run in the build container.
"""
import sys, json
from pathlib import Path
import bpy
from mathutils import Vector

def main():
    args=sys.argv[sys.argv.index('--')+1:];source,out=map(Path,args)
    if not source.is_file() or out.exists() or out.with_suffix('.json').exists():raise SystemExit('Missing input or existing output: do not overwrite.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps=24
    bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
    arm=[o for o in bpy.data.objects if o.type=='ARMATURE'];meshes=[o for o in bpy.data.objects if o.type=='MESH'];bound=[o for o in meshes if any(m.type=='ARMATURE' and m.object in arm for m in o.modifiers)]
    if len(arm)!=1 or len(arm[0].data.bones)<40 or len(bound)!=len(meshes):raise RuntimeError('Armature or skin import mismatch')
    actions=list(bpy.data.actions)
    if not actions or not any(o.data.shape_keys and len(o.data.shape_keys.key_blocks)>1 for o in meshes):raise RuntimeError('Animation or shape key import missing')
    def verts(frame):
        bpy.context.scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get();o=max(bound,key=lambda x:len(x.data.vertices));ev=o.evaluated_get(dg);return [tuple(ev.matrix_world@v.co) for v in ev.data.vertices]
    # Use a whole-character set of evaluated positions, and do not certify simply on action names.
    def all_verts(frame):
        bpy.context.scene.frame_set(frame);dg=bpy.context.evaluated_depsgraph_get();r={}
        for o in bound:
            ev=o.evaluated_get(dg);r[o.name]=[tuple(ev.matrix_world@v.co) for v in ev.data.vertices]
        return r
    a=all_verts(1);b=all_verts(25);maximum=max((Vector(v)-Vector(w)).length for k in a for v,w in zip(a[k],b[k]));
    if maximum<.005:raise RuntimeError('No meaningful deformation at sampled frames; inspect imported actions and NLA.')
    bpy.context.scene.frame_set(1);out.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()));out.with_suffix('.json').write_text(json.dumps({'bone_count':len(arm[0].data.bones),'mesh_count':len(meshes),'bound_mesh_count':len(bound),'actions':[x.name for x in actions],'max_sampled_vertex_displacement_m':maximum,'artistic_approval':False},indent=2))
if __name__=='__main__':main()
