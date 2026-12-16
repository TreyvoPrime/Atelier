"""Overdrive: bounded parallel execution for Unity Graph's trusted JSON operations."""
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, wait
from heapq import heappop, heappush
from time import perf_counter
import os
from studio.accelerator_v4 import (VERSION, MAX_NODES, MAX_VALUE, MAX_RUN_BYTES,
                                   canonical, digest, compile_graph)


def settings(workers, payload_bytes, worker_reserve):
    if type(workers) is not int or not 1 <= workers <= 8:
        raise ValueError('Choose 1..8 workers')
    if type(payload_bytes) is not int or not 16_000_000 <= payload_bytes <= 2_000_000_000:
        raise ValueError('Explicit working payload budget required')
    if type(worker_reserve) is not int or not 16_000_000 <= worker_reserve <= payload_bytes:
        raise ValueError('Explicit per-worker reservation required')
    if worker_reserve + MAX_VALUE > payload_bytes:
        raise ValueError('Budget must admit one worker and output')
    return dict(workers=workers, payload_bytes=payload_bytes, worker_reserve=worker_reserve)


def plan_run(spec, handlers, runtime, limits):
    limits = settings(**limits)
    graph = compile_graph(spec, handlers, runtime)
    return {'graph': graph, 'limits': limits, 'backend': 'cpu',
            'approval_digest': digest({'graph': graph['approval_digest'], 'limits': limits, 'backend': 'cpu'})}


def execute(spec, handlers, runtime, limits, store, approval, max_new, pool, dispatch):
    """One coordinator publishes V4-compatible receipts; workers only compute.

    Payload reservations are estimates, not OS-enforced process memory limits.
    Trusted handler registration must ensure deterministic, side-effect-free work.
    """
    begin = perf_counter(); plan = plan_run(spec, handlers, runtime, limits)
    if plan['approval_digest'] != approval: raise ValueError('Exact V6 plan digest required')
    if type(max_new) is not int or not 0 <= max_new <= MAX_NODES: raise ValueError('Explicit new-call budget required')
    graph = plan['graph']; pending = list(graph['nodes']); done = {}; seen = {}; active = {}; keys = set()
    stats = []; calls = 0; retained = 0; reserved = 0; peak = 0
    def finish(row, record, status, elapsed):
        nonlocal retained
        if record['key'] not in seen:
            retained += len(canonical(record['value'])) + len(canonical(record['identity']))
            if retained > min(MAX_RUN_BYTES, limits['payload_bytes']): raise ValueError('Retained payload budget exceeded')
            seen[record['key']] = record
        done[row['id']] = record
        stats.append({'id':row['id'],'op':row['op'],'domain':handlers[row['op']].domain,'status':status,
                      'value_sha256':record['value_sha256'],'seconds':elapsed})
    with store.locked():
        try:
            while pending or active:
                progress = False
                for row in pending[:]:
                    if any(dep not in done for dep in row['needs'].values()): continue
                    started = perf_counter(); op = row['op']
                    deps = {arg:done[dep] for arg,dep in row['needs'].items()}
                    identity = {'version':VERSION,'op':op,'pin':graph['pins'][op],'runtime':runtime,
                                'params':row['params'],'inputs':{arg:r['value_sha256'] for arg,r in deps.items()}}
                    key = digest(identity)
                    if key in keys: continue
                    record = seen.get(key); status = 'in_run_reuse'
                    if record is None:
                        record = store.read(key, identity); status = 'disk_reuse'
                    if record is not None:
                        if retained + reserved + (0 if key in seen else len(canonical(record['value']))+len(canonical(identity))) > limits['payload_bytes']:
                            continue
                        finish(row,record,status,perf_counter()-started); pending.remove(row); progress=True; continue
                    if len(active) >= limits['workers'] or calls >= max_new: continue
                    args = canonical({**row['params'],**{arg:r['value'] for arg,r in deps.items()}})
                    reserve = limits['worker_reserve'] + len(args)*2 + MAX_VALUE + len(canonical(identity))
                    if retained + reserved + reserve > limits['payload_bytes']: continue
                    future = pool.submit(dispatch,op,args)
                    active[future]=(row,key,identity,reserve,started); keys.add(key); reserved+=reserve; calls+=1
                    pending.remove(row); progress=True; peak=max(peak,len(active))
                if active:
                    ready,_=wait(active,return_when=FIRST_COMPLETED)
                    for future in ready:
                        row,key,identity,reserve,started=active.pop(future); keys.remove(key); reserved-=reserve
                        data=future.result()
                        if not isinstance(data,bytes) or len(data)>MAX_VALUE: raise ValueError('Invalid worker result')
                        import json
                        value=json.loads(data)
                        if canonical(value)!=data: raise ValueError('Noncanonical worker output')
                        record={'key':key,'identity':identity,'value':value,'value_sha256':digest(value)}
                        finish(row,record,'computed',perf_counter()-started); store.put(key,record)
                elif pending and not progress:
                    raise RuntimeError('New-call or payload budget exhausted; completed entries retained')
        except BaseException:
            for future in active: future.cancel()
            # Drain before releasing the coordinator lock. Workers never publish receipts.
            if active: wait(active)
            raise
    order={row['id']:i for i,row in enumerate(graph['nodes'])}; stats.sort(key=lambda r:order[r['id']])
    return {'state':'local_results_review_required','approval_digest':approval,'graph_digest':graph['approval_digest'],
            'backend':'cpu','targets':{k:done[k]['value'] for k in graph['targets']},
            'target_hashes':{k:done[k]['value_sha256'] for k in graph['targets']},'nodes':stats,
            'counts':dict(Counter(s['status'] for s in stats)),'skipped':graph['skipped'],'new_calls':calls,
            'peak_parallel_jobs':peak,'retained_payload_bytes':retained,'limits':limits,
            'wall_seconds':perf_counter()-begin,'paid_api_calls':0,'delivery_approved':False}


def cpu_limit():
    count=getattr(os,'process_cpu_count',os.cpu_count)() or 1
    try: count=min(count,len(os.sched_getaffinity(0)))
    except AttributeError: pass
    try:
        from pathlib import Path
        q,p=Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if q!='max': count=min(count,max(1,int(q)//int(p)))
    except (OSError,ValueError): pass
    return max(1,min(8,count))


def memory_available():
    """Best effort host/cgroup observation. None means unavailable."""
    result=None
    try:
        import psutil
        result=int(psutil.virtual_memory().available)
    except ImportError: pass
    try:
        from pathlib import Path
        cap=Path('/sys/fs/cgroup/memory.max').read_text().strip()
        if cap!='max':
            free=max(0,int(cap)-int(Path('/sys/fs/cgroup/memory.current').read_text()))
            result=free if result is None else min(result,free)
    except (OSError,ValueError): pass
    return result


def fast_candidates(bounds, tolerance, budget):
    """Equivalent DraftWire pairs and original X-check count via adaptive sweep.

    Count comparisons on all axes with heaps, then enumerate the sparsest axis.
    Preserve original X budget failure even if a different axis is cheaper.
    """
    from math import isfinite
    if not isfinite(tolerance) or tolerance<0 or type(budget) is not int or budget<1:
        raise ValueError('Invalid sweep budget/tolerance')
    orders=[]; counts=[]
    for axis in range(3):
        order=sorted(bounds,key=lambda n:(bounds[n].lo[axis],n)); heap=[]; checks=0
        for n in order:
            box=bounds[n]; edge=box.lo[axis]+(tolerance if axis==0 else 0)
            while heap and heap[0]<=edge: heappop(heap)
            checks+=len(heap); heappush(heap,box.hi[axis])
        orders.append(order); counts.append(checks)
    if counts[0]>budget: raise ValueError('Broad-phase budget exceeded; audit a smaller region')
    axis=min(range(3),key=lambda i:counts[i])
    if axis==0:
        from studio.draftwire import candidates
        return candidates(bounds,tolerance,budget)
    active=[]; pairs=[]
    for n in orders[axis]:
        box=bounds[n]; active=[o for o in active if bounds[o].hi[axis]>box.lo[axis]+(tolerance if axis==0 else 0)]
        for other in active:
            first,second=sorted((n,other),key=lambda k:(bounds[k].lo[0],k))
            if bounds[first].hi[0]>bounds[second].lo[0]+tolerance and min(box.overlap(bounds[other]))>tolerance:
                pairs.append(tuple(sorted((n,other))))
        active.append(n)
    return sorted(pairs),counts[0]
