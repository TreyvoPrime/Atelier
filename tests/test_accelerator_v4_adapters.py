import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PIL import Image
from studio.accelerator_v3 import Cache, digest, frame_key, layout, run_job
from studio.accelerator_v4_replay import replay_artifacts
from production.accelerator_v4 import asset_contract, broadphase, project


class ReplayTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(); self.addCleanup(t.cleanup); self.cache=Cache(t.name)
        self.identity={'plan':{'fps':24,'shots':[{'id':'a','seconds':.125},{'id':'b','seconds':.125}]},'stage':'fixture'}
        self.job=digest(self.identity); self.encoder={'version':'fixture'}; self.checks=[]
        def render(name,f,p): Image.new('RGB',(16,16),(f*10,30,60)).save(p)
        def encode(paths,p,fps): p.write_bytes(b''.join(x.read_bytes() for x in paths))
        report=run_job(self.cache,self.job,layout(self.identity['plan']),fps=24,size=(16,16),encoder=self.encoder,max_renders=6,render=render,encode=encode,verify_clip=lambda p,c,f,s:{'count':c})
        self.report={**report,'identity':self.identity,'state':'full_quality_review_candidate'}
    def replay(self,report=None,encoder=None):
        return replay_artifacts(self.cache,report or self.report,encoder or self.encoder,lambda i:self.checks.append(i))
    def test_replay(self):
        r=self.replay(); self.assertEqual((r['render_calls'],r['encode_calls'],r['stage_loads'],r['frame_cache_hits']),(0,0,0,6)); self.assertEqual(len(self.checks),2)
        self.assertEqual([s['clip_sha256'] for s in r['shots']],[s['clip_sha256'] for s in self.report['shots']])
    def test_bad_frame(self):
        p=self.cache.folder(frame_key(self.job,'a',1))/'frame.png'; p.write_bytes(b'bad')
        with self.assertRaises(ValueError): self.replay()
    def test_bad_clip(self):
        p=Path(self.report['shots'][0]['clip']); p.write_bytes(b'bad')
        with self.assertRaises(ValueError): self.replay()
    def test_encoder_and_timeline(self):
        with self.assertRaises(ValueError): self.replay(encoder={'version':'different'})
        r=copy.deepcopy(self.report); r['shots'][0]['start']=2
        with self.assertRaises(ValueError): self.replay(r)
    def test_invalidated(self):
        (self.cache.root/(self.job+'.invalid')).touch()
        with self.assertRaises(ValueError): self.replay()


class AdapterTests(unittest.TestCase):
    def test_asset_contract(self):
        r=dict(id='a',kind='creature',revision='1',sha256='a'*64,source='local',author='creator',license='declared')
        out=asset_contract([r,dict(r,id='b',license='different')]); self.assertEqual(out['unique_declared_blobs'],1); self.assertEqual(len(out['identities']),2)
        with self.assertRaises(ValueError): asset_contract([r,r])
    def test_project(self):
        self.assertEqual(project({'a':[1,2]},['a',1]),2)
        with self.assertRaises(ValueError): project({'a':[1]},['a',2])
    def test_broadphase(self):
        result=broadphase({'a':[[0,0,0],[1,1,1]],'b':[[.5,.5,.5],[2,2,2]],'c':[[3,3,3],[4,4,4]]})
        self.assertEqual(result['pairs'],[('a','b')])


if __name__=='__main__': unittest.main()
