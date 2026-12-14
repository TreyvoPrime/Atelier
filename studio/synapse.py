"""Synapse: scoped context, immutable presentation alternatives and Core job plans."""
import hashlib
import math
from copy import deepcopy
from pathlib import Path
from studio.core_state import canonical, digest
from studio.core_runtime import compile_jobs

EDITABLE = {'camera', 'lighting', 'performance', 'effects', 'audio', 'environment', 'render'}
DOMAINS = EDITABLE | {'canon', 'asset', 'constraint', 'intent', 'audience', 'evidence'}
# Only documented local adapters, never arbitrary manifest commands.
CAPABILITIES = {
    'accelerator_review': {'interface':'studio.accelerator_review.review_native_bundle', 'scope':'research-only local RGB diagnostics over verified native camera stills; not artistic approval'},
    'camera_candidates': {'interface':'studio.ascension.camera_candidates(**camera)', 'scope':'geometric proposals; not visual approval'},
    'effect_envelope': {'interface':'studio.ascension.effect_envelope(**effect)', 'scope':'intensity samples; not particle simulation'},
    'audio_windows': {'interface':'studio.ascension.audio_cues(**audio)', 'scope':'authored sample windows; not mixed audio'},
    'camera_diagnostics': {'interface':'production.synapse.camera_diagnostics', 'scope':'proposal counts and geometric scores; not rendered evidence'},
    'genesis4_preview': {'interface':'production.virtuoso.native_preview', 'scope':'research-only native synthetic city render bundle; local Blender qualification pending'},
    'genesis4_city': {'interface':'forge.environment_v4.city_v4(spec)', 'scope':'urban fields, public reservations and multi-camera tier selection'},
    'genesis4_surface': {'interface':'forge.surface_memory.surface_fields(spec)', 'scope':'bounded facade mask generation'},
    'genesis4_monument': {'interface':'forge.monumental_composition.compose(lot)', 'scope':'exterior civic composition'},
    'environment_city_audit': {'interface':'forge.environment_v3.inspect_city(plan)', 'scope':'global parcel and landmark reservations'},
    'environment_city_plan': {'interface':'forge.environment_v3.city_plan(spec)', 'scope':'connected authored streets and inherited architectural constraints'},
    'urban_ward_plan': {'interface':'forge.urban_grammar.plan_ward(**ward)', 'scope':'reserved street-facing parcels and roof families; native Forge review required'},
    'urban_ward_audit': {'interface':'forge.urban_grammar.audit(plan)', 'scope':'parcel and road clearance, not mesh inspection'},
    'world_state': {'interface':'studio.ascension.world_state(**world)', 'scope':'absolute-frame schedules and wind; not simulated crowd motion'},
    'rig_qualification': {'interface':'studio.ascension.rig_qualification(**rig)', 'scope':'explicit binding inventory checks; not skinned-mesh approval'},
    'motion_timing': {'interface':'studio.motion_timing.step_schedule(**timing)', 'scope':'step phase samples; not evaluated Blender motion'},
    'render_budget': {'interface':'studio.ascension.render_budget(**budget)', 'scope':'measured-rate workload estimate; not enforced limits'},
}


def _name(x):
    if not isinstance(x,str) or not x.strip() or len(x)>160 or any(ord(c)<32 for c in x):
        raise ValueError('Invalid stable ID')
    return x


def validate(spec):
    if spec.get('version') != 'atelier.synapse/1' or not spec.get('world_revision') or not spec.get('code_revision'):
        raise ValueError('Pin world and code revisions')
    canonical(spec)
    inputs, jobs = spec['inputs'], spec['jobs']
    if not isinstance(inputs,dict) or not isinstance(jobs,dict) or not jobs:
        raise ValueError('Expected named inputs and jobs')
    for k,row in inputs.items():
        _name(k); _name(row['scope'])
        if row['domain'] not in DOMAINS or 'value' not in row:
            raise ValueError('Unknown domain or missing input value')
        if 'edit' in row:
            if row['domain'] not in EDITABLE or row.get('locked',False):
                raise ValueError('Canonical, evidence and locked inputs cannot be editable')
            _check_edit(row['value'],row['edit'])
    for k,job in jobs.items():
        _name(k); _name(job['scope']); _name(job['stage'])
        if not isinstance(job['reads'],list) or len(set(job['reads']))!=len(job['reads']) or set(job['reads'])-set(inputs):
            raise ValueError('Unknown or duplicate input reference')
        if not isinstance(job['deps'],list) or len(set(job['deps']))!=len(job['deps']) or set(job['deps'])-set(jobs):
            raise ValueError('Unknown or duplicate dependency')
        if job.get('manual',False) not in (True,False):
            raise ValueError('Manual gate must be boolean')
    return spec


def _check_edit(value, rule):
    if set(rule)=={'choices'}:
        if not isinstance(rule['choices'],list) or not any(type(v)==type(value) and v==value for v in rule['choices']):
            raise ValueError('Value outside approved choices')
    elif set(rule)=={'min','max'}:
        if type(value) not in (int,float) or not all(type(v) in (int,float) and math.isfinite(v) for v in (value,rule['min'],rule['max'])) or not rule['min']<=value<=rule['max']:
            raise ValueError('Value outside approved range')
    else:
        raise ValueError('Require explicit choices or numeric bounds')


def compile_spec(spec):
    validate(spec)
    rows={}
    for k,j in spec['jobs'].items():
        # Mandatory constraints at global and exact scope cannot be omitted.
        reads=sorted(set(j['reads']) | {i for i,r in spec['inputs'].items()
                     if r['domain'] in ('constraint','canon') and r['scope'] in ('global',j['scope'])})
        rows[k]={'deps':j['deps'], 'payload':{'stage':j['stage'],'scope':j['scope'],
                 'manual':j.get('manual',False),'inputs':{i:spec['inputs'][i]['value'] for i in reads},
                 'input_revisions':{i:digest(spec['inputs'][i]) for i in reads}}}
    return compile_jobs({'jobs':rows,'blockers':spec.get('blockers',[])},
                        code_revision=spec['code_revision'],world_revision=spec['world_revision'])


def graph(spec, knowledge=()):
    """An indexed projection, not another mutable world database."""
    plan=compile_spec(spec)
    nodes={}
    for k,r in spec['inputs'].items():
        nodes['input:'+k]={'kind':r['domain'],'scope':r['scope'],'record':r,'requires':[]}
    for k,r in CAPABILITIES.items():
        nodes['cap:'+k]={'kind':'capability','scope':'global','record':r,'requires':[]}
    for k,j in plan['jobs'].items():
        p=j['payload']; required=['job:'+d for d in j['deps']]+['input:'+i for i in p['inputs']]
        if j['stage'] in CAPABILITIES:
            required.append('cap:'+j['stage'])
        nodes['job:'+k]={'kind':'job','scope':p['scope'],'record':{'stage':j['stage'],'key':j['key'],'manual':j['manual'],'blocked':k in plan['blockers']},'requires':required}
    for r in knowledge:
        key='knowledge:'+_name(r['capability_id'])
        if key in nodes:
            raise ValueError('Duplicate knowledge record')
        nodes[key]={'kind':'knowledge','scope':'global','record':r,'requires':[]}
    return nodes


def capsule(nodes, root, *, budget=12000, terms=()):
    """Required closure is indivisible; optional knowledge cannot displace it."""
    if type(budget) is not int or budget<1 or root not in nodes:
        raise ValueError('Invalid capsule request')
    required={}; stack=[root]
    while stack:
        k=stack.pop()
        if k not in required:
            required[k]=nodes[k]; stack.extend(nodes[k]['requires'])
    payload={'root':root,'records':required}
    def size(x): return len(canonical(x).encode())
    if size(payload)>budget:
        raise ValueError('Mandatory context exceeds budget; expand budget, not omit constraints')
    tokens={str(t).lower() for t in terms if str(t).strip()}
    optional=[]
    for k,r in nodes.items():
        if k in required or r['kind']!='knowledge': continue
        text=canonical(r).lower(); score=sum(t in text for t in tokens)
        if score: optional.append((-score,k,r))
    used=0
    for _,k,r in sorted(optional):
        required[k]=r
        if size(payload)>budget: del required[k]
        else: used+=1
    return {**payload,'payload_bytes':size(payload),'budget_bytes':budget,
            'mandatory_records':len(required)-used,'optional_records':used,
            'omitted_optional':len(optional)-used,'graph_hash':digest(nodes)}


def alternative(spec, changes, *, expected):
    """Isolated whole-value edits only; cannot edit canon, jobs or bindings."""
    validate(spec)
    if digest(spec)!=expected or not isinstance(changes,dict) or not changes:
        raise ValueError('Stale baseline or empty alternative')
    candidate=deepcopy(spec)
    for k,value in changes.items():
        row=candidate['inputs'].get(k)
        if not row or 'edit' not in row or row.get('locked') or row['domain'] not in EDITABLE:
            raise ValueError('Protected or unknown input: '+str(k))
        _check_edit(value,row['edit'])
        row['value']=deepcopy(value)
    old,new=compile_spec(spec),compile_spec(candidate)
    affected=[k for k in old['order'] if old['jobs'][k]['key']!=new['jobs'][k]['key']]
    if not affected:
        raise ValueError('Alternative has no dependent change')
    return {'baseline':expected,'candidate':digest(candidate),'changes':deepcopy(changes),
            'affected':affected,'unchanged':[k for k in old['order'] if k not in affected],
            'spec':candidate,'plan':new}


def compare_images(baseline, candidate, *, baseline_revision, candidate_revision, shot, frame):
    """Matched local images; operator supplies shot/revision provenance."""
    from PIL import Image
    from studio.ascension import visual_metrics, compare_visual
    paths=[Path(baseline),Path(candidate)]
    if not baseline_revision or not candidate_revision or baseline_revision==candidate_revision or not shot or type(frame) is not int or frame<1:
        raise ValueError('Require distinct revisions and matched shot/frame')
    with Image.open(paths[0]) as a, Image.open(paths[1]) as b:
        if a.size!=b.size: raise ValueError('Image dimensions differ')
        dims=list(a.size)
    metrics=[visual_metrics(p) for p in paths]
    return {'shot':shot,'frame':frame,'dimensions':dims,'revisions':[baseline_revision,candidate_revision],
            'sha256':[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths],
            'metrics':metrics,'delta':compare_visual(*metrics),
            'scope':'RGB measurements; operator-attested matching, not aesthetic approval'}


def residual(*, target, observed, tolerance, evidence, hypotheses):
    if not evidence or not all(type(v) in (float,int) and math.isfinite(v) for v in (target,observed,tolerance)) or tolerance<0:
        raise ValueError('Invalid measured discrepancy')
    delta=target-observed
    return {'target':target,'observed':observed,'delta':delta,'tolerance':tolerance,
            'outside_tolerance':abs(delta)>tolerance,'evidence':evidence,
            'hypotheses':list(hypotheses),'causal_status':'unconfirmed'}


def prioritize(proposals, *, seconds, bytes_limit, count):
    """Transparent heuristic estimates only; no automatic approval/execution."""
    if type(count) is not int or count<0 or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in (seconds,bytes_limit)):
        raise ValueError('Invalid experiment budget')
    rows=[]; seen=set()
    for p in proposals:
        k=_name(p['id']); vals=[p[x] for x in ('benefit','information','risk','seconds','bytes')]
        if k in seen or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in vals) or any(v>1 for v in vals[:3]) or p['seconds']<=0:
            raise ValueError('Invalid proposal estimates')
        seen.add(k)
        score=(p['benefit']+p['information'])/(p['seconds']*(1+p['risk']))
        rows.append({**p,'priority':score})
    chosen=[]; time=space=0
    for p in sorted(rows,key=lambda p:(-p['priority'],p['id'])):
        if len(chosen)<count and time+p['seconds']<=seconds and space+p['bytes']<=bytes_limit:
            chosen.append(p); time+=p['seconds']; space+=p['bytes']
    return {'selected':chosen,'estimated_seconds':time,'estimated_bytes':space,
            'scope':'planning estimates, not enforced wall-clock limits'}
