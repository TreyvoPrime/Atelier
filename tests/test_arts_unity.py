import copy
import unittest
from cinematography.arts_unity import *

N=120

def fixture(mode='dolly_zoom'):
    return {'id':'study','anchor':'hero','path':[[0,[0,-4,0]],[N-1,[0,-8,0]]],
            'profile':'dramatic','optics':{'mode':mode,'start':35,'end':70},
            'focus':['hero','background'],'aim_offset':[0,0,0]}

def targets(): return {'hero':[[0,0,1.5]]*N,'background':[[0,5,1.5]]*N}

def run(s=None,t=None,**kw): return compile_shot(s or fixture(),1,N,t or targets(),16/9,**kw)

class ArtsTests(unittest.TestCase):
    def test_dolly_scale(self): self.assertLess(inspect(run(),24)['plane_scale_relative_drift'],1e-12)
    def test_dolly_lens(self): self.assertAlmostEqual(run()['rows'][-1]['lens'],70)
    def test_dolly_background(self):
        r=run()['rows']; a,b=r[0],r[-1]
        def width(q): return project([1,5,1.5],q['eye'],q['aim'],q['lens'],36,16/9)[0]-.5
        self.assertGreater(width(b),width(a))
    def test_rack(self):
        r=run()['rows']; self.assertAlmostEqual(r[0]['focus'],4); self.assertAlmostEqual(r[-1]['focus'],13)
    def test_optical_zoom(self):
        s=fixture('zoom'); s['path'][-1][1]=s['path'][0][1]; r=run(s)['rows']; self.assertAlmostEqual(r[-1]['plane_scale']/r[0]['plane_scale'],2)
    def test_tracking(self):
        t=targets(); t['hero']=[[i/24,0,1.5] for i in range(N)]; s=fixture(); s['focus']=['hero']; r=run(s,t)['rows']; self.assertAlmostEqual(r[-1]['eye'][0],119/24); self.assertTrue(all(abs(v['screen'][0]-.5)<1e-12 for v in r))
    def test_shift(self):
        s=fixture(); s['optics']['shift_x']=.15; self.assertAlmostEqual(run(s)['rows'][0]['screen'][0],.35)
    def test_smooth_endpoints(self): self.assertLess(ease(.001),1e-6); self.assertGreater(ease(.999),1-1e-6)
    def test_cache(self):
        p=run(); self.assertIs(run(previous=p),p); s=fixture(); s['profile']='urgent'; self.assertIsNot(run(s,previous=p),p)
    def test_determinism(self): self.assertEqual(run(),run())
    def test_tampered_cache(self):
        p=run(); p['rows'][0]['lens']=0; self.assertEqual(run(previous=p),run())
    def test_invalid_lens(self):
        s=fixture(); s['optics']['start']=2
        with self.assertRaises(ValueError): run(s)
    def test_missing_anchor(self):
        s=fixture(); s['anchor']='missing'
        with self.assertRaises(ValueError): run(s)
    def test_missing_frame(self):
        t=targets(); t['hero']=t['hero'][:-1]
        with self.assertRaises(ValueError): run(t=t)
    def test_behind_camera_focus(self):
        t=targets(); t['background']=[[0,-20,1.5]]*N
        with self.assertRaises(ValueError): run(t=t)
    def test_montage(self):
        a={'id':'a','seconds':2,'transition':'cut'}; b={'id':'b','seconds':2,'transition':'dissolve'}
        p=montage({'fps':24,'shots':[a,b]},[(a,1,48),(b,49,96)]); self.assertEqual(p['source_frames'],96); self.assertEqual(p['edit_frames'],88); self.assertEqual(p['shots'][1]['edit_start'],41)
    def test_montage_gap(self):
        a={'id':'a','seconds':2,'transition':'cut'}
        with self.assertRaises(ValueError): montage({'fps':24,'shots':[a]},[(a,2,49)])
    def test_ownership(self): self.assertEqual(OWNERS['lens'],'Kinetic Lens'); self.assertEqual(OWNERS['location'],'Kinetic Cinematography')

if __name__=='__main__': unittest.main()
