"""Local production routing, lossless context projection and token accounting."""
import hashlib
import json
from pathlib import Path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def context_packet(records, roots, task, max_bytes=16000):
    """Include the exact transitive records selected by the author, never truncate."""
    if not isinstance(records, dict) or not records or len(records)>4096:
        raise ValueError('Invalid context registry')
    if not isinstance(task,str) or not task.strip() or not isinstance(roots,list) or not roots:
        raise ValueError('Explicit task and required roots needed')
    if type(max_bytes) is not int or not 1<=max_bytes<=2_000_000:
        raise ValueError('Invalid context budget')
    selected={}; visiting=set()
    def visit(key):
        if key in visiting: raise ValueError('Context dependency cycle')
        if key in selected: return
        if key not in records: raise ValueError('Missing context: '+str(key))
        row=records[key]
        if type(row) is not dict or set(row)!={'data','requires'} or type(row['requires']) is not list:
            raise ValueError('Invalid context record')
        visiting.add(key)
        for dep in row['requires']: visit(dep)
        visiting.remove(key); selected[key]=row
    for key in roots: visit(key)
    packet={'version':'atelier.accelerator.context/1','task':task,'roots':roots,'records':selected}
    baseline={**packet,'records':records}
    before=len(canonical(baseline).encode()); after=len(canonical(packet).encode())
    if after>max_bytes: raise ValueError('Required context exceeds budget; split task or increase budget')
    return {'packet':packet,'packet_digest':digest(packet),'baseline_bytes':before,'packet_bytes':after,
            'byte_reduction':1-after/before,'scope':'Bytes only; actual model tokens require usage records. Author must declare complete roots.'}


def token_comparison(before, after):
    """All billable input/output attempts, including failed calls and corrections."""
    def collect(rows):
        out={}
        for row in rows:
            if set(row)!={'task','accepted','input_tokens','output_tokens'} or type(row['accepted']) is not bool:
                raise ValueError('Require complete task disposition and token counts')
            counts=[row['input_tokens'],row['output_tokens']]
            if any(type(n) is not int or n<0 for n in counts): raise ValueError('Unknown token count')
            key=row['task']
            if not isinstance(key,str) or not key: raise ValueError('Invalid task ID')
            v=out.setdefault(key,[0,False]); v[0]+=sum(counts); v[1]|=row['accepted']
        return out
    a,b=collect(before),collect(after)
    if not a or set(a)!=set(b) or not all(v[1] for v in [*a.values(),*b.values()]):
        raise ValueError('Compare the same completed, accepted tasks including all attempts')
    old=sum(v[0] for v in a.values()); new=sum(v[0] for v in b.values())
    if not old: raise ValueError('Baseline token count must be positive')
    return {'before_tokens':old,'after_tokens':new,'reduction':1-new/old,'target_60_percent_met':5*new<=2*old,
            'scope':'Operator-supplied matched usage totals; no independent provider billing verification'}


def route(request):
    """Fixed local capabilities only; creative gaps become bounded context packets."""
    kind=request['kind']
    if kind=='camera_plan':
        from studio.direction import propose
        result=propose(request['scene'],request['coverage'])
    elif kind=='story_timeline':
        from studio.core_state import compile_timeline
        result=compile_timeline(request['initial'],request['cues'],request['frames'])
    elif kind=='virtuoso_recipe':
        from production.virtuoso import revision
        from studio.virtuoso import compile_recipe
        result=compile_recipe(request['recipe'],code_revision=revision(),mode='production')
    elif kind=='creative':
        return {'route':'ai_context_required','result':context_packet(request['records'],request['roots'],request['task'],request.get('max_bytes',16000)), 'paid_api_calls':0}
    else: raise ValueError('Unknown capability; no arbitrary execution')
    return {'route':'deterministic_local','result':result,'result_digest':digest(result),'paid_api_calls':0,'state':'draft_requires_review'}


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def world_key(spec, implementation, blender, dependencies):
    return digest({'version':'atelier.accelerator.world/1','spec':spec,'implementation':implementation,
                   'blender':blender,'dependencies':dependencies,'detail':'fixed','haze':0})


def verify_world(folder, key):
    folder=Path(folder)
    record=json.loads((folder/'world.json').read_text(encoding='utf8'))
    if record['key']!=key or record['stage_sha256']!=file_hash(folder/'city.blend') or record['plan_sha256']!=file_hash(folder/'plan.json'):
        raise ValueError('Corrupt compiled world; archive and rebuild explicitly')
    return record


def route_batch(tasks):
    """Route a bounded task batch; fail closed on undeclared or invalid capabilities."""
    if type(tasks) is not list or not 1<=len(tasks)<=96:
        raise ValueError('Expected 1..96 authored tasks')
    results={}
    for row in tasks:
        if type(row) is not dict or set(row)!={'id','request'} or not isinstance(row['id'],str) or not row['id'] or row['id'] in results:
            raise ValueError('Invalid or duplicate task ID')
        results[row['id']]=route(row['request'])
    return {'tasks':results,'local_tasks':sum(r['route']=='deterministic_local' for r in results.values()),
            'ai_tasks':sum(r['route']=='ai_context_required' for r in results.values()),'paid_api_calls':0,
            'state':'draft_requires_review'}
