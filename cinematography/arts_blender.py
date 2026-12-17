"""Opt-in native camera baker for existing reviewed Atelier stages.
No actors, geometry, lighting or existing camera actions are replaced.
Run with Blender 4.5 Python and Atelier repository on sys.path.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from cinematography.arts_unity import compile_shot, montage, inspect, Optics, digest, require


def hashfile(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def anchor(scene, binding):
    import bpy
    obj=scene.objects.get(binding['object'])
    require(obj is not None,'missing bound object '+binding['object'])
    ob=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if binding.get('bone'):
        require(ob.type=='ARMATURE' and binding['bone'] in ob.pose.bones,'missing bound bone')
        return tuple(ob.matrix_world @ ob.pose.bones[binding['bone']].head)
    return tuple(ob.matrix_world.translation)


def bake(scene, plan, arts, bindings, allow_warnings=False):
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    from studio.direction import validate, shot_ranges
    validate(plan); ranges=list(shot_ranges(plan)); edit=montage(plan,ranges)
    require(set(arts)=={s['id'] for s,_,_ in ranges},'arts shot coverage mismatch')
    require(not any(m.camera for m in scene.timeline_markers),'use stage without camera-bound markers; existing cuts preserved')
    require(scene.render.fps/scene.render.fps_base==plan['fps'],'stage FPS mismatch')
    aspect=scene.render.resolution_x*scene.render.pixel_aspect_x/(scene.render.resolution_y*scene.render.pixel_aspect_y)
    compiled={}; findings=[]; reports={}
    for s,a,b in ranges:
        spec=arts[s['id']]; require(spec['id']==s['id'],'shot ID mismatch')
        ids=set(spec['focus']+[spec['anchor']]); targets={k:[] for k in ids}
        for f in range(a,b+1):
            scene.frame_set(f)
            for k in ids: targets[k].append(anchor(scene,bindings[k]))
        compiled[s['id']]=compile_shot(spec,a,b,targets,aspect)
    for s,a,b in ranges:
        key=s['id']; shot=compiled[key]; o=Optics(**shot['optics'])
        data=bpy.data.cameras.new('Arts | '+key); obj=bpy.data.objects.new('Arts | '+key,data)
        scene.collection.objects.link(obj); obj['shot_id']=key; obj['start_frame']=a; obj['end_frame']=b
        data.type='PERSP'; data.sensor_fit='HORIZONTAL'; data.sensor_width=o.sensor
        data.clip_start=o.near; data.clip_end=o.far; data.shift_x=o.shift_x; data.shift_y=o.shift_y
        data.dof.use_dof=True; data.dof.aperture_fstop=o.aperture
        obj.rotation_mode='QUATERNION'; previous=None; previous_q=None; projected=[]
        for row in shot['rows']:
            f=row['frame']; scene.frame_set(f); graph=bpy.context.evaluated_depsgraph_get()
            eye=Vector(row['eye']); aim=Vector(row['aim']); forward=(aim-eye).normalized()
            if previous is not None and (eye-previous).length>1e-6:
                step=eye-previous
                hit,_,_,_,ob,_=scene.ray_cast(graph,previous,step.normalized(),distance=step.length)
                if hit: findings.append({'shot':key,'frame':f,'kind':'path_intersection','object':ob.name})
            for axis in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
                hit,_,_,_,ob,_=scene.ray_cast(graph,eye,Vector(axis),distance=max(.15,o.near))
                if hit: findings.append({'shot':key,'frame':f,'kind':'clearance_probe','object':ob.name})
            subject=Vector(anchor(scene,bindings[arts[key]['anchor']]))
            ray=subject-eye
            if ray.length>.1:
                hit,_,_,_,ob,_=scene.ray_cast(graph,eye,ray.normalized(),distance=ray.length-.05)
                allowed=bindings[arts[key]['anchor']].get('visible_meshes',[])
                if hit and ob.name not in allowed: findings.append({'shot':key,'frame':f,'kind':'anchor_occlusion','object':ob.name})
            q=forward.to_track_quat('-Z','Y')
            if previous_q is not None and q.dot(previous_q)<0: q.negate()
            obj.location=eye; obj.rotation_quaternion=q; data.lens=row['lens']; data.dof.focus_distance=row['focus']
            obj.keyframe_insert('location',frame=f); obj.keyframe_insert('rotation_quaternion',frame=f)
            data.keyframe_insert('lens',frame=f); data.dof.keyframe_insert('focus_distance',frame=f)
            bpy.context.view_layer.update()
            uv=world_to_camera_view(scene,obj,subject); projected.append(tuple(uv))
            if uv.z<=o.near or not (0<=uv.x<=1 and 0<=uv.y<=1): findings.append({'shot':key,'frame':f,'kind':'offscreen_anchor'})
            previous=eye; previous_q=q.copy()
        marker=scene.timeline_markers.new(key,frame=a); marker.camera=obj
        reports[key]={**inspect(shot,plan['fps']),'evaluated_anchor_uv':projected}
    if findings and not allow_warnings: raise ValueError('native camera findings: '+json.dumps(findings[:20]))
    scene['director_version']=2; scene['director_plan']=json.dumps(plan,sort_keys=True)
    scene['arts_unity_plan']=digest(compiled); scene.frame_start=1; scene.frame_end=edit['source_frames']; scene.frame_set(1)
    scene.camera=next(m.camera for m in scene.timeline_markers if m.frame==1 and m.camera)
    return {'status':'native_keys_inserted_not_visually_approved','montage':edit,'findings':findings,'shots':reports}


def main():
    import bpy
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('stage','spec','out'): p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--allow-warnings',action='store_true'); a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    require(a.out.suffix=='.blend' and not a.out.exists() and a.stage.resolve()!=a.out.resolve(),'fresh blend output required')
    receipt=a.out.with_suffix('.json'); require(not receipt.exists(),'receipt exists')
    spec=json.loads(a.spec.read_text()); require(hashfile(a.stage)==spec['stage_sha256'],'stage digest mismatch')
    bpy.ops.wm.open_mainfile(filepath=str(a.stage),use_scripts=False)
    report=bake(bpy.context.scene,spec['plan'],spec['arts'],spec['bindings'],a.allow_warnings)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out)); receipt.write_text(json.dumps(report,indent=2,allow_nan=False))

if __name__=='__main__': main()
