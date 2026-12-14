"""Fresh local ward benchmark: actual Forge meshes, editable stage and optional still."""
import argparse
import json
from pathlib import Path
from math import radians
import bpy
from mathutils import Vector
from forge.radawn_urban import build_radawn_district_plan
from forge.urban_builder import instantiate_ward
from forge.urban_grammar import audit
from studio.ascension import write_new


def run(output,*,ward='market_ward',seed=42,count=4,quality='preview',render=False):
    if type(count) is not int or not 1<=count<=12: raise ValueError('Review 1-12 buildings')
    root=Path(output).resolve(); root.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    plan=build_radawn_district_plan(seed=seed,ward=ward,street_start=(0,0),street_end=(0,48),
                                   layout_version=2,height_sampler=lambda x,y:0.)
    write_new(root/'plan.json',plan); write_new(root/'layout-audit.json',audit(plan))
    # Interleave both sides along the street for the benchmark view.
    plan['buildings'].sort(key=lambda b:(b['frontage'][1],b['side']))
    col=bpy.data.collections.new('Urban benchmark'); scene.collection.children.link(col)
    built=instantiate_ward(col,plan,quality=quality,max_buildings=count)
    # Neutral review ground and street; not a finished Radawn environment.
    def mat(name,color):
        m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); return m
    bpy.ops.mesh.primitive_plane_add(size=130,location=(0,24,-.015))
    bpy.context.object.name='Review terrain'; bpy.context.object.data.materials.append(mat('Review earth',(.18,.20,.15)))
    pts=plan['spine']; hw=plan['street_width_m']/2
    verts=[]
    for i,(x,y) in enumerate(pts):
        a,b=pts[max(0,i-1)],pts[min(len(pts)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1]; n=(dx*dx+dy*dy)**.5
        verts.extend([(x-dy/n*hw,y+dx/n*hw,0.),(x+dy/n*hw,y-dx/n*hw,0.)])
    mesh=bpy.data.meshes.new('Review road'); mesh.from_pydata(verts,[],[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(pts)-1)])
    road=bpy.data.objects.new('Review road',mesh); scene.collection.objects.link(road)
    mesh.materials.append(mat('Review cobble tone',(.26,.25,.22)))
    center=sum(b['anchor'].location.y for b in built)/len(built)
    bpy.ops.object.camera_add(location=(24,center-30,19)); camera=bpy.context.object
    camera.rotation_euler=(Vector((0,center,4))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=43; scene.camera=camera
    bpy.ops.object.light_add(type='SUN',rotation=(radians(32),radians(-25),radians(-28)))
    bpy.context.object.data.energy=2.6
    if not scene.world: scene.world=bpy.data.worlds.new('Review world')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.43,.53,.70,1)
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.45
    scene.render.engine='BLENDER_EEVEE_NEXT'
    scene.render.resolution_x=1920; scene.render.resolution_y=1080; scene.render.resolution_percentage=50
    scene.render.fps=24
    report={'ward':ward,'seed':seed,'quality':quality,'buildings':[{'id':b['id'],'roof_type':b['roof_type'],'validation':b['validation']} for b in built],
            'scope':'native Forge technical review; neutral environment; human art review required'}
    write_new(root/'report.json',report)
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'ward.blend'))
    if render:
        scene.render.image_settings.file_format='PNG'; scene.render.filepath=str(root/'ward.png')
        bpy.ops.render.render(write_still=True)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True); p.add_argument('--ward',default='market_ward')
    p.add_argument('--seed',type=int,default=42); p.add_argument('--count',type=int,default=4)
    p.add_argument('--quality',choices=('blockout','preview','production','cinematic'),default='preview')
    p.add_argument('--render',action='store_true'); a=p.parse_args()
    run(a.out,ward=a.ward,seed=a.seed,count=a.count,quality=a.quality,render=a.render)
