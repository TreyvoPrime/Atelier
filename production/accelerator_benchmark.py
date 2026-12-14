"""Reproduce the independent-job verification benchmark against the old algorithm."""
import argparse
import json
import tempfile
from statistics import median
from time import perf_counter
from studio.core_runtime import Runtime,compile_jobs
from studio.core_state import canonical


class CountingRuntime(Runtime):
    def __init__(self,*args):
        super().__init__(*args); self.reads=0; self.bytes=0

    def _artifact(self,key):
        data=super()._artifact(key); self.reads+=1; self.bytes+=len(data); return data


class ReferenceRuntime(CountingRuntime):
    """Benchmark-only reproduction of the prior Core.run loop."""
    def run(self, plan, *, max_jobs=20):
        failures={}; executed=[]
        for _ in range(max_jobs):
            status,done,keys=self.inspect(plan)
            ready=[n for n,s in status.items() if s=='ready' and n not in failures]
            if not ready: break
            name=ready[0]; job,key=plan['jobs'][name],keys[name]
            try:
                data=self.handlers[job['stage']](job['payload'],{d:self._artifact(done[d]['artifact']) for d in job['deps']})
                r={'key':key,'status':'completed','artifact':self._store(data)}
                self._atomic(self.root/'receipts'/(key+'.json'),canonical(r).encode())
                executed.append(name)
            except Exception as exc:
                failures[name]=type(exc).__name__+': '+str(exc)
                self._atomic(self.root/'failures'/(key+'.json'),canonical({'key':key,'error':failures[name]}).encode())
        status,_,_=self.inspect(plan); status.update({name:'failed' for name in failures})
        return {'status':status,'executed':executed,'failures':failures}


def benchmark():
    plan=compile_jobs({'jobs':{f'job-{i:02}':{'deps':[],'payload':{'stage':'make','i':i}} for i in range(48)}},code_revision='synthetic-fixture',world_revision='synthetic-fixture')
    handler={'make':lambda p,d:bytes([p['i']])*262144}
    rows={}; artifacts={}
    for label,cls in [('reference',ReferenceRuntime),('accelerator',CountingRuntime)]:
        rows[label]=[]
        for _ in range(3):
            with tempfile.TemporaryDirectory() as d:
                r=cls(d,handler); t=perf_counter(); x=r.run(plan,max_jobs=48); elapsed=perf_counter()-t
                if len(x['executed'])!=48 or x['failures']: raise RuntimeError('Incomplete benchmark')
                rows[label].append({'seconds':elapsed,'artifact_reads':r.reads,'artifact_bytes_verified':r.bytes})
                current=r.inspect(plan)[1]
                if label in artifacts and artifacts[label]!=current: raise RuntimeError('Nondeterministic fixture')
                artifacts[label]=current
    if artifacts['reference']!=artifacts['accelerator']: raise RuntimeError('Artifact identity mismatch')
    return {'trials':rows,'median_speedup':median(x['seconds'] for x in rows['reference'])/median(x['seconds'] for x in rows['accelerator']),
            'artifact_hashes_equal':True,'scope':'synthetic local 48-job artifact verification, not Blender render or financial speedup'}


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
