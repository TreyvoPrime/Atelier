"""Render Bridge V5: 20-second Radawn architectural qualification candidate.
Reuses Atelier's actual Radawn layout, settlement kit and cel shader.
No character proxies, no claim of approved Radawn master or actor qualification.
"""
import argparse
import json
import sys
from pathlib import Path
from math import cos, sin, pi, radians
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))

def main():
    import bpy
    from mathutils import Vector
    from studio.architecture import Kit, linear
    from studio.world import layout
    from cinematography.arts_blender import bake
    p=argparse.ArgumentParser(); p.add_argument('--out',required=True,type=Path)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]); a.out.mkdir(parents=True,exist_ok=True)
    if (a.out/'scene.blend').exists(): raise ValueError('refuse existing output')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    spec=json.loads((ROOT/'productions/roses/radawn.json').read_text(encoding='utf8'))
    parcels=layout(spec); Kit(spec,stylized=True,quality='preview').build(parcels)
    scene.world=bpy.data.worlds.new('Radawn afternoon'); scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(*linear('a1c7e6'),1); bg.inputs['Strength'].default_value=.75
    light=bpy.data.lights.new('Sun','SUN'); light.energy=3.5; light.color=(1,.84,.68); light.angle=radians(5)
    sun=bpy.data.objects.new('Sun',light); scene.collection.objects.link(sun)
    sun.rotation_euler=Vector((.5,.55,-.85)).to_track_quat('-Z','Y').to_euler()
    scene.render.engine='BLENDER_EEVEE_NEXT'; scene.render.fps=24; scene.render.fps_base=1
    scene.render.resolution_x=1280; scene.render.resolution_y=720; scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'; scene.render.image_settings.file_format='PNG'
    bpy.context.view_layer.update()
    # Explicit composition anchors calibrated to the existing Kit's layout.
    # Empty objects are camera targets only; all visible geometry comes from the existing kit.
    bindings={}
    def target(name,point,allowed=()):
        ob=bpy.data.objects.new('Arts target | '+name,None); scene.collection.objects.link(ob); ob.location=point
        bindings[name]={'object':ob.name,'visible_meshes':list(allowed)}
    def meshes(prefix):
        return [o.name for o in scene.objects if o.type=='MESH' and o.name.startswith(prefix)]
    target('city',(0,3,9))
    target('street',(0,0,4))
    target('facade',(-2,5.46,5.1),meshes('Arcade column'))
    target('pediment',(0,4.45,12.1),meshes('Pediment')+meshes('Entablature'))
    target('banner',(7.55,-3.03,5.96),meshes('Pennant pleat')+meshes('Staff'))
    target('hall',(6,5.46,5.1),meshes('Arcade column'))
    target('dome',(0,6.1,16),meshes('Dome')+meshes('Rotunda'))
    data=[
      ('01-aerial',4,'city',[[-2,-48,28],[0,-36,23],[2,-28,18]],'zoom',24,28,['city'],[0,0,0],11),
      ('02-avenue',3,'street',[[2,-22,-1.6],[-1,-12,-1.6]],'zoom',28,32,['street'],[0,0,0],8),
      ('03-arcade',3,'facade',[[1,-8,0],[0,-5,0]],'zoom',35,50,['facade'],[0,0,0],4),
      ('04-dolly-zoom',3,'pediment',[[0,-9,0],[0,-18,0]],'dolly_zoom',35,70,['pediment'],[0,0,0],5.6),
      ('05-rack-focus',3,'banner',[[-3.5,-7,-.3],[-3.5,-7,-.3]],'zoom',28,28,['banner','hall'],[-1,3,0],1.4),
      ('06-reveal',4,'dome',[[1,-30,4],[-2,-42,13]],'zoom',35,28,['dome'],[0,0,0],8)]
    shots=[]; arts={}
    for name,seconds,subject,path,mode,l0,l1,focus,aim,aperture in data:
        count=seconds*24
        shots.append({'id':name,'purpose':name,'subject':None,'seconds':seconds,'lens':l0,'movement':'static','transition':'cut','eye':path[0],'aim':[0,0,0]})
        arts[name]={'id':name,'anchor':subject,'path':[[round(i*(count-1)/(len(path)-1)),v] for i,v in enumerate(path)],
                    'profile':'revealing','optics':{'mode':mode,'start':l0,'end':l1,'aperture':aperture},
                    'focus':focus,'aim_offset':aim}
    plan={'scene':'Radawn-Arts-Architectural-Qualification','location':'radawn','fps':24,'shots':shots,'audio':[]}
    report=bake(scene,plan,arts,bindings,allow_warnings=True)
    fatal=[r for r in report['findings'] if r['kind'] in ('path_intersection','clearance_probe','offscreen_anchor')]
    if fatal: raise ValueError('camera path qualification failed: '+json.dumps(fatal[:20]))
    report.update({'schema':1,'revision':'V1-Architectural-Review','source':'Atelier Radawn procedural draft kit',
                   'character_qualification':'not_in_scope','visual_status':'not_rendered','fps':24,
                   'frame_start':1,'frame_end':scene.frame_end,'camera':scene.camera.name,'parcel_count':len(parcels['lots'])})
    assert scene.frame_end==480
    bpy.ops.file.pack_all()
    if bpy.data.libraries or any(i.source=='FILE' and not i.packed_file for i in bpy.data.images):
        raise ValueError('external asset dependency')
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'scene.blend'),compress=True)
    (a.out/'qualification.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf8')
    print('CINEMATIC ARTS RADAWN BUILD OK',flush=True)

if __name__=='__main__': main()
