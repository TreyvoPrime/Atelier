import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from studio.accelerator_v10 import digest,compile_directive
from studio.accelerator_v11 import VERSION,tasks,expand
from production import accelerator_v11 as runner


class ProcedureTests(unittest.TestCase):
    def setUp(self):
        self.plan={'fps':24,'shots':[{'id':'a','seconds':2,'lens':40},{'id':'b','seconds':3,'lens':50}], 'world':{'seed':423}}
        self.request={'version':VERSION,'expected_plan':digest(self.plan),'procedures':[{'procedure':'lens','targets':['a','b'],'mode':'scale','value':1.2}], 'max_operations':4,'max_panels':2,'max_frames':120}
    def expand(self,values=None): return expand(self.plan,self.request,values or {})
    def test_batch(self):
        old=copy.deepcopy(self.plan); r=self.expand(); self.assertEqual([x['after'] for x in r['directive']['operations']],[48,60]); self.assertEqual(r['review_panels'],2); self.assertEqual(self.plan,old)
    def test_native_catalog(self):
        self.request['procedures'] += [{'procedure':'soften_sun','targets':['Sun'],'mode':'set','value':.2},{'procedure':'surface_metallic','targets':['Roof'],'mode':'set','value':.5}]
        r=self.expand({('light.sun_angle','Sun'):.1,('material.metallic','Roof'):.2}); self.assertEqual(r['operations'],4); self.assertEqual(compile_directive(self.plan,r['directive'])['route'],'native_candidate')
    def test_exact_static_set(self):
        self.request['procedures']=[{'procedure':'light_balance','targets':['Sun'],'mode':'scale','value':2}]
        for v in ({},{('light.energy','Sun'):2.,('light.energy','Other'):1.}):
            with self.assertRaises(ValueError): self.expand(v)
    def test_no_change(self):
        self.request['procedures'][0]['value']=1; r=self.expand(); self.assertEqual(r['route'],'no_change'); self.assertEqual(r['new_native_runs'],0)
    def test_partial_noop(self):
        self.request['procedures'][0].update(mode='set',value=40); r=self.expand(); self.assertEqual(r['operations'],1); self.assertEqual(r['unchanged'][0]['target'],'a')
    def test_conflict(self):
        self.request['procedures']*=2
        with self.assertRaises(ValueError): self.expand()
    def test_budget(self):
        self.request['max_operations']=1
        with self.assertRaises(ValueError): self.expand()
    def test_stale(self):
        self.plan['shots'][0]['lens']=41
        with self.assertRaises(ValueError): self.expand()
    def test_fractional_camera(self):
        self.request['procedures'][0]['value']=1.01
        with self.assertRaises(ValueError): self.expand()
    def test_range_and_unknown(self):
        self.request['procedures'][0].update(mode='set',value=300)
        with self.assertRaises(ValueError): self.expand()
        self.request['procedures'][0]['procedure']='arbitrary_script'
        with self.assertRaises(ValueError): self.expand()
    def test_canonical_expansion(self):
        a=self.expand(); self.request['procedures'][0]['targets'].reverse(); b=self.expand(); self.assertEqual(a,b)
    def test_run_once(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp); identity={'source':'fixture'}
            with patch.object(runner,'source_pin',return_value=(self.plan,identity)),patch.object(runner,'capture',return_value={}),patch.object(runner.frugal,'prepare',return_value={'route':'native_candidate','approval_digest':'native-pin'}),patch.object(runner.frugal,'run',return_value={'state':'artist_review_required','new_native_runs':1}) as native:
                receipt=runner.prepare(folder,self.request,'fixture',[])
                result=runner.run(folder,receipt,'fixture',[],receipt['approval_digest'],folder/'cache')
                self.assertEqual(result['new_native_runs'],1); native.assert_called_once(); self.assertEqual(len(native.call_args.args[1]['operations']),2)
                receipt['body']['request']['max_panels']=3
                with self.assertRaises(ValueError): runner.run(folder,receipt,'fixture',[],receipt['approval_digest'],folder/'cache')
                native.assert_called_once()
    def test_noop_no_native(self):
        self.request['procedures'][0]['value']=1
        with TemporaryDirectory() as tmp:
            with patch.object(runner,'source_pin',return_value=(self.plan,{'source':'fixture'})),patch.object(runner,'capture',return_value={}),patch.object(runner.frugal,'run') as native:
                receipt=runner.prepare(tmp,self.request,'fixture',[]); r=runner.run(tmp,receipt,'fixture',[],receipt['approval_digest'],tmp)
                self.assertEqual(r['state'],'no_change_requested'); native.assert_not_called()
    def test_source_change(self):
        with TemporaryDirectory() as tmp:
            with patch.object(runner,'source_pin',return_value=(self.plan,{'source':'fixture'})),patch.object(runner,'capture',return_value={}),patch.object(runner.frugal,'prepare',return_value={'route':'native_candidate','approval_digest':'native-pin'}):
                receipt=runner.prepare(tmp,self.request,'fixture',[])
            with patch.object(runner,'source_pin',return_value=(self.plan,{'source':'changed'})),patch.object(runner.frugal,'run') as native:
                with self.assertRaises(ValueError): runner.run(tmp,receipt,'fixture',[],receipt['approval_digest'],tmp)
                native.assert_not_called()

if __name__=='__main__': unittest.main()
