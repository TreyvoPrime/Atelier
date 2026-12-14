"""Actual DraftWire sweep comparison and independent CPU graph workload."""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import json
from studio.accelerator_v4 import VERSION, Handler, Store, canonical, compile_graph, execute as serial
from studio.accelerator_v6 import fast_candidates, plan_run, execute, settings, cpu_limit
from studio.draftwire import Bounds, candidates
from production.accelerator_v4 import broadphase


def dispatch(op,args):
    if op!='draftwire_bounds': raise ValueError(op)
    return canonical(broadphase(**json.loads(args)))


def benchmark():
    boxes={str(i):Bounds((0,i*2,0),(1,i*2+1,1)) for i in range(1000)}
    pairs=[]
    for _ in range(5):
        t=perf_counter(); a=candidates(boxes,.001,500000); old=perf_counter()-t
        t=perf_counter(); b=fast_candidates(boxes,.001,500000); new=perf_counter()-t
        if a!=b: raise ValueError('Geometry mismatch')
        pairs.append({'baseline_seconds':old,'optimized_seconds':new,'speedup':old/new,'baseline_x_checks':a[1],'pairs':len(a[0])})
    nodes=[]
    for k in range(4):
        vertices={str(i):[[0,i*2+k*.125,0],[1,i*2+1+k*.125,1]] for i in range(950)}
        nodes.append(dict(id=f'audit-{k}',op='draftwire_bounds',params={'vertices':vertices},needs={}))
    spec=dict(version=VERSION,nodes=nodes,targets=[n['id'] for n in nodes]); handlers={'draftwire_bounds':Handler('fixture','geometry',broadphase)}
    runtime='benchmark'; workers=min(4,cpu_limit()); limits=settings(workers,512_000_000,64_000_000)
    graph=compile_graph(spec,handlers,runtime); plan=plan_run(spec,handlers,runtime,limits); runs=[]
    for _ in range(3):
        with TemporaryDirectory() as base, TemporaryDirectory() as candidate:
            t=perf_counter(); a=serial(spec,handlers,runtime,Store(base),graph['approval_digest'],4,reuse=False); old=perf_counter()-t
            t=perf_counter()
            with ProcessPoolExecutor(max_workers=workers,mp_context=get_context('spawn')) as pool:
                b=execute(spec,handlers,runtime,limits,Store(candidate),plan['approval_digest'],4,pool,dispatch)
            new=perf_counter()-t
            if a['target_hashes']!=b['target_hashes'] or a['new_calls']!=b['new_calls']: raise ValueError('Graph mismatch')
            runs.append({'baseline_seconds':old,'parallel_seconds':new,'speedup':old/new,'calls':b['new_calls'],'peak_jobs':b['peak_parallel_jobs']})
    return {'scope':'Synthetic boxes, actual DraftWire algorithm. Adaptive sweep exact pairs and original X-check count; independent cold CPU graph uses original kernel on four different inputs, includes worker startup/cache writes. No native Blender or paid calls.',
            'geometry_trials':pairs,'median_geometry_speedup':median(r['speedup'] for r in pairs),
            'parallel_workers':workers,'parallel_trials':runs,'median_parallel_speedup':median(r['speedup'] for r in runs),'exact_results':True}


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
