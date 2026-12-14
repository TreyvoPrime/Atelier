import json
import tempfile
import unittest
from studio import synapse as s
from studio.core_runtime import Runtime
from production.synapse import HANDLERS,fixture


class DepartmentTests(unittest.TestCase):
    def test_existing_department_adapters(self):
        base=fixture(1); scope='shot-00'
        data={
            'world':('environment','world_state',{'schedule':{'merchant':[{'start':1,'end':10,'activity':'idle'}]},'frame':5}),
            'rig':('asset','rig_qualification',{'inventory':{'bones':['root']},'required':{'bones':{'body':'root'}}}),
            'timing':('performance','motion_timing',{'start':1,'stop':61,'steps':4}),
            'budget':('render','render_budget',{'plan':{'frames':24},'seconds_per_frame':2,'bytes_per_frame':1000,'free_bytes':100000,'reserve_bytes':1000})}
        for k,(domain,stage,value) in data.items():
            base['inputs'][scope+'.'+k]={'domain':domain,'scope':scope,'value':value}
            base['jobs'][scope+':'+k]={'scope':scope,'stage':stage,'reads':[scope+'.'+k],'deps':[]}
        with tempfile.TemporaryDirectory() as d:
            r=Runtime(d,HANDLERS); plan=s.compile_spec(base); run=r.run(plan,max_jobs=20)
            self.assertEqual(set(run['status'].values()),{'completed'})
            done=r.inspect(plan)[1]
            def result(k): return json.loads(r._artifact(done[scope+':'+k]['artifact']))
            self.assertEqual(result('world')['actors']['merchant']['activity'],'idle')
            self.assertTrue(result('rig')['ready_for_binding_review'])
            self.assertEqual(len(result('timing')['phases']),61)
            self.assertEqual(result('budget')['estimated_seconds'],48)
