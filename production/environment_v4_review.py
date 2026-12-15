"""Genesis IV reproducible plan and native multi-view comparison.

Launch in a separate process. Native modes reset Blender to a fresh scene.
All accepted parcels are built, or the run rejects the explicit budget.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from math import atan2,hypot,radians,isfinite
from pathlib import Path
from time import perf_counter
from forge.environment_v4 import city_v4
from forge.environment_v3 import city_plan,inspect_city


def write(path,value):
    with Path(path).open('x',encoding='utf-8') as f: json.dump(value,f,indent=2)


def planning(spec):
    t=perf_counter(); baseline=city_plan(spec['city']); a=perf_counter()-t
    t=perf_counter(); plan=city_v4(spec); b=perf_counter()-t
    return plan,{'baseline_buildings':baseline['building_count'],'v4_buildings':plan['building_count'],
                 'landmarks':len(plan['landmarks']),'plazas':len(plan['plazas']),
                 'detail_counts':plan['detail_counts'],'rejected':len(plan['rejected']),
                 'baseline_seconds':a,'v4_seconds':b,'audit':inspect_city(plan),
                 'scope':'planning only; no render or triangle reduction asserted'}


def native(plan,out,mode,render,haze):
    import bpy
    from mathutils import Vector,Matrix
    from forge.urban_builder import instantiate_ward
    from forge.monumental_blender import build_ensemble
    from terrain.vegetation import build_procedural_shrub
    from studio.art_direction import resolve_profile
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene; start=perf_counter()
    root=bpy.data.collections.new('Genesis IV review'); scene.collection.children.link(root)
    built=[]
    for source in plan['wards']:
        ward=deepcopy(source)
        if not ward['buildings']: continue
        tiers={lot['id']:('cinematic' if mode=='fixed' else lot['detail']['quality']) for lot in ward['buildings']}
        if mode=='pigment':
            for lot in ward['buildings']: lot.pop('surface_memory',None)
        col=bpy.data.collections.new('Ward '+ward['ward']); root.children.link(col)
        built.extend(instantiate_ward(col,ward,quality_by_lot=tiers))
    for lot in plan['landmarks']:
        if not lot['composition']: raise ValueError('V4 review needs a compositional civic landmark')
        col=bpy.data.collections.new('Landmark '+lot['id']); root.children.link(col)
        built.append(build_ensemble(lot,col))
    if len(built)!=plan['building_count']+len(plan['landmarks']):
        raise RuntimeError('Incomplete native environment')
    def material(name,color):
        mat=bpy.data.materials.new(name); mat.diffuse_color=(*color,1); mat.use_nodes=True
        mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*color,1)
        return mat
    def box(name,center,size,mat,yaw=0.):
        bpy.ops.mesh.primitive_cube_add(size=1,location=center)
        obj=bpy.context.object; obj.name=name; obj.dimensions=size; obj.rotation_euler.z=yaw
        obj.data.materials.append(mat); return obj
    earth=material('Review ground',(.25,.28,.20)); roadmat=material('Review paving',(.29,.26,.22))
    stone=material('Square limestone',(.58,.51,.39)); wood=material('Bench timber',(.24,.13,.07))
    xs=[p[0] for p in plan['nodes'].values()]; ys=[p[1] for p in plan['nodes'].values()]
    cx=(min(xs)+max(xs))/2; cy=(min(ys)+max(ys))/2
    extent=max(max(xs)-min(xs),max(ys)-min(ys))+100
    box('Ground',(cx,cy,-.12),(extent,extent,.20),earth)
    for s in plan['streets']:
        pts=[plan['nodes'][s['from']],*s.get('via',[]),plan['nodes'][s['to']]]
        for a,b in zip(pts,pts[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            box('Street '+s['id'],((a[0]+b[0])/2,(a[1]+b[1])/2,-.01),
                (hypot(dx,dy)+.10,s.get('width',5.2),.02),roadmat,atan2(dy,dx))
    for p in plan['plazas']:
        x,y=p['center']; box(p['id'],(x,y,.01),(p['width'],p['depth'],.02),stone)
    for p in plan['public_props']:
        x,y,z=p['position']; z=.02
        if p['kind']=='bench':
            box(p['id']+' seat',(x,y,z+.48),(1.8,.45,.10),wood)
            for side in (-1,1):
                box(p['id']+' support',(x+side*.65,y,z+.20),(.18,.38,.4),stone)
        else:
            box(p['id'],(x,y,z+.22),(1.2,1.2,.44),stone)
            plant=build_procedural_shrub(seed=42,profile=resolve_profile('cinematic_anime'))
            root.objects.link(plant); plant.location=(x,y,z+.44); plant.scale=(.65,.65,.65)
    bpy.ops.object.light_add(type='SUN',rotation=(radians(35),radians(-28),radians(-22)))
    bpy.context.object.data.energy=2.5
    if not scene.world: scene.world=bpy.data.worlds.new('Review sky')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.45,.55,.72,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.45
    if haze:
        mat=bpy.data.materials.new('Review atmosphere'); mat.use_nodes=True
        nt=mat.node_tree; nt.nodes.clear()
        outnode=nt.nodes.new('ShaderNodeOutputMaterial'); vol=nt.nodes.new('ShaderNodeVolumePrincipled')
        vol.inputs['Density'].default_value=haze; vol.inputs['Color'].default_value=(.82,.88,1,1)
        vol.inputs['Anisotropy'].default_value=.15; nt.links.new(vol.outputs['Volume'],outnode.inputs['Volume'])
        box('Review atmospheric volume',(cx,cy,extent/4),(extent,extent,extent/2),mat)
    scene.render.engine='BLENDER_EEVEE_NEXT'; scene.render.fps=24; scene.render.resolution_percentage=50
    scene.render.image_settings.file_format='PNG'
    cameras=[]
    for c in plan['cameras']:
        bpy.ops.object.camera_add(location=c['position']); camera=bpy.context.object
        camera.name='View '+c['id']
        forward=(Vector(c['target'])-camera.location).normalized()
        right=forward.cross(Vector(c.get('up',[0,0,1]))).normalized()
        up=right.cross(forward)
        camera.rotation_euler=Matrix((right,up,-forward)).transposed().to_euler()
        camera.data.sensor_fit='HORIZONTAL'; camera.data.sensor_width=c.get('sensor_mm',36.)
        camera.data.lens=c['lens_mm']; camera.data.clip_end=1000.
        cameras.append((c,camera))
    scene.camera=cameras[0][1]
    scene.render.resolution_x,scene.render.resolution_y=cameras[0][0]['resolution']
    bpy.context.view_layer.update(); graph=bpy.context.evaluated_depsgraph_get()
    meshes=vertices=triangles=0
    for obj in scene.objects:
        if obj.type!='MESH' or obj.hide_render: continue
        ev=obj.evaluated_get(graph); mesh=ev.to_mesh()
        try:
            mesh.calc_loop_triangles(); meshes+=1; vertices+=len(mesh.vertices); triangles+=len(mesh.loop_triangles)
        finally: ev.to_mesh_clear()
    stats={'meshes':meshes,'vertices':vertices,'triangles':triangles,'materials':len(bpy.data.materials),
           'build_seconds':perf_counter()-start}
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'city.blend'))
    images=[]
    if render:
        for i,(c,camera) in enumerate(cameras):
            scene.camera=camera; scene.render.resolution_x,scene.render.resolution_y=c['resolution']
            path=out/f'view-{i:02d}.png'; scene.render.filepath=str(path)
            t=perf_counter(); bpy.ops.render.render(write_still=True)
            if not path.is_file(): raise RuntimeError('Missing beauty evidence')
            images.append({'camera':c['id'],'file':path.name,'seconds':perf_counter()-t,'sha256':sha256(path.read_bytes()).hexdigest()})
    from production.environment_v4_compare import file_hash
    from forge.surface_memory import digest
    settings={'engine':scene.render.engine,'fps':scene.render.fps/scene.render.fps_base,
              'resolution_percent':scene.render.resolution_percentage,'haze':haze,
              'view_transform':scene.view_settings.view_transform,'look':scene.view_settings.look,
              'exposure':scene.view_settings.exposure,'gamma':scene.view_settings.gamma,
              'blender_version':bpy.app.version_string}
    return {'mode':mode,'stats':stats,'images':images,'native_buildings':len(built),
            'plan_digest':digest(plan),'stage_sha256':file_hash(out/'city.blend'),'render_settings':settings,
            'validation':[{'id':r['id'],'validation':r['validation']} for r in built],
            'scope':'native technical evidence; creator artistic review required'}


def run(spec,out,*,plan_only=False,render=False,mode='adaptive',max_buildings=64,haze=0.):
    if type(max_buildings) is not int or not 1<=max_buildings<=96 or not isfinite(haze) or not 0<=haze<=.01:
        raise ValueError('Invalid local resource budget')
    if mode not in ('adaptive','fixed','pigment') or (plan_only and render): raise ValueError('Invalid review mode')
    plan,report=planning(spec)
    if plan['building_count']>max_buildings or len(plan['landmarks'])>4:
        raise ValueError('City exceeds review budget; use a smaller manifest')
    root=Path(out).resolve(); root.mkdir(parents=True,exist_ok=False)
    write(root/'plan.json',plan); write(root/'planning-report.json',report)
    if not plan_only: write(root/'native-report.json',native(plan,root,mode,render,haze))
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('spec'); p.add_argument('--out',required=True)
    p.add_argument('--plan-only',action='store_true'); p.add_argument('--render',action='store_true')
    p.add_argument('--mode',choices=('adaptive','fixed','pigment'),default='adaptive')
    p.add_argument('--max-buildings',type=int,default=64); p.add_argument('--haze',type=float,default=0.)
    a=p.parse_args(); print(json.dumps(run(json.loads(Path(a.spec).read_text(encoding='utf-8')),a.out,
        plan_only=a.plan_only,render=a.render,mode=a.mode,max_buildings=a.max_buildings,haze=a.haze),indent=2))
