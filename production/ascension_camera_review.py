"""Optional Blender camera adapter: render selected proposals on a work copy."""
import argparse
import json
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from studio.ascension import camera_candidates, visual_metrics, write_new


def subject_bounds(objects, graph):
    points=[]
    for obj in objects:
        if obj.type!='MESH' or obj.hide_render:
            raise ValueError('Select visible mesh objects for the intended crop')
        ev=obj.evaluated_get(graph)
        points.extend(ev.matrix_world@Vector(p) for p in ev.bound_box)
    if not points:
        raise ValueError('No subject geometry')
    lo=[min(p[i] for p in points) for i in range(3)]
    hi=[max(p[i] for p in points) for i in range(3)]
    return [lo,hi],points


def apply_camera(scene, camera, proposal):
    camera.location=proposal['position']
    direction=Vector(proposal['target'])-camera.location
    camera.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
    camera.data.type='PERSP'
    camera.data.sensor_fit='HORIZONTAL'
    camera.data.sensor_width=proposal['sensor_width_mm']
    camera.data.lens=proposal['lens_mm']
    camera.data.dof.focus_distance=proposal['focus_m']
    scene.camera=camera
    bpy.context.view_layer.update()


def review(blend, names, output, *, frame, scale='medium', count=4, render=False, percent=30):
    """Evaluate actual Blender projection; optional bounded render comparison.

    Occlusion rays sample subject mesh bounds and may hit empty bound corners.
    Treat them as conservative hints, not visibility certification.
    """
    blend=Path(blend).resolve(); output=Path(output).resolve()
    if not blend.is_file() or blend.suffix.lower()!='.blend':
        raise ValueError('Choose an existing working-copy .blend')
    if not 1<=count<=12 or not 10<=percent<=100:
        raise ValueError('Limit reviews to 1-12 candidates and 10-100% resolution')
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    if not scene.frame_start<=frame<=scene.frame_end:
        raise ValueError('Frame outside scene timeline')
    scene.frame_set(frame)
    graph=bpy.context.evaluated_depsgraph_get()
    objects=[scene.objects[n] for n in names]
    bounds,points=subject_bounds(objects,graph)
    subject_ids={o.name for o in objects}
    obstacles=[]
    for o in scene.objects:
        if o.type=='MESH' and not o.hide_render and o.name not in subject_ids:
            box,_=subject_bounds([o],graph)
            obstacles.append(box)
    aspect=scene.render.resolution_x*scene.render.pixel_aspect_x/(scene.render.resolution_y*scene.render.pixel_aspect_y)
    proposals=camera_candidates(bounds,scale=scale,aspect=aspect,obstacles=obstacles)
    output.mkdir(parents=True,exist_ok=False)
    data=bpy.data.cameras.new('Ascension review camera')
    camera=bpy.data.objects.new('Ascension review camera',data)
    scene.collection.objects.link(camera)
    scene.render.resolution_percentage=percent
    scene.render.image_settings.file_format='PNG'
    scene.render.use_file_extension=True
    results=[]
    for i,row in enumerate(proposals[:count],1):
        apply_camera(scene,camera,row)
        uv=[world_to_camera_view(scene,camera,p) for p in points]
        graph=bpy.context.evaluated_depsgraph_get()
        blocked=0
        for p in points:
            direction=p-camera.location
            hit,_,_,_,obj,_=scene.ray_cast(graph,camera.location,direction.normalized(),distance=direction.length)
            if hit and obj.original.name not in subject_ids:
                blocked+=1
        result={**row,'actual_bounds':[min(p.x for p in uv),min(p.y for p in uv),max(p.x for p in uv),max(p.y for p in uv)],
                'behind_camera':sum(p.z<=0 for p in uv),'ray_blocked_fraction':blocked/len(points)}
        if render:
            path=output/f'camera-{i:02}.png'
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            result['render']=path.name
            result['pixels']=visual_metrics(path)
        results.append(result)
    write_new(output/'camera-review.json',{'frame':frame,'subjects':names,'results':results,
              'scope':'geometric proposals and optional local renders; human review required'})
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--blend',required=True); p.add_argument('--subject',action='append',required=True)
    p.add_argument('--output',required=True); p.add_argument('--frame',type=int,required=True)
    p.add_argument('--scale',choices=('wide','medium','close','detail'),default='medium')
    p.add_argument('--count',type=int,default=4); p.add_argument('--percent',type=int,default=30)
    p.add_argument('--render',action='store_true'); args=p.parse_args()
    review(args.blend,args.subject,args.output,frame=args.frame,scale=args.scale,count=args.count,render=args.render,percent=args.percent)
