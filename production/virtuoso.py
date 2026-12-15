"""Local declarative operator. Fixed handlers only; no script or shell arguments."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from studio.core_state import canonical
from studio.core_runtime import Runtime
from studio import virtuoso as v

ROOT=Path(__file__).resolve().parents[1]


def native_preview(p,deps):
    from forge.environment_v3 import inspect_city
    if p['mode']!='research' or not p['world_revision'].startswith('synthetic'):
        raise ValueError('Native synthetic review requires trusted research mode')
    plan,audit=map(json.loads,deps.values())
    if inspect_city(plan)!=audit or not audit['passed'] or plan['world_revision']!=p['world_revision']:
        raise ValueError('City audit or world mismatch')
    if not 1<=plan['building_count']<=64 or len(plan['landmarks'])>4 or not 1<=len(plan['cameras'])<=4:
        raise ValueError('Native review budget exceeded')
    if importlib.util.find_spec('bpy') is None: raise RuntimeError('Blender Python unavailable')
    allowed={'path','systemroot','windir','comspec','pathext','temp','tmp','tmpdir','home','userprofile','localappdata','appdata','ld_library_path'}
    env={k:x for k,x in os.environ.items() if k.lower() in allowed}
    env['PYTHONNOUSERSITE']='1'; env['PYTHONDONTWRITEBYTECODE']='1'
    with tempfile.TemporaryDirectory(prefix='atelier-virtuoso-') as d:
        root=Path(d); request=root/'request.json'; bundle=root/'review.zip'
        request.write_text(canonical({'plan':plan,'haze':p['inputs'][p['scope']+'.preview'].get('haze',0.)}),encoding='utf-8')
        for key in ('BLENDER_USER_CONFIG','BLENDER_USER_SCRIPTS','BLENDER_USER_DATAFILES'): env[key]=str(root/key.lower())
        proc=subprocess.run([sys.executable,'-m','production.virtuoso_native',str(request),str(bundle)],cwd=ROOT,env=env,
                            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=900)
        if proc.returncode!=0: raise RuntimeError('Native review failed: '+proc.stdout[-4000:].decode('utf-8','replace'))
        if not bundle.is_file() or not 0<bundle.stat().st_size<=256*1024*1024:
            raise ValueError('Missing or oversized native artifact')
        data=bundle.read_bytes()
        from production.virtuoso_evidence import verify_bundle
        verify_bundle(data,plan)
        return data


def handlers():
    from production.synapse_departments import HANDLERS
    result={k:HANDLERS[k] for k in v.RULES if k!='genesis4_preview'}
    result['genesis4_preview']=native_preview
    # Existing diagnostic handlers return informative negative results. For a
    # governed recipe, those negative results must not release dependents.
    def gate(handler,field):
        def invoke(p,deps):
            data=handler(p,deps); record=json.loads(data)
            if not record[field]: raise ValueError('Technical planning gate failed: '+canonical(record))
            return data
        return invoke
    for key,field in (('camera_diagnostics','unblocked'),('rig_qualification','ready_for_binding_review'),('render_budget','disk_ok')):
        result[key]=gate(result[key],field)
    return result


def execute(compiled,cache,*,max_jobs=20,instrument=False,priority=None):
    """Internal trusted compiler output only; CLI never accepts serialized Core plans."""
    v.integer(max_jobs,1,96)
    if compiled['gaps']: raise ValueError('Unresolved declared requirements; inspect gaps before execution')
    runtime=Runtime(cache,handlers())
    report=runtime.run(compiled['plan'],max_jobs=max_jobs,instrument=instrument,priority=priority)
    audit=v.audit(compiled,runtime)
    for job,error in report['failures'].items():
        audit['operations'][job]['status']='failed'; audit['operations'][job]['failure']=error
        for req in audit['requirements']:
            if req['job']==job: req['execution']='failed'
    return {'run':report,'audit':audit}


def revision():
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True,timeout=15).strip()
    if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=ROOT,text=True,timeout=15).strip():
        raise ValueError('Use a clean reviewed checkout')
    return head


def cache_path(run_id):
    v.name(run_id)
    if ':' in run_id: raise ValueError('Run ID must be a portable folder name')
    base=ROOT/'build'/'virtuoso'; path=base/run_id
    for p in (ROOT/'build',base,path,*(path/n for n in ('artifacts','receipts','failures'))):
        if p.is_symlink() or (p.exists() and not p.is_dir()): raise ValueError('Unsafe runtime directory')
    if not path.resolve().is_relative_to(ROOT.resolve()): raise ValueError('Cache outside working checkout')
    return path


def read(path):
    p=Path(path)
    if p.stat().st_size>2_000_000: raise ValueError('Recipe exceeds size budget')
    def unique(items):
        result={}
        for key,value in items:
            if key in result: raise ValueError('Duplicate JSON key: '+key)
            result[key]=value
        return result
    return json.loads(p.read_text(encoding='utf-8'),object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=v.MODES,default='production',help='Trusted local operator choice; not a recipe property')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('catalog')
    s=sub.add_parser('discover'); s.add_argument('query')
    for cmd in ('compile','run','inspect','context','diff','export'):
        s=sub.add_parser(cmd); s.add_argument('recipe')
        if cmd in ('run','inspect','export'): s.add_argument('--run-id',required=True)
        if cmd in ('context','export'): s.add_argument('job')
        if cmd=='context': s.add_argument('--budget',type=int,default=16000)
        if cmd=='diff': s.add_argument('candidate')
        if cmd=='run':
            s.add_argument('--execute',action='store_true'); s.add_argument('--expected',required=True,help='Digest from reviewed compile output'); s.add_argument('--max-jobs',type=int,default=20)
            s.add_argument('--measure',action='store_true',help='Record measured job and cache telemetry')
            s.add_argument('--prioritize',action='store_true',help='Order ready jobs by estimated downstream work; still sequential')
    a=p.parse_args(); mode=a.mode
    if a.command=='catalog': result=v.catalog(mode)
    elif a.command=='discover': result=v.discover(a.query,mode)
    else:
        recipe=read(a.recipe); rev=revision(); c=v.compile_recipe(recipe,code_revision=rev,mode=mode)
        if a.command=='compile': result=c
        elif a.command=='context': result=v.context(c,a.job,a.budget)
        elif a.command=='diff': result=v.revision_diff(recipe,read(a.candidate),code_revision=rev,mode=mode)
        else:
            path=cache_path(a.run_id)
            if a.command=='run':
                if not a.execute: raise ValueError('Explicit --execute required from local operator')
                v.require_approval(c,a.expected)
                priority=None
                if a.prioritize:
                    from studio.accelerator import priority_order
                    priority=priority_order(c['plan'],{})
                result=execute(c,path,max_jobs=a.max_jobs,instrument=a.measure,priority=priority)
                if a.measure:
                    from production.accelerator import save_observation
                    result['measurement_path']=str(save_observation(path,result))
            else:
                if not path.is_dir(): raise ValueError('No existing run')
                runtime=Runtime(path,handlers()); result=v.audit(c,runtime)
                if a.command=='export':
                    row=result['operations'][a.job]
                    if row['kind']!='native-review-zip' or row['status']!='completed': raise ValueError('No completed native review bundle')
                    data=runtime._artifact(row['receipt']['artifact'])
                    from production.virtuoso_evidence import verify_bundle
                    city_job=c['plan']['jobs'][a.job]['deps'][0]
                    city_row=result['operations'][city_job]
                    verify_bundle(data,json.loads(runtime._artifact(city_row['receipt']['artifact'])))
                    dest=path/(a.job+'-review.zip')
                    if ':' in a.job: raise ValueError('Use a portable export job name')
                    with dest.open('xb') as f: f.write(data)
                    result={'review_bundle':str(dest),'delivery_authorized':False}
    print(json.dumps(result,indent=2))
    if a.command=='run' and not result['audit']['all_declared_complete']: return 1
    return 0


if __name__=='__main__': raise SystemExit(main())
