"""Render Bridge: only declarative, bounded animation operations; never execute downloaded code."""
import argparse, hashlib, json, math, re, sys
from pathlib import Path
import bpy

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def require(ok,msg):
    if not ok: raise ValueError(msg)

def number(x): return type(x) in (int,float) and math.isfinite(x) and abs(x)<=1e6

def keys(obj, path, values, clear, interpolation, index=-1):
    # Resolve the actual owning datablock and animation path. A shared action is copied.
    owner=obj.id_data
    full_path=obj.path_from_id(path) if obj != owner else path
    ad=owner.animation_data
    if ad and ad.action and ad.action.users>1: ad.action=ad.action.copy()
    def curves():
        ad=owner.animation_data
        if not ad or not ad.action: return []
        a=ad.action
        # In Blender 4.5 layered actions must use the owner's slot.
        if a.is_action_layered:
            slot=ad.action_slot
            return [fc for layer in a.layers for strip in layer.strips for bag in [strip.channelbag(slot) if slot else None] if bag for fc in bag.fcurves if fc.data_path==full_path and (index==-1 or fc.array_index==index)]
        return [fc for fc in a.fcurves if fc.data_path==full_path and (index==-1 or fc.array_index==index)]
    if clear:
        for fc in curves():
            for k in list(fc.keyframe_points)[::-1]:
                if clear[0]<=k.co.x<=clear[1]: fc.keyframe_points.remove(k,fast=True)
            fc.update()
    for frame,val in values:
        setattr(obj,path,val)
        require(obj.keyframe_insert(data_path=path,frame=frame,index=index),f'Cannot key {full_path}')
    frames={v[0] for v in values}
    for fc in curves():
        for k in fc.keyframe_points:
            if k.co.x in frames: k.interpolation=interpolation
        fc.update()

def main():
    p=argparse.ArgumentParser();p.add_argument('--patch',required=True);p.add_argument('--output',required=True);p.add_argument('--hash',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);
    source=Path(bpy.data.filepath).resolve();out=Path(a.output).resolve();patch=Path(a.patch)
    require(out!=source and not out.exists(),'Refusing to overwrite a scene')
    require(patch.stat().st_size<=2_000_000,'Patch too large');require(sha(patch)==a.hash.lower(),'Patch changed after approval')
    d=json.loads(patch.read_text(encoding='utf-8-sig')); require(d.get('schema')==1,'Unsupported patch schema')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',d.get('release','')),'Invalid release ID')
    require(sha(source)==d.get('base_sha256','').lower(),'Wrong base scene (SHA-256 mismatch)')
    ops=d.get('operations');require(isinstance(ops,list) and 0<len(ops)<=3000,'Invalid operation count')
    scene=bpy.context.scene; n=0
    for op in ops:
        kind=op.get('kind');require(kind in ('object_keys','bone_keys','shape_keys','camera_lens_keys','camera_marker','motion_blur'),'Unsupported operation')
        if kind=='motion_blur':
            require(type(op.get('enabled')) is bool,'Invalid blur flag');scene.render.use_motion_blur=op['enabled'];continue
        if kind=='camera_marker':
            frame=op.get('frame');require(type(frame) is int and scene.frame_start<=frame<=scene.frame_end,'Invalid marker frame')
            cam=bpy.data.objects.get(op.get('object',''));require(cam is not None and cam.type=='CAMERA','Invalid camera');
            # Replace camera assignments on that exact frame only.
            for m in list(scene.timeline_markers):
                if m.frame==frame and m.camera:scene.timeline_markers.remove(m)
            m=scene.timeline_markers.new('RB '+cam.name,frame=frame);m.camera=cam;continue
        obj=bpy.data.objects.get(op.get('object',''));require(obj is not None,'Missing object: '+str(op.get('object')))
        prop=op.get('property');target=obj
        if kind=='bone_keys':
            require(obj.type=='ARMATURE','Expected armature');target=obj.pose.bones.get(op.get('bone',''));require(target is not None,'Missing bone')
        if kind=='shape_keys':
            require(obj.type=='MESH' and obj.data.shape_keys is not None,'Missing shape key datablock');target=obj.data.shape_keys.key_blocks.get(op.get('shape',''));require(target is not None,'Missing shape key');prop='value';dim=0
        elif kind=='camera_lens_keys':
            require(obj.type=='CAMERA','Expected camera');target=obj.data;prop='lens';dim=0
        else:
            require(prop in ('location','rotation_euler','rotation_quaternion','scale'),'Unsupported transform');dim=4 if prop=='rotation_quaternion' else 3
            if prop=='rotation_quaternion':require(target.rotation_mode=='QUATERNION','Target is not in quaternion rotation mode')
            if prop=='rotation_euler':require(target.rotation_mode not in ('QUATERNION','AXIS_ANGLE'),'Target is not in Euler rotation mode')
        vals=op.get('keys');require(isinstance(vals,list) and 0<len(vals)<=10000,'Invalid key list');n+=len(vals);require(n<=100000,'Key limit exceeded')
        clear=op.get('clear');interp=op.get('interpolation','BEZIER');require(interp in ('BEZIER','LINEAR','CONSTANT'),'Invalid interpolation')
        if clear is not None:require(isinstance(clear,list) and len(clear)==2 and all(type(x) is int for x in clear) and scene.frame_start<=clear[0]<=clear[1]<=scene.frame_end,'Invalid clear range')
        for pair in vals:
            require(isinstance(pair,list) and len(pair)==2,'Invalid key');f,v=pair;require(type(f) is int and scene.frame_start<=f<=scene.frame_end,'Invalid key frame')
            require((isinstance(v,list) and len(v)==dim and all(number(x) for x in v)) if dim else number(v),'Invalid key value')
            if prop=='rotation_quaternion':require(abs(sum(x*x for x in v)-1)<0.02,'Quaternion must be normalized')
            if prop=='lens':require(1<=v<=500,'Invalid lens')
            if prop=='scale':require(all(abs(x)>=0.0001 and abs(x)<=100 for x in v),'Invalid scale')
        keys(target,prop,vals,clear,interp)
    out.parent.mkdir(parents=True,exist_ok=True);scene.frame_set(scene.frame_start)
    # remap relative external paths when saving into a revision subfolder
    bpy.ops.wm.save_as_mainfile(filepath=str(out),relative_remap=True,compress=True)
    print(f'RENDER BRIDGE: SAVED {out}; {len(ops)} operations, {n} keys',flush=True)
if __name__=='__main__':main()
