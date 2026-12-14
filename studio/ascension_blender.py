"""Opt-in camera, rig and effects adapters for local working-copy stages."""
from math import atan2, degrees, hypot, radians
from pathlib import Path
import json
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from studio.ascension_camera import candidates, image_metrics
from studio.ascension_support import petal_track, effect_envelope, world_at


def mesh_bounds(objects):
    graph=bpy.context.evaluated_depsgraph_get()
    points=[]
    for obj in objects:
        if obj.type!='MESH' or obj.hide_render:
            raise ValueError('Choose visible mesh objects')
        ev=obj.evaluated_get(graph)
        points.extend(ev.matrix_world@Vector(p) for p in ev.bound_box)
    if not points:raise ValueError('No evaluated mesh bounds')
    return [[min(v[i] for v in points) for i in range(3)],[max(v[i] for v in points) for i in range(3)]]


def ray_review(scene, camera, subject_names, box):
    lo,hi=box
    points=[Vector([(a+b)/2 for a,b in zip(lo,hi)])]
    points.extend(Vector((x,y,z)) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2]))
    graph=bpy.context.evaluated_depsgraph_get()
    eye=Vector(camera['position']);blocked=[];hits=0
    for p in points:
        v=p-eye
        hit,_,_,_,obj,_=scene.ray_cast(graph,eye,v.normalized(),distance=v.length+.002)
        if hit and obj:
            if obj.original.name in subject_names:hits+=1
            else:blocked.append(obj.original.name)
    return {'subject_hits':hits,'blocked_samples':len(blocked),'blockers':sorted(set(blocked))}


def review_cameras(scene, subjects, obstacles, output, *, frame, count=2, width=384, scale='medium', axis=None):
    """Render a small matched camera comparison. Never save the input stage."""
    if not scene.frame_start<=frame<=scene.frame_end or not 1<=count<=3 or not 160<=width<=640:
        raise ValueError('Review limits: in-range frame, 1-3 stills, 160-640 pixels wide')
    if not subjects or set(subjects)&set(obstacles):raise ValueError('Separate subject and obstacle names')
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    scene.frame_set(frame);bpy.context.view_layer.update()
    box=mesh_bounds([scene.objects[n] for n in subjects])
    boxes=[mesh_bounds([scene.objects[n]]) for n in obstacles]
    render=scene.render
    aspect=render.resolution_x*render.pixel_aspect_x/(render.resolution_y*render.pixel_aspect_y)
    height=max(2,round(width/aspect/2)*2)
    if height>640:raise ValueError('Preview height exceeds 640 pixels')
    proposed=candidates(box,aspect=width/height,obstacles=boxes,scale=scale,axis=axis)
    original=scene.camera
    old=(render.resolution_x,render.resolution_y,render.resolution_percentage,render.pixel_aspect_x,render.pixel_aspect_y,render.filepath,render.image_settings.file_format,render.use_file_extension)
    rows=[];rendered=0
    from studio.inspector import inspect_rendered_image
    try:
        render.resolution_x,render.resolution_y,render.resolution_percentage=width,height,100
        render.pixel_aspect_x=render.pixel_aspect_y=1
        render.image_settings.file_format='PNG';render.use_file_extension=True
        for candidate in proposed:
            if not candidate['eligible']:continue
            c=candidate['camera'];r=ray_review(scene,c,set(subjects),box)
            if not r['subject_hits'] or r['blocked_samples']:
                rows.append({'id':candidate['id'],'ray_review':r,'rendered':False});continue
            data=bpy.data.cameras.new('AscensionReview');obj=bpy.data.objects.new('AscensionReview',data)
            scene.collection.objects.link(obj)
            try:
                obj.location=c['position'];obj.rotation_euler=(Vector(c['target'])-obj.location).to_track_quat('-Z','Y').to_euler()
                data.lens=c['lens_mm'];data.sensor_fit='HORIZONTAL';data.sensor_width=36
                data.clip_start=.01;data.dof.use_dof=False
                scene.camera=obj;bpy.context.view_layer.update()
                pts=[world_to_camera_view(scene,obj,Vector((x,y,z))) for x in (box[0][0],box[1][0]) for y in (box[0][1],box[1][1]) for z in (box[0][2],box[1][2])]
                if any(p.z<=0 or not 0<=p.x<=1 or not 0<=p.y<=1 for p in pts):
                    rows.append({'id':candidate['id'],'ray_review':r,'rendered':False,'reason':'Blender projection cropped'});continue
                name=f'ascension-camera-{rendered+1:02d}.png';path=output/name
                render.filepath=str(path);bpy.ops.render.render(write_still=True,scene=scene.name)
                rows.append({'id':candidate['id'],'ray_review':r,'rendered':True,'image':name,'camera':c,'metrics':image_metrics(path),'existing_inspector':inspect_rendered_image(path),'actual_headroom':1-max(p.y for p in pts)})
                rendered+=1
            finally:
                scene.camera=original;bpy.data.objects.remove(obj,do_unlink=True);bpy.data.cameras.remove(data)
            if rendered>=count:break
    finally:
        scene.camera=original
        render.resolution_x,render.resolution_y,render.resolution_percentage,render.pixel_aspect_x,render.pixel_aspect_y,render.filepath,render.image_settings.file_format,render.use_file_extension=old
    report={'frame':frame,'proposals':len(proposed),'rendered':rendered,'rows':rows,'scope':'matched stills; conservative sample visibility, no artistic approval'}
    (output/'ascension-camera-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


def qualify_character(rig, bindings, *, required_shapes=()):
    """Reuse the existing rig inspector and report explicit v2 adapter requirements."""
    from rigging.validation import inspect_rig
    scene=bpy.context.scene
    if rig.type!='ARMATURE':raise ValueError('Expected an armature')
    meshes=[o for o in scene.objects if o.type=='MESH' and o.find_armature()==rig]
    report=inspect_rig(rig,meshes,run_pose_tests=False)
    shapes={k.name for m in meshes if m.data.shape_keys for k in m.data.shape_keys.key_blocks}
    missing=[]
    for side,entry in bindings.items():
        b=rig.pose.bones.get(entry['end'])
        if b is None or not b.parent or not b.parent.parent or not b.parent.parent.parent:
            missing.append(side)
    conflicts=bool(rig.parent or rig.constraints or any(b.constraints for b in rig.pose.bones) or max(abs(v-1) for v in rig.scale)>1e-5)
    ad=rig.animation_data
    conflicts=conflicts or bool(ad and (ad.action or any(not t.mute and len(t.strips) for t in ad.nla_tracks)))
    absent=sorted(set(required_shapes)-shapes)
    limb_set_ok=set(bindings) in ({'L','R'},{'FL','FR','HL','HR'})
    return {'existing_rig_inspection':report,'missing_limb_chains':missing,'missing_shapes':absent,'rig_conflicts':conflicts,'gait_adapter_ready':bool(report.get('passed') and limb_set_ok and not missing and not conflicts),'scope':'qualification only; no repair, deformation playback or art approval'}


def apply_world_snapshot(scene, world, frame):
    """Bridge authored world time to the existing shared effects state."""
    from studio.effects_forge import SharedSceneState
    sample=world_at(world,frame);x,y,_=sample['wind']
    state=SharedSceneState.read_from_scene(scene)
    state.data.update({'wind_speed':hypot(x,y),'wind_direction_deg':degrees(atan2(y,x)),'seed':world['seed'],'frame_rate':world['fps']})
    return {'state':state.write_to_scene(scene),'activity':sample['actors']}


def bake_petal(obj, origin, ground_z, wind, frames, fps, *, start=1):
    """Bake a supplied detached petal on a clean working-copy mesh."""
    if obj.type!='MESH' or obj.parent or obj.animation_data or obj.constraints:
        raise ValueError('Use an unparented, unanimated detached petal copy')
    rows=petal_track(origin,ground_z,wind,frames,fps)
    obj.rotation_mode='XYZ';base=obj.rotation_euler.copy()
    for r in rows:
        f=start+r['frame']-1
        obj.location=r['location'];obj.rotation_euler=base;obj.rotation_euler.x+=radians(r['roll_deg'])
        obj.keyframe_insert('location',frame=f);obj.keyframe_insert('rotation_euler',frame=f)
    return len(rows)


def bake_effect_input(socket,start,end,attack,release,peak):
    """Animate a chosen scalar input on a separate, authored effect material."""
    if socket.is_linked or not isinstance(socket.default_value,(int,float)):
        raise ValueError('Supply an unlinked scalar socket')
    for r in effect_envelope(start,end,attack,release,peak):
        socket.default_value=r['intensity'];socket.keyframe_insert('default_value',frame=r['frame'])
