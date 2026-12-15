import unittest
from math import sin,cos
from studio.accelerator_v7 import meadow_grid,decide


class MeadowTests(unittest.TestCase):
    def test_reference(self):
        for rural in (True,False):
            for seed in (423,1,999):
                spec={'curve':2.6,'seed':seed}; n=84; span=340.; off=float(seed%97)*.37
                v,f=meadow_grid(spec,rural,n,span)
                expected=[]
                for iy in range(n+1):
                    y=-span*.5+(iy/n)*span; rc=2.6*sin(y/13)
                    for ix in range(n+1):
                        x=-span*.5+(ix/n)*span; dx=max(0.,abs(x-rc)-(18.+(0. if rural else 8.)))
                        t=min(1.,dx/26.); t=t*t*(3.-2.*t)
                        h=3.2*sin(x*.032+off)*cos(y*.028-off)+5.5*(.5+.5*sin(x*.017-y*.015+off))+1.6*sin(x*.075+y*.065)
                        expected.append((x,y,h*t if dx>0. else -.025))
                self.assertEqual(v,expected); self.assertEqual(len(f),7056); self.assertEqual(f[0],(0,1,86,85)); self.assertEqual(f[-1],(7138,7139,7224,7223))
    def test_resolution(self):
        with self.assertRaises(ValueError): meadow_grid({'curve':2},True,0)
    def test_center(self):
        v,_=meadow_grid({'curve':2.6},True); self.assertEqual(v[42*85+42],(0.,0.,-.025))


class GateTests(unittest.TestCase):
    def trial(self,a=4.,b=1.,p=None):
        return {'still_seconds':a,'batch_seconds':b,'still_pixels':['a','b'],'batch_pixels':p if p is not None else ['a','b']}
    def test_gain(self): self.assertTrue(decide([self.trial(),self.trial()],100)['eligible'])
    def test_small_job(self): self.assertFalse(decide([self.trial(),self.trial()],3)['eligible'])
    def test_mismatch(self): self.assertFalse(decide([self.trial(),self.trial(p=['a','c'])],100)['exact_sample_pixels'])
    def test_slower(self): self.assertFalse(decide([self.trial(b=5),self.trial(b=5)],100)['eligible'])
    def test_invalid(self):
        with self.assertRaises(ValueError): decide([self.trial(a=0),self.trial()],100)
    def test_nondeterministic_reference(self):
        t=self.trial(); t['still_pixels']=['c','d']; t['batch_pixels']=['c','d']; self.assertFalse(decide([self.trial(),t],100)['eligible'])


if __name__=='__main__': unittest.main()
