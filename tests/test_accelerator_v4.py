import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from studio.accelerator_v4 import VERSION, Handler, Store, compile_graph, execute, compare_runs
from studio.accelerator_v4_metrics import qualify, test_impact


def node(id,op,params=None,needs=None): return dict(id=id,op=op,params=params or {},needs=needs or {})


class GraphTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(); self.addCleanup(t.cleanup); self.store=Store(t.name); self.calls=[]
        def produce(n): self.calls.append(('produce',n)); return {'value':n%2}
        def dependent(value): self.calls.append(('dependent',value)); return value['value']+10
        def mutation(value): value['value']=100; return value
        self.handlers={'produce':Handler('1','assets',produce),'dependent':Handler('1','world',dependent),'mutate':Handler('1','test',mutation)}
        self.spec=dict(version=VERSION,nodes=[node('a','produce',{'n':1}),node('alias','produce',{'n':1}),node('b','dependent',needs={'value':'a'}),node('c','dependent',needs={'value':'alias'}),node('unused','produce',{'n':2})],targets=['b','c'])
    def run_graph(self,spec=None,budget=10,reuse=True,handlers=None,runtime='test'):
        spec=spec or self.spec; handlers=handlers or self.handlers
        p=compile_graph(spec,handlers,runtime)
        return execute(spec,handlers,runtime,self.store,p['approval_digest'],budget,reuse=reuse)
    def test_demand_and_alias(self):
        r=self.run_graph(); self.assertEqual(r['new_calls'],2); self.assertEqual(r['targets'],{'b':11,'c':11}); self.assertEqual(r['skipped'],['unused']); self.assertEqual(r['counts']['in_run_reuse'],2)
    def test_warm(self):
        self.run_graph(); r=self.run_graph(budget=0); self.assertEqual(r['new_calls'],0); self.assertEqual(r['counts']['disk_reuse'],2)
    def test_value_cutoff(self):
        self.run_graph(); s=copy.deepcopy(self.spec); s['nodes'][0]['params']['n']=3; s['nodes'][1]['params']['n']=3
        r=self.run_graph(s,budget=1); self.assertEqual(r['new_calls'],1); self.assertEqual(r['targets'],{'b':11,'c':11})
    def test_changed_output(self):
        self.run_graph(); s=copy.deepcopy(self.spec); s['nodes'][0]['params']['n']=2
        r=self.run_graph(s); self.assertEqual(r['new_calls'],2); self.assertEqual(r['targets'],{'b':10,'c':11})
    def test_revision_and_runtime(self):
        self.run_graph(); h=dict(self.handlers); h['produce']=Handler('2','assets',h['produce'].call)
        self.assertEqual(self.run_graph(handlers=h)['new_calls'],1); self.assertEqual(self.run_graph(runtime='other')['new_calls'],2)
    def test_budget_recovery(self):
        with self.assertRaises(RuntimeError): self.run_graph(budget=1)
        self.assertEqual(self.run_graph(budget=1)['new_calls'],1)
    def test_corrupt(self):
        self.run_graph(); p=next(self.store.root.rglob('*.json')); p.write_text('{}')
        with self.assertRaises(ValueError): self.run_graph()
    def test_lock(self):
        with self.store.locked():
            with self.assertRaises(RuntimeError): self.run_graph()
    def test_bad_graphs(self):
        for change in ('cycle','unknown','duplicate','unregistered','conflict'):
            s=copy.deepcopy(self.spec)
            if change=='cycle': s['nodes'][0]['needs']={'other':'b'}
            elif change=='unknown': s['nodes'][-1]['needs']={'other':'missing'}
            elif change=='duplicate': s['nodes'].append(s['nodes'][0])
            elif change=='unregistered': s['nodes'][0]['op']='shell'
            else: s['nodes'][0]['needs']={'n':'alias'}
            with self.assertRaises(ValueError): self.run_graph(s)
    def test_approval(self):
        with self.assertRaises(ValueError): execute(self.spec,self.handlers,'test',self.store,'bad',10)
        self.assertEqual(self.calls,[])
    def test_mutation_isolation(self):
        s=copy.deepcopy(self.spec); s['nodes'].append(node('mut','mutate',needs={'value':'a'})); s['targets']=['mut','b']
        self.assertEqual(self.run_graph(s)['targets'],{'mut':{'value':100},'b':11})
    def test_compare(self):
        baseline=self.run_graph(reuse=False); candidate=self.run_graph(); r=compare_runs(baseline,candidate)
        self.assertTrue(r['exact_json_values']); self.assertEqual(r['new_calls_saved'],2)
        candidate['target_hashes']['b']='bad'
        with self.assertRaises(ValueError): compare_runs(baseline,candidate)
    def test_failed_operation_not_published(self):
        def fail(n): raise RuntimeError('bad')
        h=dict(self.handlers); h['produce']=Handler('1','assets',fail)
        with self.assertRaises(RuntimeError): self.run_graph(handlers=h)
        self.assertFalse(list(self.store.root.rglob('*.json')))


class MetricsTests(unittest.TestCase):
    def row(self,seconds,accepted=True,cost=20,tokens=20,domain='assets'):
        return dict(task='a',domain=domain,seconds=seconds,accepted=accepted,evidence='same result' if accepted else None,cost_microusd=cost,tokens=tokens)
    def test_all_attempts(self):
        r=qualify([self.row(6,False),self.row(4)],[self.row(2,cost=10,tokens=5)])
        self.assertTrue(r['all_reported_domains_5x']); self.assertEqual(r['total']['baseline']['attempts'],2); self.assertEqual(r['total']['cost_reduction'],.75)
    def test_unknown_cost(self):
        r=qualify([self.row(5,cost=None)],[self.row(1)]); self.assertIsNone(r['total']['cost_reduction'])
    def test_mismatched_evidence(self):
        b=self.row(1); b['evidence']='different'
        with self.assertRaises(ValueError): qualify([self.row(5)],[b])
    def test_impact(self):
        m={'a.py':['a']}; self.assertEqual(test_impact(['a.py'],m,['a','b'])['selected_tests'],['a']); self.assertTrue(test_impact(['new.py'],m,['a','b'])['full_suite_required'])


if __name__=='__main__': unittest.main()
