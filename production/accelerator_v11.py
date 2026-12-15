"""Compile reusable procedures into a single V10 execution; no AI service involved."""
import argparse
import json
from pathlib import Path
import platform
from time import perf_counter
from production import accelerator_v10 as frugal
from studio.accelerator_v10 import digest,file_hash
from studio.accelerator_v11 import VERSION,CATALOG,tasks,expand


def source_pin(folder,runtime,dependencies):
    from studio.direction import validate
    from studio.execution import require_review
    folder=Path(folder).resolve(strict=True); plan=frugal.read(folder/'plan.json'); validate(plan)
    if not isinstance(runtime,str) or not runtime.strip(): raise ValueError('Explicit runtime label required')
    review=frugal.read(folder/'review.json'); quality=review['quality']
    if review['blockout'] or quality not in ('preview','final') or plan.get('lighting_mode') or plan.get('art_direction') or plan.get('audio'):
        raise ValueError('Unsupported review stage; retain normal workflow')
    mode=('vertical-1080p' if quality=='final' else 'vertical-preview') if plan.get('format')=='vertical-30' else ('1080p' if quality=='final' else 'animatic')
    identity={'folder':str(folder),'plan_file':file_hash(folder/'plan.json'),'review':require_review(folder,plan,mode),
              'sidecars':{p:file_hash(folder/p) for p in ('layout.json','asset-sources.json','dressing.json') if (folder/p).is_file()},
              'dependencies':{str(Path(p).resolve(strict=True)):file_hash(p) for p in dependencies},'runtime':runtime,
              'platform':platform.platform(),'code_digest':digest(frugal.code_pins())}
    return plan,identity


def capture(folder,plan,identity,selected,dependencies):
    """Read only named native properties, not the entire asset inventory."""
    static=[r for r in selected if not r['op'].startswith('camera.')]
    if not static: return {}
    import bpy
    from production.accelerator_v3 import check_stage,external_files
    from studio.world import fingerprint
    bpy.ops.wm.open_mainfile(filepath=str(Path(folder)/'stage.blend'),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; check_stage(scene,bpy)
    if len(bpy.data.scenes)!=1 or scene['plan_revision']!=fingerprint(plan) or json.loads(scene['director_plan'])!=plan or external_files(bpy,dependencies)!=identity['dependencies']:
        raise ValueError('Exact reviewed native stage required')
    result={}
    for r in static:
        obj,attr=frugal.binding(scene,r,bpy); result[(r['op'],r['target'])]=float(getattr(obj,attr))
    return result


def prepare(folder,request,runtime,dependencies):
    started=perf_counter(); folder=Path(folder).resolve(strict=True); deps=tuple(dependencies)
    plan,identity=source_pin(folder,runtime,deps)
    selected=tasks(plan,request); values=capture(folder,plan,identity,selected,deps)
    compiled=expand(plan,request,values)
    approved=None
    if compiled['route']=='native_candidate':
        p=frugal.prepare(folder,compiled['directive'],runtime,deps)
        if p['route']!='native_candidate': raise ValueError('V10 rejected procedure')
        approved=p['approval_digest']
    if source_pin(folder,runtime,deps)!=(plan,identity): raise ValueError('Source changed during planning')
    body={'version':VERSION,'source':identity,'request':request,'compiled':compiled,'frugal_approval':approved}
    return {'body':body,'approval_digest':digest(body),'planning_seconds':perf_counter()-started}


def run(folder,receipt,runtime,dependencies,approval,cache):
    start=perf_counter(); body=receipt['body']; folder=Path(folder).resolve(strict=True); deps=tuple(dependencies)
    if body['version']!=VERSION or receipt['approval_digest']!=approval or digest(body)!=approval:
        raise ValueError('Exact reviewed procedure digest required')
    plan,identity=source_pin(folder,runtime,deps)
    if identity!=body['source']: raise ValueError('Source or runtime changed; replan')
    compiled=body['compiled']; selected=tasks(plan,body['request'])
    # Reconstruct the expansion from the recorded exact before values; native execution
    # independently verifies them. No Blender load merely to repeat the planning scan.
    static={}
    for edit in compiled.get('directive',{}).get('operations',[])+compiled.get('unchanged',[]):
        if not edit['op'].startswith('camera.'): static[(edit['op'],edit['target'])]=edit['before']
    if expand(plan,body['request'],static)!=compiled: raise ValueError('Procedure expansion changed')
    if compiled['route']=='no_change':
        result={'state':'no_change_requested','route':'no_change','new_native_runs':0,'paid_api_calls':0,'delivery_approved':False}
    else:
        result=frugal.run(folder,compiled['directive'],runtime,deps,body['frugal_approval'],cache)
    if source_pin(folder,runtime,deps)!=(plan,identity): raise ValueError('Source changed during execution')
    return {**result,'procedure_approval':approval,'unchanged_properties':len(compiled['unchanged']),
            'procedure_wall_seconds':perf_counter()-start,'planning_seconds':receipt.get('planning_seconds'),
            'scope':'Local orchestration only; actual model allowance and artistic acceptance require external evidence.'}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('catalog')
    for name in ('plan','run'):
        a=sub.add_parser(name); a.add_argument('folder'); a.add_argument('input'); a.add_argument('--runtime',required=True); a.add_argument('--dependency',action='append',default=[])
        if name=='plan': a.add_argument('--out',required=True)
        else: a.add_argument('--approve',required=True); a.add_argument('--cache',required=True)
    x=p.parse_args()
    try:
        if x.cmd=='catalog': result={'version':VERSION,'procedures':CATALOG,'modes':['set','scale'],'paid_api_calls':0,'native_qualification_required':True}
        elif x.cmd=='plan':
            out=Path(x.out); out.parent.mkdir(parents=True,exist_ok=True)
            if out.exists(): raise FileExistsError(out)
            r=prepare(x.folder,frugal.read(x.input),x.runtime,x.dependency); frugal.write(out,r)
            result={'approval_digest':r['approval_digest'],'planning_seconds':r['planning_seconds'],'summary':r['body']['compiled']}
        else: result=run(x.folder,frugal.read(x.input),x.runtime,x.dependency,x.approve,x.cache)
    except Exception as exc:
        print(json.dumps({'state':'procedure_blocked','blocker_type':type(exc).__name__,'blocker':str(exc)[:1200],'automatic_retry':False,'delivery_approved':False})); raise SystemExit(1) from None
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__': main()
