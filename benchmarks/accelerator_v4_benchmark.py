"""Reproducible DraftWire broadphase workload. Geometry is synthetic; algorithm is real."""
import json
from statistics import median
from tempfile import TemporaryDirectory
from studio.accelerator_v4 import VERSION, Handler, Store, compile_graph, execute, compare_runs
from production.accelerator_v4 import broadphase


def benchmark():
    vertices={f'object-{i:04}':[[0,i*2,0],[1,i*2+1,1]] for i in range(600)}
    nodes=[dict(id=f'audit-{i:02}',op='draftwire_bounds',params={'vertices':vertices},needs={}) for i in range(16)]
    spec=dict(version=VERSION,nodes=nodes,targets=[n['id'] for n in nodes])
    handlers={'draftwire_bounds':Handler('draftwire-v4-fixture','geometry',broadphase)}
    approval=compile_graph(spec,handlers,'benchmark')['approval_digest']
    results=[]
    for i in range(3):
        with TemporaryDirectory() as tmp:
            store=Store(tmp)
            baseline=execute(spec,handlers,'benchmark',store,approval,16,reuse=False)
            cold=execute(spec,handlers,'benchmark',store,approval,16)
            warm=execute(spec,handlers,'benchmark',store,approval,0)
            results.append(dict(baseline_seconds=baseline['wall_seconds'],cold_seconds=cold['wall_seconds'],warm_seconds=warm['wall_seconds'],baseline_calls=baseline['new_calls'],cold_calls=cold['new_calls'],warm_calls=warm['new_calls'],cold=compare_runs(baseline,cold),warm=compare_runs(baseline,warm)))
    return {'scope':'16 identical requests, 600 synthetic boxes, actual DraftWire Bounds/candidates; 3 independent temp caches. All demanded JSON values identical; no Blender or AI calls.','trials':results,'median_baseline_seconds':median(x['baseline_seconds'] for x in results),'median_cold_seconds':median(x['cold_seconds'] for x in results),'median_warm_seconds':median(x['warm_seconds'] for x in results),'median_cold_speedup':median(x['cold']['wall_speedup'] for x in results),'median_warm_speedup':median(x['warm']['wall_speedup'] for x in results)}


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
