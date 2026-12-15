"""Frugal local runner: plan once, execute supported native changes, reuse exact results."""
import argparse
import json
from math import isclose
from pathlib import Path
import platform
import shutil
from time import perf_counter
from studio.accelerator_v10 import compile_directive, digest, file_hash, artifact_manifest, verified_reuse, summarize

ROOT=Path(__file__).resolve().parents[1]


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path,value):
    with Path(path).open('x',encoding='utf8') as f: json.dump(value,f,indent=2,allow_nan=False)


def code_pins():
    # Conservative full local Python/JSON implementation closure. No asset inventory scan.
    result={}
    for name in ('studio','production','engine','forge','terrain','geometry','materials','lighting','director','cinematography','rigging','storyforge','audio'):
        for p in sorted((ROOT/name).rglob('*')):
            if p.is_file() and p.suffix in ('.py','.json'):
                result[p.relative_to(ROOT).as_posix()]=file_hash(p)
    return result


def prepare(folder,directive,runtime,dependencies):
    from studio.direction import validate
    from studio.execution import require_review
    folder=Path(folder).resolve(strict=True)
    if not isinstance(runtime,str) or not runtime.strip(): raise ValueError('Explicit host/GPU/driver identity required')
    plan=read(folder/'plan.json'); validate(plan)
    compiled=compile_directive(plan,directive)
    if compiled['route']=='operator_required': return compiled
    review=read(folder/'review.json'); quality=review['quality']
    if review['blockout'] or quality not in ('preview','final') or plan.get('lighting_mode') or plan.get('art_direction') or plan.get('audio'):
        raise ValueError('Unsupported review stage: use established production route for custom profiles, audio or lighting rigs')
    mode=('vertical-1080p' if quality=='final' else 'vertical-preview') if plan.get('format')=='vertical-30' else ('1080p' if quality=='final' else 'animatic')
    review_pin=require_review(folder,plan,mode); validate(compiled['draft'])
    deps={str(Path(p).resolve(strict=True)):file_hash(Path(p).resolve(strict=True)) for p in dependencies}
    sidecars={p:file_hash(folder/p) for p in ('layout.json','asset-sources.json','dressing.json') if (folder/p).is_file()}
    # Hash all source evidence through require_review; pin plan bytes and sidecars separately.
    identity={'version':'atelier.frugal.native/1','folder':str(folder),'directive':directive,'review':review_pin,'quality':quality,
              'plan_file':file_hash(folder/'plan.json'),'sidecars':sidecars,'dependencies':deps,'runtime':runtime,
              'platform':platform.platform(),'code_digest':digest(code_pins())}
    return {'route':'native_candidate','identity':identity,'approval_digest':digest(identity),'compiled':compiled}


def static_id(data):
    if data.library or data.override_library or data.animation_data:
        raise ValueError('Linked, overridden or animated datablock requires normal revision')


def binding(scene,op,bpy):
    from studio.direction import shot_camera
    from production.accelerator_v9 import property_binding
    kind,target=op['op'],op['target']
    if kind.startswith('camera.'):
        cam=shot_camera(scene,target); data=cam.data
        if data.users!=1 or data.library or data.override_library or (data.animation_data and data.animation_data.drivers):
            raise ValueError('Shared, linked or driven optics')
        return property_binding(cam,kind.split('.')[1])
    if kind in ('light.energy','light.radius','light.sun_angle'):
        obj=scene.objects.get(target)
        if obj is None or obj.type!='LIGHT' or obj.data.users!=1: raise ValueError('Need one existing unshared light')
        static_id(obj.data)
        if obj.data.use_nodes: raise ValueError('Node-driven light unsupported')
        if kind=='light.radius':
            if obj.data.type not in ('POINT','SPOT'): raise ValueError('Radius requires point or spot light')
            return obj.data,'shadow_soft_size'
        if kind=='light.sun_angle':
            if obj.data.type!='SUN': raise ValueError('Angle requires sun light')
            return obj.data,'angle'
        return obj.data,'energy'
    if kind in ('material.roughness','material.metallic','material.specular'):
        mat=bpy.data.materials.get(target)
        if mat is None or not mat.use_nodes or mat.node_tree is None: raise ValueError('Need an existing node material')
        static_id(mat); static_id(mat.node_tree)
        nodes=[n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
        if len(nodes)!=1: raise ValueError('Need one Principled BSDF')
        node=nodes[0]; field={'material.roughness':'Roughness','material.metallic':'Metallic','material.specular':'Specular IOR Level'}[kind]
        socket=node.inputs.get(field)
        if socket is None or socket.is_linked: raise ValueError(field+' is linked or unavailable')
        # Reject unused materials: changes must have an actual scene target.
        if not any(o.type=='MESH' and any(s.material==mat for s in o.material_slots) for o in scene.objects):
            raise ValueError('Material not assigned to a scene mesh')
        return socket,'default_value'
    raise ValueError('Unimplemented operation')


def verify_values(scene,compiled,which,bpy):
    from studio.direction import shot_ranges,shot_camera
    from production.accelerator_v9 import property_binding
    for op in compiled['operations']:
        if not op['op'].startswith('camera.'):
            obj,attr=binding(scene,op,bpy)
            if not isclose(getattr(obj,attr),op[which],rel_tol=1e-6,abs_tol=1e-6): raise ValueError('Native value mismatch: '+op['target'])
    for shot,a,b in shot_ranges(compiled['draft']):
        ops=[op for op in compiled['operations'] if op['op'].startswith('camera.') and op['target']==shot['id']]
        if not ops: continue
        for frame in range(a,b+1):
            scene.frame_set(frame); cam=shot_camera(scene,shot['id']).evaluated_get(bpy.context.evaluated_depsgraph_get())
            for op in ops:
                obj,attr=property_binding(cam,op['op'].split('.')[1])
                if not isclose(getattr(obj,attr),op[which],rel_tol=1e-6,abs_tol=1e-6): raise ValueError('Evaluated optics mismatch: '+shot['id'])


def native(folder,out,prepared,dependencies):
    import bpy
    from PIL import Image,ImageDraw
    from studio.cinema import panel
    from studio.direction import shot_camera,shot_ranges,validate
    from studio.world import fingerprint
    from studio.execution import record_board,blockers
    from studio.inspector import inspect_stage
    from studio.accelerator_v8 import image_delta
    from production.accelerator_v3 import check_stage,external_files
    compiled=prepared['compiled']; plan=compiled['draft']; old=read(folder/'plan.json'); identity=prepared['identity']
    bpy.ops.wm.open_mainfile(filepath=str(folder/'stage.blend'),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; check_stage(scene,bpy)
    if len(bpy.data.scenes)!=1 or scene['plan_revision']!=fingerprint(old) or json.loads(scene['director_plan'])!=old or scene.frame_start!=1 or scene.frame_end!=compiled['timeline_frames'] or scene.render.fps!=plan['fps'] or scene.render.fps_base!=1:
        raise ValueError('Exact reviewed Cinema stage required')
    if external_files(bpy,dependencies)!=identity['dependencies']: raise ValueError('External dependency mismatch')
    markers=[m for m in scene.timeline_markers if m.camera]
    ranges=list(shot_ranges(plan))
    if len(markers)!=len(ranges) or any(sum(m.name==s['id'] and m.frame==a and m.camera==shot_camera(scene,s['id']) for m in markers)!=1 for s,a,b in ranges):
        raise ValueError('Unexpected camera markers')
    # Resolve all operations and validate before changing any value.
    bindings=[(op,*binding(scene,op,bpy)) for op in compiled['operations']]
    verify_values(scene,compiled,'before',bpy)
    for op,obj,attr in bindings: setattr(obj,attr,op['after'])
    verify_values(scene,compiled,'after',bpy)
    scene['director_plan']=json.dumps(plan,sort_keys=True); scene['plan_revision']=fingerprint(plan); scene['status']='draft'
    scene.frame_set(1); scene.camera=shot_camera(scene,plan['shots'][0]['id'])
    write(out/'plan.json',plan)
    for name in identity['sidecars']: shutil.copyfile(folder/name,out/name)
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(out/'stage.blend'),copy=True,compress=True,relative_remap=True): raise RuntimeError('Candidate save failed')
    bpy.ops.wm.open_mainfile(filepath=str(out/'stage.blend'),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; check_stage(scene,bpy)
    if external_files(bpy,dependencies)!=identity['dependencies'] or scene['plan_revision']!=fingerprint(plan) or json.loads(scene['director_plan'])!=plan: raise ValueError('Persisted stage mismatch')
    verify_values(scene,compiled,'after',bpy)
    w,h=scene.render.resolution_x,scene.render.resolution_y
    if scene.render.resolution_percentage!=100 or w*h>8_400_000 or 2*w*(h+38)*((len(ranges)+1)//2)>80_000_000: raise ValueError('Review raster exceeds budget')
    sheet=Image.new('RGB',(w*2,(h+38)*((len(ranges)+1)//2)),'#201f25'); draw=ImageDraw.Draw(sheet)
    audit={'continuity':validate(plan),'panels':[]}; paths=[]; deltas={}
    for i,(shot,a,b) in enumerate(ranges):
        key=shot['id']; path=out/(key+'.png'); paths.append(path)
        audit['panels'].append(panel(scene,shot,a+(b-a+1)//2,path))
        with Image.open(path) as im:
            if im.size!=(w,h): raise ValueError('Unexpected panel dimensions')
            x,y=i%2*w,i//2*(h+38); sheet.paste(im,(x,y))
        draw.text((x+10,y+h+6),key+' / '+shot['purpose'],fill='white')
        delta=image_delta(folder/(key+'.png'),path)
        deltas[key]={k:delta[k] for k in ('changed_pixels','changed_fraction','bbox')}
    sheet.save(out/'board.jpg',quality=94); write(out/'audit.json',audit)
    inspection=inspect_stage(scene,paths,quality=identity['quality']); write(out/'inspection.json',inspection)
    if external_files(bpy,dependencies)!=identity['dependencies']: raise ValueError('Dependencies changed during review')
    if any(file_hash(out/p)!=v for p,v in identity['sidecars'].items()): raise ValueError('Provenance sidecar changed')
    record_board(out,plan,inspection,False)
    return blockers(inspection),deltas


def run(folder,directive,runtime,dependencies,approval,cache):
    start=perf_counter(); folder=Path(folder).resolve(strict=True); cache=Path(cache).resolve()
    prepared=prepare(folder,directive,runtime,dependencies)
    if prepared['route']=='operator_required': return prepared
    if prepared['approval_digest']!=approval: raise ValueError('Exact directive approval required')
    if cache==folder or cache.is_relative_to(folder): raise ValueError('Cache must be outside source board')
    cache.mkdir(parents=True,exist_ok=True); out=cache/approval
    if out.exists():
        result=verified_reuse(out,prepared['identity'])
        if prepare(folder,directive,runtime,dependencies)!=prepared: raise ValueError('Source changed during reuse')
        return result
    # Exclusive directory creation is the attempt lock. Failed/incomplete attempts are not retried.
    out.mkdir(exist_ok=False)
    try:
        blockers,deltas=native(folder,out,prepared,dependencies)
        if prepare(folder,directive,runtime,dependencies)!=prepared: raise ValueError('Source changed during execution')
        result=summarize(prepared['compiled'],blockers,perf_counter()-start,out); result['pixel_changes']=deltas
        write(out/'revision-result.json',result)
        write(out/'frugal-receipt.json',{'identity':prepared['identity'],'key':approval,'files':artifact_manifest(out),'state':result['state'],'delivery_approved':False})
        return result
    except Exception as exc:
        if not (out/'failure.json').exists(): write(out/'failure.json',{'state':'revision_blocked','blocker_type':type(exc).__name__,'blocker':str(exc)[:1200],'automatic_retry':False,'delivery_approved':False})
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('catalog')
    for name in ('plan','run'):
        a=sub.add_parser(name); a.add_argument('folder'); a.add_argument('directive'); a.add_argument('--runtime',required=True); a.add_argument('--dependency',action='append',default=[])
        if name=='run': a.add_argument('--approve',required=True); a.add_argument('--cache',required=True)
    x=p.parse_args()
    if x.cmd=='catalog':
        from studio.accelerator_v10 import LIMITS
        result={'version':'atelier.frugal/1','candidate_operations':LIMITS,'native_qualification_required':True,'unsupported_route':'operator_required','paid_api_calls':0}
    else:
        try:
            if x.cmd=='plan':
                r=prepare(x.folder,read(x.directive),x.runtime,x.dependency)
                result=r if r['route']=='operator_required' else {'route':r['route'],'approval_digest':r['approval_digest'],'summary':{k:v for k,v in r['compiled'].items() if k!='draft'}}
            else: result=run(x.folder,read(x.directive),x.runtime,x.dependency,x.approve,x.cache)
        except Exception as exc:
            print(json.dumps({'state':'revision_blocked','blocker_type':type(exc).__name__,'blocker':str(exc)[:1200],'automatic_retry':False,'delivery_approved':False})); raise SystemExit(1) from None
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__': main()
