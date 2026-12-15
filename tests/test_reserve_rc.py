import tempfile
from pathlib import Path
import unittest
from studio.reserve_rc import canopy_geometry, captions, compile_scene, file_hash, timeline, visibility


class ReserveRC(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)
        p=self.root/'assets.blend'; p.write_bytes(b'fixture')
        def a(id,kind): return dict(id=id,kind=kind,path=p.name,sha256=file_hash(p),collection=id,author='test',source='fixture',license='test',revision='1',species='fox',action='idle')
        self.spec=dict(fps=30,shots=[dict(id='a',world='lake',frames=30),dict(id='b',world='forest',frames=60),dict(id='c',world='lake',frames=30)],library=[a('lake','world'),a('forest','world'),a('fox','crowd')],instances=[dict(id='l',asset='lake',world='lake',position=[0,0,0]),dict(id='f',asset='forest',world='forest',position=[0,0,0]),dict(id='x',asset='fox',world='lake',position=[1,0,0],footprint_radius=.4)])
    def test_canopy(self):
        v,f=canopy_geometry(.02)
        self.assertEqual(len(f),624); self.assertTrue(all(0<=p[2]<=1 for p in v))
        self.assertTrue(all(0<=i<len(v) for face in f for i in face))
    def test_timeline(self):
        self.assertEqual(timeline(self.spec)['c'],dict(start=91,end=120,world='lake'))
    def test_shared(self):
        p=compile_scene(self.spec,self.root); self.assertEqual(p['unique_files'],1); self.assertEqual(p['crowd_instances'],1)
    def test_overlap(self):
        self.spec['instances'].append(dict(self.spec['instances'][-1],id='y'))
        with self.assertRaises(ValueError): compile_scene(self.spec,self.root)
    def test_world(self):
        self.spec['instances'].pop(0)
        with self.assertRaises(ValueError): compile_scene(self.spec,self.root)
    def test_hash(self):
        (self.root/'assets.blend').write_bytes(b'changed')
        with self.assertRaises(ValueError): compile_scene(self.spec,self.root)
    def test_visibility(self):
        self.assertEqual(visibility(timeline(self.spec),['a','c']),[(1,False),(31,True),(91,False)])
    def test_captions(self):
        srt,ass=captions(self.spec,[dict(shot='a',track='dialogue',start=1,end=31,text='Hello'),dict(shot='a',track='intro',start=1,end=20,text='FOX')])
        self.assertIn('00:00:00,000 --> 00:00:01,000',srt); self.assertIn('0:00:01.00,Dialogue',ass); self.assertIn('Intro',ass); self.assertNotIn('FOX',srt)
    def test_caption_overlap(self):
        c=dict(shot='a',track='dialogue',start=1,end=20,text='Hello')
        with self.assertRaises(ValueError): captions(self.spec,[c,dict(c,start=15,end=30)])
    def test_caption_boundary_and_escape(self):
        c=dict(shot='a',track='dialogue',start=1,end=31,text='Hello')
        for change in (dict(end=32),dict(text='{bad}'),dict(text='x'*50)):
            with self.assertRaises(ValueError): captions(self.spec,[dict(c,**change)])


if __name__=='__main__': unittest.main()
