"""V6 local CPU Overdrive, verified asset staging and exact-output worker tuning."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, Future
import json
from multiprocessing import get_context
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from production.accelerator_v4 import (registry as v4_registry, runtime_identity, read, publish, pins, ROOT)
from studio.accelerator_v4 import VERSION, Handler, Store, canonical, digest, file_hash
from studio.accelerator_v6 import plan_run, execute, settings, cpu_limit, memory_available, fast_candidates
from studio.accelerator_v6_assets import plan_assets, stage_assets


def broadphase(vertices, tolerance=.001, budget=500000):
    from studio.draftwire import Bounds
    if not isinstance(vertices,dict) or not 1<=len(vertices)<=1500 or sum(len(v) for v in vertices.values())>100000 or type(budget) is not int or not 1<=budget<=1000000:
        raise ValueError('Geometry planning budget exceeded')
    pairs,checks=fast_candidates({k:Bounds.of(v) for k,v in vertices.items()},tolerance,budget)
    return {'pairs':pairs,'checks':checks,'scope':'AABB candidates only, not final mesh intersection.'}


def parcel_envelopes(layout, floor_height, roof_height):
    """Illustrative axis-aligned lot envelopes; never claim actual mesh bounds."""
    from math import isfinite
    def positive(x):
        return type(x) in (int,float) and isfinite(x) and 0<x<=100
    if not positive(floor_height) or not positive(roof_height) or not isinstance(layout.get('lots'),list) or not 1<=len(layout['lots'])<=512:
        raise ValueError('Invalid envelope dimensions or layout')
    result={}
    for lot in layout['lots']:
        name=lot['id']; x,y=lot['x'],lot['y']; w,d=lot['width'],lot['depth']; floors=lot['floors']
        if not isinstance(name,str) or not name or name in result or not all(type(v) in (int,float) and isfinite(v) for v in (x,y)) or not positive(w) or not positive(d) or type(floors) is not int or not 1<=floors<=9:
            raise ValueError('Invalid parcel envelope')
        result[name]=[[x-d/2,y-w/2,0],[x+d/2,y+w/2,floors*floor_height+roof_height]]
    return result


def lakstin_spec(spec, floor_height, roof_height):
    if spec.get('id')!='lakstin' or spec.get('kind')!='village': raise ValueError('Expected original Lakstin village specification')
    def node(id,op,params,needs): return dict(id=id,op=op,params=params,needs=needs)
    return {'version':VERSION,'nodes':[
        node('lakstin-layout','world_layout',{'spec':spec},{}),
        node('parcel-envelopes','parcel_envelopes',{'floor_height':floor_height,'roof_height':roof_height},{'layout':'lakstin-layout'}),
        node('parcel-review','draftwire_fast',{}, {'vertices':'parcel-envelopes'}),
        node('lakstin-handoff','bundle',{'scope':'Provisional flat parcel envelopes, not actual native terrain or building meshes.'},{'layout':'lakstin-layout','audit':'parcel-review'})],
        'targets':['lakstin-handoff']}


def registry():
    h=v4_registry()
    paths=('studio/accelerator_v6.py','production/accelerator_v6.py','studio/draftwire.py')
    revision=digest({p:file_hash(ROOT/p) for p in paths})
    h['draftwire_fast']=Handler(revision,'geometry',broadphase)
    h['parcel_envelopes']=Handler(revision,'environment',parcel_envelopes)
    return h


_WORKER=None


def init_worker(expected, runtime):
    global _WORKER
    h=registry()
    if pins(h)!=expected or runtime_identity()!=runtime: raise RuntimeError('Worker code/runtime pin changed')
    _WORKER=h


def dispatch(op,args):
    if _WORKER is None or op not in _WORKER: raise RuntimeError('Worker not initialized')
    return canonical(_WORKER[op].call(**json.loads(args)))


def hardware():
    from studio.accelerator_devices import inventory
    data=inventory()
    return {'inventory':data,'cpu_worker_limit':cpu_limit(),'available_memory_bytes':memory_available(),
            'qualified_graph_backends':['cpu'],'gpu_npu_status':'No graph handlers qualified on GPU/NPU; use existing explicit device probes for research only.'}


def check_limits(limits):
    limits=settings(**limits)
    if limits['workers']>cpu_limit(): raise ValueError('Workers exceed detected CPU allocation')
    available=memory_available()
    if available is not None and limits['payload_bytes']>available*.7: raise ValueError('Reservation exceeds 70% of available host/cgroup memory')
    return limits


class InlinePool:
    def submit(self,call,*args):
        f=Future()
        try: f.set_result(call(*args))
        except BaseException as e: f.set_exception(e)
        return f


def run(spec,cache,limits,approval,max_new):
    begin=perf_counter(); limits=check_limits(limits); h=registry(); runtime=runtime_identity(); store=Store(cache)
    try:
        if limits['workers']==1:
            result=execute(spec,h,runtime,limits,store,approval,max_new,InlinePool(),lambda op,args:canonical(h[op].call(**json.loads(args))))
        else:
            with ProcessPoolExecutor(max_workers=limits['workers'],mp_context=get_context('spawn'),initializer=init_worker,initargs=(pins(h),runtime)) as pool:
                result=execute(spec,h,runtime,limits,store,approval,max_new,pool,dispatch)
    finally:
        try: unchanged=pins(h)==pins(registry()) and runtime_identity()==runtime
        except Exception: unchanged=False
        if not unchanged:
            (store.root/'INVALID').touch(); raise ValueError('Implementation/runtime changed; cache invalidated')
    result['wall_seconds']=perf_counter()-begin
    return result


def overlap_independent(graph_fn, asset_fn):
    """Overlap independent graph work and I/O. Neither output authorizes the other."""
    begin=perf_counter()
    with ThreadPoolExecutor(max_workers=1) as io:
        future=io.submit(asset_fn)
        graph=graph_fn()
        assets=future.result()
    return {'state':'preparation_review_required','graph':graph,'assets':assets,
            'wall_seconds':perf_counter()-begin,'paid_api_calls':0,'delivery_approved':False}


def prepare(spec, cache, limits, approval, max_new, asset_plan, asset_cache, asset_approval, io_workers):
    limits=check_limits(limits)
    if plan_run(spec,registry(),runtime_identity(),limits)['approval_digest']!=approval:
        raise ValueError('Exact V6 plan digest required')
    if digest({k:v for k,v in asset_plan.items() if k!='approval_digest'})!=asset_approval or asset_plan['approval_digest']!=asset_approval:
        raise ValueError('Exact asset plan digest required')
    if type(max_new) is not int or not 0<=max_new<=512 or type(io_workers) is not int or not 1<=io_workers<=4:
        raise ValueError('Invalid call or I/O budget')
    if Path(cache).resolve()==Path(asset_cache).resolve(): raise ValueError('Separate graph and asset caches required')
    return overlap_independent(lambda:run(spec,cache,limits,approval,max_new),
                               lambda:stage_assets(asset_plan,asset_cache,asset_approval,io_workers))


def tune(spec, configs, payload_bytes, worker_reserve, max_new, scratch, repeats=3):
    """Compare cold caches, including worker startup and every requested result."""
    if not 2<=len(configs)<=3 or len(set(configs))!=len(configs) or type(repeats) is not int or not 2<=repeats<=3:
        raise ValueError('Choose 2..3 unique configurations and 2..3 trials')
    h=registry(); runtime=runtime_identity(); reference=None; rows=[]
    for workers in configs:
        limits=check_limits(settings(workers,payload_bytes,worker_reserve)); plan=plan_run(spec,h,runtime,limits); times=[]; calls=[]
        for _ in range(repeats):
            with TemporaryDirectory(dir=scratch) as tmp:
                result=run(spec,tmp,limits,plan['approval_digest'],max_new)
            values=(result['target_hashes'],{n['id']:n['value_sha256'] for n in result['nodes']})
            if reference is None: reference=values
            if reference!=values: raise ValueError('Configuration output mismatch')
            times.append(result['wall_seconds']); calls.append(result['new_calls'])
        rows.append({'workers':workers,'seconds':times,'median_seconds':median(times),'new_calls':calls})
    winner=min(rows,key=lambda r:(r['median_seconds'],r['workers']))
    return {'state':'workload_specific_cpu_tuning','graph_digest':plan['graph']['approval_digest'],'runtime':runtime,
            'configurations':rows,'selected_workers':winner['workers'],'exact_json_values':True,'paid_api_calls':0,
            'scope':'Cold local JSON graph timings; not Blender/GPU/NPU or other workload qualification.'}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('hardware')
    a=sub.add_parser('lakstin-spec'); a.add_argument('--floor-height',type=float,required=True); a.add_argument('--roof-height',type=float,required=True); a.add_argument('--out',required=True)
    for name in ('plan','run','prepare','tune'):
        a=sub.add_parser(name); a.add_argument('spec'); a.add_argument('--out',required=True)
        a.add_argument('--payload-mb',type=int,required=True); a.add_argument('--worker-mb',type=int,required=True)
        if name!='tune': a.add_argument('--workers',type=int,required=True)
        if name in ('run','prepare'): a.add_argument('--cache',required=True); a.add_argument('--approve',required=True); a.add_argument('--max-new',type=int,required=True)
        if name=='prepare': a.add_argument('--asset-plan',required=True); a.add_argument('--asset-cache',required=True); a.add_argument('--asset-approve',required=True); a.add_argument('--io-workers',type=int,default=2)
        if name=='tune': a.add_argument('--configs',type=int,nargs='+',required=True); a.add_argument('--scratch',required=True); a.add_argument('--max-new',type=int,required=True); a.add_argument('--repeats',type=int,default=3)
    a=sub.add_parser('asset-plan'); a.add_argument('manifest'); a.add_argument('--root',required=True); a.add_argument('--frame',type=int,required=True); a.add_argument('--horizon',type=int,required=True); a.add_argument('--max-bytes',type=int,required=True); a.add_argument('--out',required=True)
    a=sub.add_parser('asset-stage'); a.add_argument('plan'); a.add_argument('--cache',required=True); a.add_argument('--approve',required=True); a.add_argument('--workers',type=int,default=2); a.add_argument('--out',required=True)
    x=p.parse_args()
    if x.cmd=='hardware': print(json.dumps(hardware(),indent=2)); return
    if Path(x.out).exists(): p.error('Use a new report path')
    if x.cmd=='lakstin-spec': result=lakstin_spec(read(ROOT/'productions/roses/lakstin.json'),x.floor_height,x.roof_height)
    elif x.cmd=='asset-plan': result=plan_assets(x.root,read(x.manifest),x.frame,x.horizon,x.max_bytes)
    elif x.cmd=='asset-stage': result=stage_assets(read(x.plan),x.cache,x.approve,x.workers)
    elif x.cmd=='tune':
        Path(x.scratch).mkdir(parents=True,exist_ok=True)
        result=tune(read(x.spec),x.configs,x.payload_mb*1_000_000,x.worker_mb*1_000_000,x.max_new,x.scratch,x.repeats)
    else:
        limits=check_limits(settings(x.workers,x.payload_mb*1_000_000,x.worker_mb*1_000_000)); spec=read(x.spec)
        if x.cmd=='plan': result=plan_run(spec,registry(),runtime_identity(),limits)
        elif x.cmd=='prepare': result=prepare(spec,x.cache,limits,x.approve,x.max_new,read(x.asset_plan),x.asset_cache,x.asset_approve,x.io_workers)
        else: result=run(spec,x.cache,limits,x.approve,x.max_new)
    publish(x.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('graph','nodes','targets','assets','selected','skipped')},indent=2))


if __name__=='__main__': main()
