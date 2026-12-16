"""Review-only Blender adapter. Requires a simple unconstrained quaternion rig.
Run inside Blender; never overwrites the source file. Not runtime-qualified yet.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from director.motion_sculpting import Rig, Genome, sculpt, mul, inv


def main():
    import bpy
    from mathutils import Quaternion, Vector
    p=argparse.ArgumentParser(); p.add_argument('--source',required=True); p.add_argument('--out',required=True); p.add_argument('--rig',required=True); p.add_argument('--bindings',required=True); p.add_argument('--start',type=int,required=True); p.add_argument('--end',type=int,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]); src=Path(a.source).resolve(); out=Path(a.out).resolve()
    if not src.is_file() or src==out or out.exists() or a.end-a.start<2: raise ValueError('Require existing source, fresh output and at least three frames')
    cfg=json.loads(Path(a.bindings).read_text()); bpy.ops.wm.open_mainfile(filepath=str(src)); scene=bpy.context.scene; obj=bpy.data.objects[a.rig]
    ad=obj.animation_data
    if obj.type!='ARMATURE' or obj.parent or obj.constraints or ad is None or ad.action is None or len(ad.nla_tracks) or len(ad.drivers): raise ValueError('Require unparented rig with one action and no drivers, NLA or object constraints')
    bones=list(obj.pose.bones); ordered=[]
    while len(ordered)<len(bones):
        ready=[b for b in bones if b not in ordered and (not b.parent or b.parent in ordered)]
        if not ready: raise ValueError('Invalid hierarchy')
        ordered.extend(ready)
    names=tuple(b.name for b in ordered); parents=tuple(names.index(b.parent.name) if b.parent else -1 for b in ordered)
    if set(cfg['bones'])!=set(names): raise ValueError('Explicit calibration required for every bone')
    if any(b.constraints or b.rotation_mode!='QUATERNION' or b.bone.inherit_scale!='FULL' or not b.bone.use_inherit_rotation or b.bone.use_local_location is False for b in ordered): raise ValueError('Unsupported constraint, rotation mode or inheritance')
    # Local rig must have a fixed identity world transform for metre-space contact tests.
    from mathutils import Matrix
    if any(abs(obj.matrix_world[i][j]-Matrix.Identity(4)[i][j])>1e-6 for i in range(4) for j in range(4)): raise ValueError('Require identity armature world transform')
    offsets=[]; rests=[]
    for b in ordered:
        mat=b.parent.bone.matrix_local.inverted()@b.bone.matrix_local if b.parent else b.bone.matrix_local
        offsets.append(tuple(mat.translation)); rests.append(tuple(mat.to_quaternion()))
    frames=range(a.start,a.end+1); rotations=[]; roots=[]
    for frame in frames:
        scene.frame_set(frame)
        if any(abs(obj.matrix_world[i][j]-Matrix.Identity(4)[i][j])>1e-6 for i in range(4) for j in range(4)): raise ValueError('Animated armature transform unsupported')
        if any((b.location.length>1e-6 and b.parent) or (b.scale-Vector((1,1,1))).length>1e-6 for b in ordered): raise ValueError('Non-root translations or bone scaling unsupported')
        roots.append(tuple(ordered[0].matrix.translation)); rotations.append([tuple(b.rotation_quaternion.normalized()) for b in ordered])
    rests=np.array(rests); rotations=np.array(rotations); q=mul(rests[None],rotations)
    r=Rig(names,parents,np.array(offsets),np.array([cfg['bones'][n]['weight'] for n in names]),np.radians([cfg['bones'][n]['limit_deg'] for n in names]),tuple(names.index(n) for n in cfg.get('contacts',[])))
    fps=scene.render.fps/scene.render.fps_base; result,report=sculpt(r,q,np.array(roots),fps,Genome(**cfg.get('genome',{})),ground=cfg.get('ground',0.)); basis=mul(inv(rests)[None],result)
    # Match quaternion hemispheres for stable component interpolation.
    for k in range(1,len(basis)):
        basis[k]=np.where(np.sum(basis[k]*basis[k-1],axis=-1,keepdims=True)<0,-basis[k],basis[k])
    # Keep source action datablock; the review copy is a separately named action.
    original=ad.action; original.use_fake_user=True; ad.action=original.copy(); ad.action.name=original.name+'__motion_sculpting_v1_review'
    for k,frame in enumerate(frames):
        scene.frame_set(frame)
        for j,b in enumerate(ordered):
            if r.weights[j]==0 or j==0: continue
            b.rotation_quaternion=Quaternion(basis[k,j]); b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name)
    scene.frame_set(a.start); bpy.ops.wm.save_as_mainfile(filepath=str(out)); print(json.dumps({k:v for k,v in report.items() if k not in ('original','positions')}))

if __name__=='__main__': main()
