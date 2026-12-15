"""One local optics revision: pin, edit working copy, render, inspect, report."""
import argparse
import json
from math import isclose
from pathlib import Path
import platform
import shutil
from time import perf_counter
from studio.accelerator_v8 import digest, image_delta
from studio.accelerator_v9 import compile_revision, compact_report
from studio.accelerator_v4 import file_hash

ROOT = Path(__file__).resolve().parents[1]
CODE = ('studio/accelerator_v9.py', 'production/accelerator_v9.py', 'studio/accelerator_v8.py',
        'studio/accelerator_v4.py', 'studio/cinema.py', 'studio/direction.py', 'studio/world.py',
        'studio/execution.py', 'studio/inspector.py', 'studio/edit.py', 'studio/production_format.py',
        'production/accelerator_v3.py', 'engine/spec.py')


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    with Path(path).open('x', encoding='utf8') as f: json.dump(value, f, indent=2, allow_nan=False)


def prepare(folder, request, runtime, dependencies):
    from studio.direction import validate
    from studio.execution import require_review
    folder = Path(folder).resolve(strict=True)
    if not isinstance(runtime, str) or not runtime.strip(): raise ValueError('Explicit local runtime label required')
    plan = read(folder/'plan.json'); validate(plan)
    review = read(folder/'review.json'); quality = review['quality']
    if review['blockout'] or quality not in ('preview', 'final') or plan.get('lighting_mode') or plan.get('art_direction') or plan.get('audio'):
        raise ValueError('Use a normal non-blockout stage without audio or custom camera-dependent lighting/profile; otherwise use full rebuild')
    mode = ('vertical-1080p' if quality=='final' else 'vertical-preview') if plan.get('format')=='vertical-30' else ('1080p' if quality=='final' else 'animatic')
    review_pin = require_review(folder, plan, mode)
    compiled = compile_revision(plan, request); validate(compiled['draft'])
    deps = {str(Path(p).resolve(strict=True)):file_hash(Path(p).resolve(strict=True)) for p in dependencies}
    identity = {'folder':str(folder),'request':request,'review':review_pin,'quality':quality,
                'plan_file':file_hash(folder/'plan.json'),'sidecars':{p:file_hash(folder/p) for p in ('layout.json','asset-sources.json','dressing.json') if (folder/p).is_file()},'dependencies':deps,'runtime':runtime,
                'platform':platform.platform(),'code':{p:file_hash(ROOT/p) for p in CODE}}
    return {'identity':identity,'approval_digest':digest(identity),'compiled':compiled}


def property_binding(camera, field):
    if field == 'aperture':
        if not camera.data.dof.use_dof: raise ValueError('Depth of field must already be enabled')
        return camera.data.dof, 'aperture_fstop'
    return camera.data, {'lens':'lens','shift':'shift_x','shift_y':'shift_y'}[field]


def matches(actual, expected): return isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6)


def run(folder, request, runtime, dependencies, expected, output):
    start=perf_counter(); folder=Path(folder).resolve(strict=True); out=Path(output).resolve()
    if out.exists() or out.is_relative_to(folder): raise ValueError('Use a new sibling output folder')
    prepared=prepare(folder,request,runtime,dependencies)
    if prepared['approval_digest']!=expected: raise ValueError('Review exact revision digest')
    compiled=prepared['compiled']; plan=compiled['draft']; quality=prepared['identity']['quality']
    import bpy
    from PIL import Image, ImageDraw
    from studio.cinema import panel
    from studio.direction import shot_camera, shot_ranges, validate
    from studio.world import fingerprint
    from studio.execution import record_board, blockers
    from studio.inspector import inspect_stage
    from production.accelerator_v3 import check_stage, external_files
    bpy.ops.wm.open_mainfile(filepath=str(folder/'stage.blend'),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; check_stage(scene,bpy)
    old=read(folder/'plan.json')
    if len(bpy.data.scenes)!=1 or scene['plan_revision']!=fingerprint(old) or json.loads(scene['director_plan'])!=old or scene.frame_start!=1 or scene.frame_end!=compiled['timeline_frames'] or scene.render.fps!=plan['fps'] or scene.render.fps_base!=1:
        raise ValueError('Use the exact reviewed Cinema stage and timeline')
    if external_files(bpy,dependencies)!=prepared['identity']['dependencies']:
        raise ValueError('External dependency mismatch')
    ranges={s['id']:(a,b) for s,a,b in shot_ranges(plan)}
    markers={m.name:(m.frame,m.camera) for m in scene.timeline_markers if m.camera}
    if len(markers)!=len(ranges) or any(markers.get(k)!=(a,shot_camera(scene,k)) for k,(a,b) in ranges.items()):
        raise ValueError('Unrecognized camera cuts')
    bindings=[]
    for edit in compiled['changes']:
        cam=shot_camera(scene,edit['shot']); data=cam.data
        if data.users!=1 or (data.animation_data and data.animation_data.drivers):
            raise ValueError('Shared or driven camera data requires normal revision')
        obj,field=property_binding(cam,edit['field']); bindings.append((edit,cam,obj,field))
    # Verify actual native values across the whole affected timeline, before and after.
    def verify_values(which):
        for key,(a,b) in ranges.items():
            selected=[row for row in bindings if row[0]['shot']==key]
            if not selected: continue
            for frame in range(a,b+1):
                scene.frame_set(frame)
                for edit,cam,_,field in selected:
                    ev=cam.evaluated_get(bpy.context.evaluated_depsgraph_get())
                    obj,_=property_binding(ev,edit['field'])
                    if not matches(getattr(obj,field),edit[which]):
                        raise ValueError('Native optics mismatch/animation: '+key+'/'+edit['field'])
    verify_values('before')
    for edit,cam,obj,field in bindings: setattr(obj,field,edit['after'])
    verify_values('after')
    scene['director_plan']=json.dumps(plan,sort_keys=True); scene['plan_revision']=fingerprint(plan); scene['status']='draft'
    scene.frame_set(1); scene.camera=shot_camera(scene,plan['shots'][0]['id'])
    out.mkdir(parents=True,exist_ok=False)
    write(out/'plan.json',plan)
    for name in prepared['identity']['sidecars']: shutil.copyfile(folder/name,out/name)
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(out/'stage.blend'),copy=True,compress=True,relative_remap=True):
        raise RuntimeError('Candidate save failed')
    # Reopen the candidate so external file paths and persisted values are actually checked.
    bpy.ops.wm.open_mainfile(filepath=str(out/'stage.blend'),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    if external_files(bpy,dependencies)!=prepared['identity']['dependencies'] or scene['plan_revision']!=fingerprint(plan):
        raise ValueError('Candidate dependency or plan mismatch')
    bindings=[(e,shot_camera(scene,e['shot']),*property_binding(shot_camera(scene,e['shot']),e['field'])) for e in compiled['changes']]
    verify_values('after')
    paths=[]; deltas={}; audit={'continuity':validate(plan),'panels':[]}
    w,h=scene.render.resolution_x,scene.render.resolution_y
    if scene.render.resolution_percentage!=100 or w*h>8_400_000 or 2*w*(h+38)*((len(plan['shots'])+1)//2)>80_000_000: raise ValueError('Unsupported review raster')
    footer=38; sheet=Image.new('RGB',(w*2,(h+footer)*((len(plan['shots'])+1)//2)),'#201f25'); draw=ImageDraw.Draw(sheet)
    for i,(shot,a,b) in enumerate(shot_ranges(plan)):
        key=shot['id']; path=out/(key+'.png'); paths.append(path)
        audit['panels'].append(panel(scene,shot,a+(b-a+1)//2,path))
        with Image.open(path) as im:
            if im.size!=(w,h): raise ValueError('Unexpected panel dimensions')
            x,y=i%2*w,i//2*(h+footer); sheet.paste(im,(x,y))
        draw.text((x+10,y+h+6),key+' / '+shot['purpose'],fill='white')
        delta=image_delta(folder/(key+'.png'),path)
        deltas[key]={k:delta[k] for k in ('changed_pixels','changed_fraction','bbox')}
    sheet.save(out/'board.jpg',quality=94); write(out/'audit.json',audit)
    inspection=inspect_stage(scene,paths,quality=quality); write(out/'inspection.json',inspection)
    if prepare(folder,request,runtime,dependencies)!=prepared or external_files(bpy,dependencies)!=prepared['identity']['dependencies']:
        raise ValueError('Source changed during revision; candidate not accepted')
    if any(file_hash(out/p)!=h for p,h in prepared['identity']['sidecars'].items()):
        raise ValueError('Candidate provenance sidecar mismatch')
    record_board(out,plan,inspection,False)
    result=compact_report(compiled,blockers(inspection),deltas,perf_counter()-start)
    result['candidate']=str(out); result['approval_digest']=expected
    write(out/'revision-result.json',result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='cmd',required=True)
    for name in ('plan','run'):
        a=s.add_parser(name); a.add_argument('folder'); a.add_argument('request'); a.add_argument('--runtime',required=True); a.add_argument('--dependency',action='append',default=[])
        if name=='run': a.add_argument('--approve',required=True); a.add_argument('--out',required=True)
    x=p.parse_args(); request=read(x.request)
    if x.cmd=='plan':
        r=prepare(x.folder,request,x.runtime,x.dependency); result={k:v for k,v in r.items() if k!='compiled'}
        result['summary']={k:v for k,v in r['compiled'].items() if k!='draft'}
    else:
        try: result=run(x.folder,request,x.runtime,x.dependency,x.approve,x.out)
        except Exception as exc:
            print(json.dumps({'state':'revision_blocked','blocker_type':type(exc).__name__,'blocker':str(exc)[:1200],'automatic_retry':False,'delivery_approved':False}))
            raise SystemExit(1) from None
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
