"""Governed recipe compiler over Core and the existing Synapse handler vocabulary."""
from copy import deepcopy
from importlib.util import find_spec
from math import isfinite
import re
from studio.core_state import canonical, digest
from studio.core_runtime import compile_jobs

# Qualification overlay, not a second implementation catalog. Each suffix
# matches the existing Synapse department adapter's input contract.
RULES = {
    'genesis4_city': ('city4', 'city-plan', (), 'planning'),
    'genesis4_surface': ('surface', 'surface-fields', (), 'planning'),
    'genesis4_monument': ('landmark', 'monument-plan', (), 'planning'),
    'motion_timing': ('timing', 'motion-schedule', (), 'planning'),
    'environment_city_audit': (None, 'city-audit', ('city-plan',), 'planning'),
    'genesis4_preview': ('preview', 'native-review-zip', ('city-plan','city-audit'), 'research'),
}
MODES = ('production','research','engineering')


def name(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}',value):
        raise ValueError('Invalid stable identity')
    return value


def shape(value,required,optional=()):
    if type(value) is not dict or set(required)-set(value) or set(value)-set(required)-set(optional):
        raise ValueError('Invalid object keys; expected '+str(sorted(required)))


def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError('Integer outside budget')


def number(v,lo,hi):
    if type(v) not in (int,float) or not isfinite(v) or not lo<=v<=hi:
        raise ValueError('Number outside permitted range')


def validate_args(cap,a,world):
    if cap=='genesis4_city':
        shape(a,('version','city','cameras'),('fields','plazas','climate'))
        if a['version']!='atelier.environment/4' or a['city']['world_revision']!=world:
            raise ValueError('City world revision mismatch')
        if type(a['cameras']) is not list or not 1<=len(a['cameras'])<=4:
            raise ValueError('Review at most four cameras')
        ids=[name(c['id']) for c in a['cameras']]
        if len(ids)!=len(set(ids)): raise ValueError('Duplicate camera identity')
        for c in a['cameras']:
            w,h=c['resolution']; integer(w,16,1920); integer(h,16,1080)
    elif cap=='genesis4_surface':
        shape(a,('surface_id','world_revision','material_revision','substrate','width','height'),
              ('age','maintenance','rain','shelter','finish','repair','yaw','rain_direction','openings','height_above_ground'))
        if a['world_revision']!=world: raise ValueError('Surface world revision mismatch')
        number(a['width'],.1,100); number(a['height'],.1,100)
        from forge.surface_memory import SUBSTRATES
        if a['substrate'] not in SUBSTRATES: raise ValueError('Unsupported substrate')
        for k in ('age','maintenance','rain','shelter','finish','repair'):
            if k in a: number(a[k],0,1)
    elif cap=='genesis4_monument':
        shape(a,('id','width_m','depth_m')); name(a['id']); number(a['width_m'],24,40); number(a['depth_m'],12,40)
    elif cap=='motion_timing':
        shape(a,('start','stop','steps'),('ramp',)); integer(a['start'],1,100000)
        integer(a['stop'],a['start']+1,a['start']+2400); integer(a['steps'],2,400)
        number(a.get('ramp',.15),0,.49)
    elif cap=='environment_city_audit': shape(a,())
    elif cap=='genesis4_preview':
        shape(a,(),('haze',)); number(a.get('haze',0.),0,.01)
        if not world.startswith('synthetic'): raise ValueError('Native review currently restricted to synthetic worlds')
    else: raise ValueError('Unregistered executable capability')


def permitted(cap,mode):
    return cap in RULES and (RULES[cap][3]=='planning' or mode=='research')


def catalog(mode='production'):
    from studio.synapse import CAPABILITIES
    if mode not in MODES: raise ValueError('Unknown trusted operator mode')
    return {k:{**v,'routed':k in RULES,'allowed':permitted(k,mode),
               'contract':list(RULES[k]) if k in RULES else None,
               'runtime_available':k in RULES and (k!='genesis4_preview' or find_spec('bpy') is not None),
               'lifecycle':'experimental-native' if k=='genesis4_preview' else 'planning-adapter' if k in RULES else 'not-qualified-in-virtuoso'}
            for k,v in CAPABILITIES.items()}


def discover(query,mode='production'):
    terms=set(re.findall(r'[a-z0-9]+',query.lower())); rows=[]
    for key,row in catalog(mode).items():
        if not row['allowed']: continue
        hay=set(re.findall(r'[a-z0-9]+',(key+' '+canonical(row)).lower()))
        score=len(terms&hay)
        if score: rows.append({'id':key,'matches':score,**row})
    return sorted(rows,key=lambda r:(-r['matches'],r['id']))


def compile_recipe(recipe,*,code_revision,mode='production'):
    """Mode and code revision come from the trusted caller, not creative data."""
    if mode not in MODES or not re.fullmatch(r'[0-9a-f]{40}',code_revision):
        raise ValueError('Require trusted mode and pinned git revision')
    shape(recipe,('version','production','world_revision','beats','jobs'))
    if recipe['version']!='atelier.virtuoso/1' or len(canonical(recipe).encode())>2_000_000:
        raise ValueError('Unsupported or oversized recipe')
    name(recipe['production']); world=name(recipe['world_revision']); jobs=recipe['jobs']; beats=recipe['beats']
    if type(jobs) is not dict or len(jobs)>96 or type(beats) is not list or not 1<=len(beats)<=96:
        raise ValueError('Recipe budget exceeded')
    rows={}
    for key,j in jobs.items():
        name(key); shape(j,('capability','args','deps')); cap=name(j['capability'])
        if not permitted(cap,mode): raise ValueError('Capability not authorized: '+cap)
        validate_args(cap,j['args'],world)
        deps=j['deps']
        if type(deps) is not list or len(deps)!=len(set(deps)) or any(d not in jobs for d in deps):
            raise ValueError('Invalid job dependencies')
        suffix,kind,needed,_=RULES[cap]
        actual=tuple(RULES.get(jobs[d].get('capability'),(None,None))[1] for d in deps)
        if actual!=needed: raise ValueError('Dependency artifact contract mismatch: '+key)
        if cap=='genesis4_preview' and jobs[deps[1]]['deps']!=[deps[0]]:
            raise ValueError('Native review must depend on audit of the same city')
        inputs={key+'.'+suffix:deepcopy(j['args'])} if suffix else {}
        rows[key]={'deps':list(deps),'payload':{'stage':cap,'scope':key,'inputs':inputs,
                    'contract_version':'virtuoso/1','world_revision':world,'mode':mode,'artifact_kind':kind}}
    coverage=[]; used=set(); seen=set(); beat_ids=set()
    for beat in beats:
        shape(beat,('id','source','requirements')); bid=name(beat['id'])
        if bid in beat_ids or not isinstance(beat['source'],str) or not beat['source'].strip() or len(beat['source'])>2000:
            raise ValueError('Duplicate beat or missing source reference')
        beat_ids.add(bid)
        if type(beat['requirements']) is not list or not 1<=len(beat['requirements'])<=32:
            raise ValueError('Require bounded explicit beat requirements')
        for req in beat['requirements']:
            shape(req,('id','capability'),('job',)); rid=name(req['id']); cap=name(req['capability']); job=req.get('job')
            if rid in seen: raise ValueError('Duplicate requirement')
            seen.add(rid)
            if job is not None and (job not in jobs or jobs[job]['capability']!=cap):
                raise ValueError('Requirement does not bind its declared capability')
            status='covered' if job is not None else 'gap'
            if job is not None: used.add(job)
            coverage.append({'beat':bid,'requirement':rid,'capability':cap,'job':job,'status':status,
                             'reason':None if job is not None else 'unbound requirement' if permitted(cap,mode) else 'missing or unauthorized capability'})
    closure=set(); stack=list(used)
    while stack:
        k=stack.pop()
        if k not in closure: closure.add(k); stack.extend(rows[k]['deps'])
    if closure!=set(rows): raise ValueError('Unreferenced operations are not permitted')
    plan=compile_jobs({'jobs':rows},code_revision=code_revision,world_revision=world)
    return {'recipe_digest':digest(recipe),'code_revision':code_revision,'world_revision':world,'mode':mode,
            'plan':plan,'coverage':coverage,'gaps':[r for r in coverage if r['status']=='gap'],
            'scope':'authored requirement coverage only; does not prove screenplay completeness or artistic approval'}


def audit(compiled,runtime):
    plan=compiled['plan']; states,done,_=runtime.inspect(plan)
    records={k:{'capability':j['stage'],'kind':j['payload']['artifact_kind'],'job_key':j['key'],
                'dependencies':j['deps'],'status':states[k],'receipt':done.get(k)} for k,j in plan['jobs'].items()}
    requirements=[{**r,'execution':states.get(r['job'],'gap')} for r in compiled['coverage']]
    return {'recipe_digest':compiled['recipe_digest'],'code_revision':compiled['code_revision'],
            'world_revision':compiled['world_revision'],'mode':compiled['mode'],'operations':records,
            'requirements':requirements,'declared_requirements':len(requirements),
            'completed_requirements':sum(r['execution']=='completed' for r in requirements),
            'receipt_count':len(done),'planned_operations':len(records),
            'completed_native_reviews':sum(r['kind']=='native-review-zip' and r['status']=='completed' for r in records.values()),
            'all_declared_complete':bool(requirements) and all(r['execution']=='completed' for r in requirements),
            'artistic_approval':False,'delivery_authorized':False,
            'scope':'Core-verified local receipt and artifact hashes; trusted filesystem, not authenticated provenance'}


def context(compiled,job,budget=16000):
    from studio.synapse import capsule
    caps=catalog(compiled['mode']); nodes={}
    for key,row in compiled['plan']['jobs'].items():
        cap=row['stage']; nodes['cap:'+cap]={'kind':'capability','record':caps[cap],'requires':[]}
        nodes['job:'+key]={'kind':'job','record':row,'requires':['cap:'+cap]+['job:'+d for d in row['deps']]}
    return capsule(nodes,'job:'+job,budget=budget)


def revision_diff(before,after,*,code_revision,mode='production'):
    a=compile_recipe(before,code_revision=code_revision,mode=mode)
    b=compile_recipe(after,code_revision=code_revision,mode=mode)
    if before['production']!=after['production'] or a['world_revision']!=b['world_revision']:
        raise ValueError('Compare the same pinned production and world')
    old=a['plan']['jobs']; new=b['plan']['jobs']
    return {'before':a['recipe_digest'],'after':b['recipe_digest'],
            'invalidated':[k for k in b['plan']['order'] if k not in old or old[k]['key']!=new[k]['key']],
            'unchanged':[k for k in b['plan']['order'] if k in old and old[k]['key']==new[k]['key']],
            'removed':sorted(set(old)-set(new)),'gaps':b['gaps'],'scope':'Core job key comparison; not actual cache reuse until execution'}
