"""Bounded local Genesis V3 native Forge study; fresh scene only."""
import argparse
import json
from pathlib import Path
from math import radians,hypot,atan2

def run(spec,out,count=8,render=False):
    import bpy
    from mathutils import Vector
    from forge.environment_v3 import city_plan,inspect_city
    from forge.urban_builder import instantiate_ward
    from forge.environment_landmarks import landmark_spec
    from forge.engine import ArchitectureForge
    if type(count) is not int or not 1<=count<=24: raise ValueError('Building budget 1..24')
    plan=city_plan(spec); audit=inspect_city(plan)
    if not audit['passed']: raise ValueError(str(audit))
    if len(plan['landmarks'])>4: raise ValueError('Review at most four landmarks')
    out=Path(out).resolve(); out.mkdir(parents=True,exist_ok=False)
    (out/'plan.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    collection=bpy.data.collections.new('Genesis review'); scene.collection.children.link(collection)
    built=[]; remaining=count
    for ward in plan['wards']:
        if remaining and ward['buildings']:
            rows=instantiate_ward(collection,ward,quality='production',max_buildings=min(remaining,2))
            built.extend(rows); remaining-=len(rows)
    for lot in plan.get('landmarks',[]):
        if bpy.data.collections.get('Forge | '+lot['id']): raise ValueError('Duplicate collection')
        result=ArchitectureForge(scene=scene).generate(landmark_spec(lot),origin=(0,0),quality='production')
        if not result['validation']['passed']: raise ValueError('Landmark native validation failed')
        col=bpy.data.collections[result['collection']]
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        for obj in col.all_objects:
            if obj.type=='MESH':
                ev=obj.evaluated_get(graph)
                for corner in ev.bound_box:
                    p=ev.matrix_world@Vector(corner)
                    if abs(p.x)>lot['width_m']/2+3 or abs(p.y)>lot['depth_m']/2+3:
                        raise ValueError('Landmark exceeds reservation')
        anchor=bpy.data.objects.new('Landmark_'+lot['id'],None); col.objects.link(anchor)
        for obj in list(col.all_objects):
            if obj!=anchor and obj.parent is None:
                obj.parent=anchor; obj.matrix_parent_inverse.identity()
        anchor.location=(lot['x'],lot['y'],0); anchor.rotation_euler.z=radians(lot['yaw_deg'])
        built.append({'id':lot['id'],'anchor':anchor,'validation':result['validation']})
    if not built: raise ValueError('No buildings built')
    cx=sum(r['anchor'].location.x for r in built)/len(built)
    cy=sum(r['anchor'].location.y for r in built)/len(built)
    def material(name,color):
        m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
        m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*color,1)
        return m
    groundmat=material('Review earth',(.24,.25,.20)); roadmat=material('Review road',(.28,.26,.23))
    bpy.ops.mesh.primitive_plane_add(size=300,location=(cx,cy,-.03))
    bpy.context.object.data.materials.append(groundmat)
    for street in plan['streets']:
        pts=[plan['nodes'][street['from']],*street.get('via',[]),plan['nodes'][street['to']]]
        for a,b in zip(pts,pts[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]; length=hypot(dx,dy)
            bpy.ops.mesh.primitive_cube_add(size=1,location=((a[0]+b[0])/2,(a[1]+b[1])/2,0))
            road=bpy.context.object; road.dimensions=(length,street.get('width',5.2),.025); road.rotation_euler.z=atan2(dy,dx)
            road.data.materials.append(roadmat)
    bpy.ops.object.camera_add(location=(cx+65,cy-85,65))
    camera=bpy.context.object; camera.rotation_euler=(Vector((cx,cy,4))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=36; scene.camera=camera
    bpy.ops.object.light_add(type='SUN',rotation=(radians(35),radians(-28),radians(-22)))
    bpy.context.object.data.energy=2.5
    if not scene.world: scene.world=bpy.data.worlds.new('Review sky')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.45,.55,.72,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45
    scene.render.engine='BLENDER_EEVEE_NEXT'; scene.render.resolution_x=1920; scene.render.resolution_y=1080
    scene.render.resolution_percentage=50; scene.render.fps=24
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'city.blend'))
    if render:
        scene.render.image_settings.file_format='PNG'; scene.render.filepath=str(out/'city.png')
        bpy.ops.render.render(write_still=True)
        if not (out/'city.png').is_file(): raise RuntimeError('Missing rendered evidence')
    report={'planned':audit,'built':[{'id':r['id'],'validation':r['validation']} for r in built],
            'rendered':render,'scope':'technical study; artistic review required'}
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec'); p.add_argument('--out',required=True); p.add_argument('--count',type=int,default=8); p.add_argument('--render',action='store_true')
    a=p.parse_args(); run(json.loads(Path(a.spec).read_text(encoding='utf-8')),a.out,a.count,a.render)
