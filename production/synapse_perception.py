"""Local Blender observations, explicit entity bindings; never saves source stages."""
import argparse
import json
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from studio.synapse_evidence import file_hash
from studio.ascension import visual_metrics, write_new


def inspect_scene(scene, bindings, frame):
    if not scene.camera or type(frame) is not int or not scene.frame_start<=frame<=scene.frame_end:
        raise ValueError('Active camera and valid frame required')
    scene.frame_set(frame); bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get(); camera=scene.camera.evaluated_get(graph)
    if camera.data.type not in ('PERSP','ORTHO'): raise ValueError('Perspective or orthographic camera required')
    result={}
    for eid,b in sorted(bindings.items()):
        obj=scene.objects.get(b['object'])
        if obj is None or not b.get('asset_revision'): raise ValueError('Unresolved entity binding: '+eid)
        ev=obj.evaluated_get(graph)
        row={'object':obj.name,'asset_revision':b['asset_revision'],'type':obj.type,
             'world_matrix':[list(v) for v in ev.matrix_world],'hide_render':obj.hide_render}
        if obj.type=='MESH':
            points=[ev.matrix_world@Vector(p) for p in ev.bound_box]
            uv=[world_to_camera_view(scene,camera,p) for p in points]
            row['world_bounds']=[[min(p[i] for p in points),max(p[i] for p in points)] for i in range(3)]
            row['projected_bounds']=[min(p.x for p in uv),min(p.y for p in uv),max(p.x for p in uv),max(p.y for p in uv)]
            row['depth_range']=[min(p.z for p in uv),max(p.z for p in uv)]
            row['bounds_corners_in_frame']=sum(0<=p.x<=1 and 0<=p.y<=1 and camera.data.clip_start<=p.z<=camera.data.clip_end for p in uv)
        elif obj.type=='ARMATURE':
            row['joints']={b.name:list(ev.matrix_world@b.head) for b in ev.pose.bones}
        result[eid]=row
    return {'frame':frame,'camera':{'object':camera.name,'type':camera.data.type,'lens_mm':camera.data.lens,
                'world_matrix':[list(v) for v in camera.matrix_world]},'entities':result,
            'scope':'evaluated geometry, projected AABBs and joint positions; not pixel visibility'}


def capture(blend, bindings, output, *, revision, world_revision, shot, frame, render=False, percent=30):
    blend=Path(blend); output=Path(output).resolve()
    if not blend.is_file() or blend.suffix.lower()!='.blend' or not all((revision,world_revision,shot)) or not 10<=percent<=100 or not bindings:
        raise ValueError('Provide a local working-copy stage, bindings and pinned revisions')
    stage_hash=file_hash(blend)
    output.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.open_mainfile(filepath=str(blend.resolve()),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    geometry=inspect_scene(scene,bindings,frame)
    scene.render.resolution_percentage=percent
    settings={'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y],
              'percent':percent,'fps':scene.render.fps/scene.render.fps_base,
              'view_transform':scene.view_settings.view_transform}
    record={'version':'atelier.observation/1','revision':revision,'world_revision':world_revision,
            'shot':shot,'stage_sha256':stage_hash,'bindings':bindings,'render_settings':settings,**geometry,
            'unavailable':['depth pixels','semantic masks','motion vectors','normal pixels','occlusion measurement']}
    if render:
        scene.render.image_settings.file_format='PNG'; scene.render.use_file_extension=True
        scene.render.filepath=str(output/'beauty.png')
        bpy.ops.render.render(write_still=True)
        record['beauty_sha256']=file_hash(output/'beauty.png')
        record['pixels']=visual_metrics(output/'beauty.png')
    else: record['unavailable'].append('beauty render')
    write_new(output/'observation.json',record)
    return record


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('blend','bindings','output','revision','world-revision','shot'):
        p.add_argument('--'+key,required=True)
    p.add_argument('--frame',type=int,required=True); p.add_argument('--percent',type=int,default=30)
    p.add_argument('--render',action='store_true'); a=p.parse_args()
    bindings=json.loads(Path(a.bindings).read_text(encoding='utf-8'))
    capture(a.blend,bindings,a.output,revision=a.revision,world_revision=a.world_revision,shot=a.shot,frame=a.frame,render=a.render,percent=a.percent)
