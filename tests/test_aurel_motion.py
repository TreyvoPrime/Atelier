import unittest
from studio.aurel_motion import head_light,expression_plan,exposure_schedule,deflicker

class MotionTests(unittest.TestCase):
    def test_head_axes(self):
        f,r=(0,1,0),(1,0,0)
        self.assertEqual(head_light((1,0,0),f,r),(90,.5,1))
        self.assertEqual(head_light((-1,0,0),f,r),(-90,.5,0))
        self.assertEqual(head_light((0,1,0),f,r),(0,0,.5))
        with self.assertRaises(ValueError): head_light((0,1,0),f,f)
    def test_expression(self):
        cues=[dict(shape=k,start=1,peak=4,end=7,weight=1) for k in ('a','b')]
        p=expression_plan(1,7,cues,[['a','b']],[dict(a='a',b='b',shape='fix',gain=1)],3)
        self.assertEqual(p[4],{'a':.5,'b':.5,'fix':.25}); self.assertEqual(p[5],p[4]); self.assertEqual(p[7]['a'],0)
        with self.assertRaises(ValueError): expression_plan(1,7,cues,[['a','missing']])
    def test_exposures(self):
        self.assertEqual(exposure_schedule(1,7,3,[3]),{1:1,2:1,3:3,4:4,5:4,6:4,7:7})
        with self.assertRaises(ValueError): exposure_schedule(1,7,4)
    def test_deflicker(self):
        import numpy as np
        a=np.full((3,3,3),100,dtype=np.uint8); b=a.copy(); b[0,0]=110; b[1,1]=110; b[2,2]=200
        mask=np.ones((3,3),dtype=bool); mask[1,1]=False
        out,r=deflicker(a,b,a,mask)
        self.assertEqual(r['changed_pixels'],1); self.assertTrue((out[0,0]==100).all()); self.assertTrue((out[1,1]==110).all()); self.assertTrue((out[2,2]==200).all())
    def test_motion_rejection(self):
        import numpy as np
        a=np.zeros((2,2,3),dtype=np.uint8); b=a+10; c=a+25
        out,r=deflicker(a,b,c,np.ones((2,2),dtype=bool))
        self.assertEqual(r['changed_pixels'],0); self.assertTrue((out==b).all())
