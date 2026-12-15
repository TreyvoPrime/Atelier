"""Core incremental run regression; no Blender or external services."""
import tempfile
import unittest
from pathlib import Path
from studio.core_runtime import Runtime,compile_jobs
from studio.accelerator import priority_order


def plan():
    return compile_jobs({'jobs':{'a':{'deps':[],'payload':{'stage':'make','value':'a'}},
        'b':{'deps':['a'],'payload':{'stage':'make','value':'b'}},
        'c':{'deps':[],'payload':{'stage':'make','value':'c'}},
        'review':{'deps':['b'],'payload':{'stage':'creator_review'}},
        'final':{'deps':['review'],'payload':{'stage':'make','value':'f'}}}},code_revision='fixture',world_revision='fixture')


def make(p,deps):
    return p['value'].encode()+b''.join(deps.values())


class RuntimeAccelerationTests(unittest.TestCase):
    def test_budget_resume_and_review(self):
        with tempfile.TemporaryDirectory() as d:
            r=Runtime(d,{'make':make}); p=plan()
            first=r.run(p,max_jobs=1,instrument=True)
            self.assertEqual(first['executed'],['a']); self.assertEqual(first['telemetry']['attempted'],1)
            second=r.run(p,instrument=True)
            self.assertEqual(second['executed'],['b','c']); self.assertEqual(second['telemetry']['reused'],['a'])
            self.assertEqual(second['status']['review'],'review_required'); self.assertEqual(second['status']['final'],'waiting')
            r.approve(p,'review',operator='test',evidence=b'checked')
            self.assertEqual(r.run(p)['executed'],['final']); self.assertEqual(r.run(p)['executed'],[])
    def test_priority_respects_dependencies_and_identity(self):
        p=plan(); priority=priority_order(p,{'c':100})
        with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory() as e:
            a=Runtime(d,{'make':make}); b=Runtime(e,{'make':make})
            x=a.run(p,priority=priority,instrument=True); b.run(p)
            self.assertEqual(x['executed'][0],'c'); self.assertLess(x['executed'].index('a'),x['executed'].index('b'))
            self.assertEqual(a.inspect(p)[1],b.inspect(p)[1])
            with self.assertRaises(ValueError): a.run(p,priority=['c'])
    def test_corrupt_cache_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            r=Runtime(d,{'make':make}); p=plan(); r.run(p); key=r.inspect(p)[1]['a']['artifact']
            (Path(d)/'artifacts'/key).write_bytes(b'corrupt')
            x=r.run(p,instrument=True)
            self.assertEqual(x['executed'],['a']); self.assertIn('b',x['telemetry']['reused'])
    def test_failure_blocks_dependents(self):
        def fail(p,deps):
            if p['value']=='a': raise RuntimeError('fixture failure')
            return make(p,deps)
        with tempfile.TemporaryDirectory() as d:
            x=Runtime(d,{'make':fail}).run(plan(),instrument=True)
            self.assertEqual(x['status']['a'],'failed'); self.assertEqual(x['status']['b'],'waiting')
            self.assertEqual(x['executed'],['c']); self.assertEqual(x['telemetry']['attempted'],2)
            self.assertIsNone(x['telemetry']['operations'][0]['device'])
    def test_tampering_during_execution_detected(self):
        with tempfile.TemporaryDirectory() as d:
            p=plan(); r=Runtime(d,{'make':make}); r.run(p,max_jobs=1)
            key=r.inspect(p)[1]['a']['artifact']
            def handler(payload,deps):
                if payload['value']=='c': (Path(d)/'artifacts'/key).write_bytes(b'bad')
                return make(payload,deps)
            r.handlers['make']=handler
            x=r.run(p,priority=['a','c','b','review','final'],instrument=True)
            self.assertEqual(x['status']['b'],'failed'); self.assertNotIn('b',x['executed'])
