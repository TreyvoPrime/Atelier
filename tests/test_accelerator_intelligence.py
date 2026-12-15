import json
import tempfile
import unittest
from pathlib import Path
from studio.accelerator_intelligence import context_packet,token_comparison,world_key,verify_world,file_hash,route,route_batch
from production.accelerator_temporal import midpoint,qualify


class IntelligenceTests(unittest.TestCase):
    def test_context(self):
        records={'hero':{'data':{'name':'Kordian'},'requires':['canon']},'canon':{'data':'locked','requires':[]}}
        records.update({f'unrelated-{i}':{'data':'Unrelated asset metadata '*100,'requires':[]} for i in range(20)})
        r=context_packet(records,['hero'],'Plan reaction')
        self.assertEqual(r['packet']['records'],{k:records[k] for k in ['hero','canon']})
        self.assertGreater(r['byte_reduction'],.6)
        with self.assertRaises(ValueError): context_packet(records,['missing'],'Plan')
        with self.assertRaises(ValueError): context_packet(records,['hero'],'Plan',20)
        records['canon']['requires']=['hero']
        with self.assertRaises(ValueError): context_packet(records,['hero'],'Plan')

    def test_token_counts(self):
        def row(i,o,ok=True): return dict(task='a',accepted=ok,input_tokens=i,output_tokens=o)
        r=token_comparison([row(800,200)],[row(50,50,False),row(200,100)])
        self.assertTrue(r['target_60_percent_met']); self.assertEqual(r['after_tokens'],400)
        with self.assertRaises(ValueError): token_comparison([row(800,200)],[row(100,0,False)])
        with self.assertRaises(ValueError): token_comparison([row(800,200)],[row(None,0)])

    def test_world_key_and_corruption(self):
        key=world_key({'city':'Radawn'},'code','blender',{})
        self.assertNotEqual(key,world_key({'city':'Radawn'},'newcode','blender',{}))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'city.blend').write_bytes(b'fake stage'); (p/'plan.json').write_text('{}')
            (p/'world.json').write_text(json.dumps({'key':key,'stage_sha256':file_hash(p/'city.blend'),'plan_sha256':file_hash(p/'plan.json')}))
            self.assertEqual(verify_world(p,key)['key'],key)
            (p/'city.blend').write_bytes(b'changed')
            with self.assertRaises(ValueError): verify_world(p,key)

    def test_temporal(self):
        import numpy as np
        a=np.zeros((64,64,3),dtype=np.uint8); a[20:40,20:40]=255
        result,diag=midpoint(a,a)
        self.assertTrue(qualify(result,a,diag)['exact_pixels'])
        self.assertTrue(qualify(result,a,diag)['sample_passed'])
        result,diag=midpoint(a,255-a)
        self.assertFalse(diag['candidate_allowed'])

    def test_creative_route(self):
        r=route({'kind':'creative','task':'Plan','records':{'canon':{'data':'locked','requires':[]}},'roots':['canon']})
        self.assertEqual(r['route'],'ai_context_required')
        with self.assertRaises(ValueError): route({'kind':'shell'})

    def test_batch(self):
        task={'kind':'creative','task':'Plan','records':{'canon':{'data':'locked','requires':[]}},'roots':['canon']}
        result=route_batch([{'id':'first','request':task}])
        self.assertEqual(result['ai_tasks'],1)
        with self.assertRaises(ValueError): route_batch([{'id':'first','request':task}]*2)

    def test_moving_midpoint(self):
        import cv2
        import numpy as np
        a=cv2.GaussianBlur(np.random.default_rng(12).integers(0,256,(128,128,3),dtype=np.uint8),(9,9),1.7)
        def move(n): return cv2.warpAffine(a,np.float32([[1,0,n],[0,1,0]]),(128,128),borderMode=cv2.BORDER_REFLECT_101)
        candidate,diag=midpoint(a,move(2))
        self.assertTrue(qualify(candidate,move(1),diag)['sample_passed'])
