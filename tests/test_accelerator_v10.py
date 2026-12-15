import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from studio.accelerator_v10 import VERSION, compile_directive, digest, artifact_manifest, verified_reuse, summarize

class FrugalTests(unittest.TestCase):
    def setUp(self):
        self.plan={'fps':24,'shots':[{'id':'a','seconds':2,'lens':35},{'id':'b','seconds':3,'lens':50}], 'world':{'seed':423},'assets':['pinned']}
        self.d={'version':VERSION,'objective':'Refine scene','expected_plan':digest(self.plan),'quality':'preserve','asset_regeneration':False,'operations':[{'op':'camera.lens','target':'a','before':35,'after':45}], 'max_panels':2,'max_frames':120}
    def compile(self): return compile_directive(self.plan,self.d)
    def test_camera(self):
        old=copy.deepcopy(self.plan); r=self.compile(); self.assertEqual(r['draft']['shots'][0]['lens'],45); self.assertEqual(self.plan,old); self.assertEqual(r['draft']['world'],old['world']); self.assertEqual(r['affected_shots'],['a'])
    def test_batch_native(self):
        self.d['operations'] += [{'op':'light.energy','target':'Sun','before':2.0,'after':2.5},{'op':'material.roughness','target':'Wall','before':.5,'after':.7}]
        r=self.compile(); self.assertEqual(r['affected_shots'],['a','b']); self.assertEqual(len(r['draft']['frugal_native_revisions'][0]['operations']),2); self.assertEqual(r['draft']['assets'],self.plan['assets'])
    def test_unsupported_atomic(self):
        self.d['operations'].append({'op':'object.place','target':'tree','before':0,'after':1}); r=self.compile(); self.assertEqual(r['route'],'operator_required'); self.assertNotIn('draft',r); self.assertEqual(r['native_operations'],0)
    def test_stale(self):
        self.plan['shots'][0]['lens']=40
        with self.assertRaises(ValueError): self.compile()
    def test_duplicate(self):
        self.d['operations']*=2
        with self.assertRaises(ValueError): self.compile()
    def test_wrong_before(self):
        self.d['operations'][0]['before']=36
        with self.assertRaises(ValueError): self.compile()
    def test_quality(self):
        self.d['quality']='draft'
        with self.assertRaises(ValueError): self.compile()
    def test_regeneration(self):
        self.d['asset_regeneration']=True
        with self.assertRaises(ValueError): self.compile()
    def test_budget(self):
        self.d['max_panels']=1
        with self.assertRaises(ValueError): self.compile()
    def test_nonfinite(self):
        self.d['operations'][0]['after']=float('nan')
        with self.assertRaises(ValueError): self.compile()
    def test_reuse(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'stage.blend').write_bytes(b'fixture'); identity={'stage':'source','recipe':self.d}
            receipt={'identity':identity,'key':digest(identity),'files':artifact_manifest(p),'state':'artist_review_required','delivery_approved':False}
            (p/'frugal-receipt.json').write_text(json.dumps(receipt)); self.assertEqual(verified_reuse(p,identity)['new_native_runs'],0)
            with self.assertRaises(ValueError): verified_reuse(p,{'stage':'other'})
            (p/'stage.blend').write_bytes(b'changed')
            with self.assertRaises(ValueError): verified_reuse(p,identity)
    def test_incomplete(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError): verified_reuse(tmp,{})
    def test_blocked_reuse(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'stage.blend').write_bytes(b'fixture'); (p/'frugal-receipt.json').write_text(json.dumps({'identity':{},'key':digest({}),'files':artifact_manifest(p),'state':'technical_review_blocked','delivery_approved':False}))
            with self.assertRaises(ValueError): verified_reuse(p,{})
    def test_summary(self):
        r=summarize(self.compile(),['textures','textures'],.5,'candidate'); self.assertEqual(r['blockers'],['textures']); self.assertFalse(r['delivery_approved'])


class RunnerTests(unittest.TestCase):
    def test_repeated_request_native_once(self):
        from unittest.mock import patch
        from production import accelerator_v10 as runner
        with TemporaryDirectory() as tmp:
            p=Path(tmp); source=p/'source'; source.mkdir(); cache=p/'cache'
            identity={'stage':'fixture'}; approval=digest(identity)
            prepared={'route':'native_candidate','identity':identity,'approval_digest':approval,'compiled':{'affected_shots':['a'],'review_panels':1,'operations':[{}]}}
            def fake_native(folder,out,prepared,dependencies):
                (out/'stage.blend').write_bytes(b'fixture'); return [],{}
            with patch.object(runner,'prepare',return_value=prepared),patch.object(runner,'native',side_effect=fake_native) as native:
                for i in range(5):
                    result=runner.run(source,{},'fixture',[],approval,cache)
                    self.assertEqual(result['new_native_runs'],1 if i==0 else 0)
                self.assertEqual(native.call_count,1)
    def test_failure_no_retry(self):
        from unittest.mock import patch
        from production import accelerator_v10 as runner
        with TemporaryDirectory() as tmp:
            p=Path(tmp); source=p/'source'; source.mkdir(); cache=p/'cache'; identity={'stage':'fixture'}; approval=digest(identity)
            prepared={'route':'native_candidate','identity':identity,'approval_digest':approval,'compiled':{}}
            with patch.object(runner,'prepare',return_value=prepared),patch.object(runner,'native',side_effect=RuntimeError('fixture failure')) as native:
                with self.assertRaises(RuntimeError): runner.run(source,{},'fixture',[],approval,cache)
                self.assertTrue((cache/approval/'failure.json').is_file())
                with self.assertRaises(ValueError): runner.run(source,{},'fixture',[],approval,cache)
                self.assertEqual(native.call_count,1)
    def test_unapproved_no_native(self):
        from unittest.mock import patch
        from production import accelerator_v10 as runner
        with TemporaryDirectory() as tmp:
            p=Path(tmp); source=p/'source'; source.mkdir(); cache=p/'cache'; prepared={'route':'native_candidate','approval_digest':'correct'}
            with patch.object(runner,'prepare',return_value=prepared),patch.object(runner,'native') as native:
                with self.assertRaises(ValueError): runner.run(source,{},'fixture',[],'wrong',cache)
                native.assert_not_called(); self.assertFalse(cache.exists())

if __name__=='__main__': unittest.main()
