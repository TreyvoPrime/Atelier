import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from studio.accelerator_v3 import Cache,digest,frame_key,layout,missing_frames,run_job,compare


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.cache=Cache(self.tmp.name); self.job=digest({'stage':'a','hardware':'a'})
        self.shots=layout({'fps':24,'shots':[{'id':'a','seconds':.125},{'id':'b','seconds':.125}]})
        self.renders=[]; self.encodes=[]; self.advanced=[]
    def render(self,name,f,p):
        self.renders.append(f); Image.new('RGB',(32,24),(f,20,30)).save(p)
    def encode(self,paths,p,fps):
        self.encodes.append(len(paths)); p.write_bytes(b''.join(x.read_bytes() for x in paths))
    def verify(self,p,count,fps,size): return {'count':count,'size':list(size)}
    def run_frames(self,budget=6,render=None,job=None):
        return run_job(self.cache,job or self.job,self.shots,fps=24,size=(32,24),encoder='test',
                       max_renders=budget,render=render or self.render,encode=self.encode,verify_clip=self.verify,
                       advance=lambda name,f:self.advanced.append(f))
    def test_cold_and_warm(self):
        a=self.run_frames(); b=self.run_frames(0)
        self.assertEqual((a['render_calls'],a['encode_calls']),(6,2))
        self.assertEqual((b['render_calls'],b['encode_calls']),(0,0))
        self.assertEqual(b['frame_cache_hits'],6); self.assertEqual(self.advanced,list(range(1,7))*2)
        self.assertTrue(compare(a,b)['exact_pixels'])
    def test_budget_before_render(self):
        with self.assertRaises(ValueError): self.run_frames(5)
        self.assertEqual(self.renders,[])
    def test_resume(self):
        def fail(n,f,p):
            if f==4: raise RuntimeError('interrupted')
            self.render(n,f,p)
        with self.assertRaises(RuntimeError): self.run_frames(render=fail)
        self.assertEqual(missing_frames(self.cache,self.job,self.shots),3)
        b=self.run_frames(3); self.assertEqual((b['render_calls'],b['encode_calls']),(3,1))
    def test_new_stage(self):
        a=self.run_frames(); b=self.run_frames(job=digest({'stage':'b','hardware':'a'}))
        self.assertEqual(b['render_calls'],6); self.assertEqual(b['encode_calls'],0)
        self.assertTrue(compare(a,b)['exact_pixels'])
    def test_corruption(self):
        self.run_frames(); p=self.cache.folder(frame_key(self.job,'a',1))/'frame.png'; p.write_bytes(b'bad')
        with self.assertRaises(ValueError): self.run_frames()
    def test_failed_artifact(self):
        def bad(n,f,p): Image.new('RGB',(1,1)).save(p)
        with self.assertRaises(ValueError): self.run_frames(render=bad)
        self.assertEqual(missing_frames(self.cache,self.job,self.shots),6)
    def test_lock(self):
        with self.cache.lock(self.job):
            with self.assertRaises(RuntimeError): self.run_frames()
    def test_comparison(self):
        a=self.run_frames(); b=json.loads(json.dumps(a)); b['shots'][1]['frames'][1]['pixels']='changed'
        self.assertEqual(compare(a,b)['mismatches'],[{'shot':'b','frame':5}])
    def test_layout(self):
        with self.assertRaises(ValueError): layout({'fps':24,'shots':[{'id':'a','seconds':0}]})
        self.assertEqual(self.shots,[('a',1,3),('b',4,3)])


if __name__=='__main__': unittest.main()
