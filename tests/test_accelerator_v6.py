import copy
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import json
import unittest
from studio.accelerator_v4 import VERSION, Handler, Store, canonical, compile_graph, execute as serial, file_hash
from studio.accelerator_v6 import settings, plan_run, execute, fast_candidates
from studio.accelerator_v6_assets import plan_assets, stage_assets
from studio.draftwire import Bounds, candidates


def produce(n): return {'value':n%2}
def dependent(value): return value['value']+10
def dispatch(op,args): return canonical({'produce':produce,'dependent':dependent}[op](**json.loads(args)))
def node(id,op,params=None,needs=None): return dict(id=id,op=op,params=params or {},needs=needs or {})


class Scheduler(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(); self.addCleanup(t.cleanup); self.store=Store(t.name)
        self.h={'produce':Handler('1','assets',produce),'dependent':Handler('1','world',dependent)}
        self.spec=dict(version=VERSION,nodes=[node('a','produce',{'n':1}),node('alias','produce',{'n':1}),node('b','dependent',needs={'value':'a'}),node('c','dependent',needs={'value':'alias'}),node('d','produce',{'n':2}),node('unused','produce',{'n':4})],targets=['b','c','d'])
        self.limits=settings(2,200_000_000,32_000_000)
    def run_graph(self,spec=None,budget=10,pool_type=ThreadPoolExecutor,limits=None):
        spec=spec or self.spec; limits=limits or self.limits
        p=plan_run(spec,self.h,'test',limits)
        kw={'mp_context':get_context('spawn')} if pool_type is ProcessPoolExecutor else {}
        with pool_type(max_workers=limits['workers'],**kw) as pool:
            return execute(spec,self.h,'test',limits,self.store,p['approval_digest'],budget,pool,dispatch)
    def test_process_pool(self):
        r=self.run_graph(pool_type=ProcessPoolExecutor); self.assertEqual(r['targets'],{'b':11,'c':11,'d':{'value':0}}); self.assertEqual(r['new_calls'],3); self.assertEqual(r['peak_parallel_jobs'],2); self.assertEqual(r['skipped'],['unused'])
    def test_warm(self):
        self.run_graph(); r=self.run_graph(budget=0); self.assertEqual(r['new_calls'],0); self.assertEqual(r['peak_parallel_jobs'],0)
    def test_v4_compatibility(self):
        p=compile_graph(self.spec,self.h,'test'); a=serial(self.spec,self.h,'test',self.store,p['approval_digest'],10)
        b=self.run_graph(budget=0); self.assertEqual(a['target_hashes'],b['target_hashes']); self.assertEqual(b['new_calls'],0)
    def test_value_cutoff(self):
        self.run_graph(); s=copy.deepcopy(self.spec); s['nodes'][0]['params']['n']=3; s['nodes'][1]['params']['n']=3
        self.assertEqual(self.run_graph(s,budget=1)['new_calls'],1)
    def test_budget_resume(self):
        with self.assertRaises(RuntimeError): self.run_graph(budget=1)
        self.assertEqual(self.run_graph(budget=2)['new_calls'],2)
    def test_memory_admission(self):
        r=self.run_graph(limits=settings(2,60_000_000,32_000_000)); self.assertEqual(r['peak_parallel_jobs'],1)
        with self.assertRaises(ValueError): settings(1,32_000_000,32_000_000)
    def test_approval(self):
        with ThreadPoolExecutor(1) as pool:
            with self.assertRaises(ValueError): execute(self.spec,self.h,'test',self.limits,self.store,'bad',10,pool,dispatch)
    def test_corruption(self):
        self.run_graph(); next(self.store.root.rglob('*.json')).write_text('{}')
        with self.assertRaises(ValueError): self.run_graph()


class Geometry(unittest.TestCase):
    def test_random_equivalence(self):
        rng=Random(42)
        for _ in range(40):
            bounds={}
            for i in range(80):
                lo=tuple(rng.uniform(-10,10) for _ in range(3)); hi=tuple(x+rng.uniform(0,4) for x in lo)
                bounds[str(i)]=Bounds(lo,hi)
            for tol in (0,.001,.5): self.assertEqual(fast_candidates(bounds,tol,100000),candidates(bounds,tol,100000))
    def test_touching_and_degenerate(self):
        b={'a':Bounds((0,0,0),(1,1,1)),'b':Bounds((1,0,0),(2,1,1)),'c':Bounds((.2,.2,.2),(.8,.8,.8)),'d':Bounds((.5,.5,.5),(.5,1,1))}
        self.assertEqual(fast_candidates(b,0,100),candidates(b,0,100))
    def test_original_budget(self):
        b={str(i):Bounds((0,2*i,0),(1,2*i+1,1)) for i in range(20)}
        with self.assertRaises(ValueError): fast_candidates(b,0,5)


class Pipeline(unittest.TestCase):
    def test_overlapping_independent_work(self):
        from threading import Barrier
        from production.accelerator_v6 import overlap_independent
        barrier=Barrier(2,timeout=2)
        def graph(): barrier.wait(); return {'graph':'ok'}
        def assets(): barrier.wait(); return {'assets':'ok'}
        r=overlap_independent(graph,assets)
        self.assertEqual(r['graph'],{'graph':'ok'}); self.assertEqual(r['assets'],{'assets':'ok'})


class Lakstin(unittest.TestCase):
    def test_actual_locked_layout(self):
        from production.accelerator_v6 import lakstin_spec, parcel_envelopes, broadphase, InlinePool
        from production.accelerator_v4 import ROOT, bundle
        from studio.world import layout, fingerprint
        world=json.loads((ROOT/'productions/roses/lakstin.json').read_text())
        spec=lakstin_spec(world,3,1.5); expected=layout(world)
        h={name:Handler('fixture','environment',fn) for name,fn in [('world_layout',layout),('parcel_envelopes',parcel_envelopes),('draftwire_fast',broadphase),('bundle',bundle)]}
        limits=settings(1,100_000_000,32_000_000); runtime='fixture'
        plan=plan_run(spec,h,runtime,limits)
        with TemporaryDirectory() as tmp:
            r=execute(spec,h,runtime,limits,Store(tmp),plan['approval_digest'],4,InlinePool(),lambda op,args:canonical(h[op].call(**json.loads(args))))
        value=r['targets']['lakstin-handoff']; self.assertEqual(value['layout'],expected); self.assertEqual(value['layout']['source'],fingerprint(world))
        self.assertEqual(len(value['layout']['lots']),16); self.assertEqual(value['audit']['pairs'],[])

    def test_invalid_envelopes(self):
        from production.accelerator_v6 import parcel_envelopes
        with self.assertRaises(ValueError): parcel_envelopes({'lots':[]},3,1.5)


class Assets(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(); self.addCleanup(t.cleanup); self.root=Path(t.name)/'source'; self.root.mkdir(); self.cache=Path(t.name)/'cache'
        self.rows=[]
        for name,data,when in [('a.blend',b'first',1),('b.blend',b'first',2),('c.png',b'second',50)]:
            p=self.root/name; p.write_bytes(data); self.rows.append(dict(path=name,sha256=file_hash(p),bytes=len(data),needed_at=when))
    def test_lookahead_and_reuse(self):
        p=plan_assets(self.root,self.rows,1,10,100); self.assertEqual(len(p['selected']),1)
        r=stage_assets(p,self.cache,p['approval_digest']); self.assertEqual(r['staged_bytes'],5)
        self.assertEqual(stage_assets(p,self.cache,p['approval_digest'])['staged_bytes'],0)
    def test_budget(self): self.assertEqual(plan_assets(self.root,self.rows,1,100,5)['selected_bytes'],5)
    def test_change(self):
        p=plan_assets(self.root,self.rows,1,10,100); (self.root/'a.blend').write_bytes(b'other')
        with self.assertRaises(ValueError): stage_assets(p,self.cache,p['approval_digest'])
    def test_escape_and_approval(self):
        p=plan_assets(self.root,self.rows,1,10,100)
        with self.assertRaises(ValueError): stage_assets(p,self.cache,'bad')
        self.rows[0]['path']=str(self.root/'a.blend')
        with self.assertRaises(ValueError): plan_assets(self.root,self.rows,1,10,100)


if __name__=='__main__': unittest.main()
