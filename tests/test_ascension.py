import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from studio.ascension_camera import candidates, image_metrics, compare_style
from production.ascension import compile_plan, ready, record_memory, recall


def fixture():
    return {'fps':24,'aspect':16/9,'assets':{'actor':{'revision':'fixture'}},'shots':[{'id':'s1','frames':96,'assets':['actor'],'subject_box':[[-.2,-.2,0],[.2,.2,1.7]],'dialogue':[{'speaker':'actor','text':'Hello','start':2,'end':20}]}]}


class AscensionTests(unittest.TestCase):
    def test_camera(self):
        c=candidates([[-.2,-.2,0],[.2,.2,1.7]])
        self.assertEqual(len(c),15)
        self.assertTrue(c[0]['eligible'])
        c=candidates([[-.2,-.2,0],[.2,.2,1.7]],obstacles=[[[-100,-100,-100],[100,100,100]]])
        self.assertFalse(any(x['eligible'] for x in c))
    def test_thirds(self):
        c=candidates([[-.2,-.2,0],[.2,.2,1.7]],composition='left-third')
        self.assertTrue(c[0]['eligible'])
        self.assertLess(abs(c[0]['metrics']['screen_center_x']-1/3),.05)
    def test_compiler(self):
        s=fixture();p=compile_plan(s)
        self.assertEqual(p,compile_plan(s))
        self.assertEqual(p['frames'],96)
        self.assertEqual(len(p['tasks']),10)
        s['shots'][0]['assets'].append('unknown')
        with self.assertRaises(ValueError):compile_plan(s)
    def test_ready(self):
        p=compile_plan(fixture());e={}
        self.assertEqual(ready(p,e),['s1:assets'])
        for k,t in p['tasks'].items():
            if t['stage'] not in ('review','final'):
                e[k]={'key':t['key'],'status':'complete','artifact':'fixture'}
        self.assertEqual(ready(p,e),['s1:review'])
        e['s1:review']={'key':p['tasks']['s1:review']['key'],'status':'approved','artifact':'review','approved_by':'creator'}
        self.assertEqual(ready(p,e),['s1:final'])
        e['s1:assets']['key']='stale'
        self.assertEqual(ready(p,e),['s1:assets'])
    def test_memory(self):
        with TemporaryDirectory() as d:
            r={'category':'camera','status':'experimental','source':'fixture'}
            record_memory(d,r)
            self.assertEqual(recall(d,'camera'),[])
            with self.assertRaises(ValueError):record_memory(d,{**r,'status':'approved'})
            a={**r,'status':'approved','evidence':'review','approved_by':'creator'}
            record_memory(d,a)
            self.assertEqual(recall(d,'camera'),[a])
    def test_image(self):
        from PIL import Image
        with TemporaryDirectory() as d:
            p=Path(d)/'black.png';Image.new('RGB',(32,32)).save(p)
            m=image_metrics(p)
            self.assertEqual(m['shadow_clip'],1)
            self.assertIn('low_contrast',m['review_flags'])
            self.assertFalse(compare_style(m,m,{'mean_rgb':.01})['mean_rgb']['outside'])

class SupportTests(unittest.TestCase):
    def test_world(self):
        from studio.ascension_support import world_cues, world_at
        spec={'seed':7,'wind':[.2,0,0],'actors':[{'id':'a','events':[{'start':2,'end':9,'action':'arrange'}]},{'id':'b','events':[]}]}
        w=world_cues(spec,24,24)
        self.assertEqual(world_at(w,5)['actors']['a']['action'],'arrange')
        spec['actors'].reverse()
        self.assertEqual(w,world_cues(spec,24,24))
    def test_effects_audio(self):
        from studio.ascension_support import effect_envelope, petal_track, audio_envelopes
        e=effect_envelope(1,20,4,4,.5)
        self.assertEqual((e[0]['intensity'],e[-1]['intensity']), (0,0))
        p=petal_track((0,0,1),0,(.1,0),60,24)
        self.assertEqual(p[-1]['location'][2],0)
        a=audio_envelopes(24,[{'kind':'dialogue','start':4,'end':10},{'kind':'silence','start':18,'end':20}])
        self.assertLess(a[5]['music'],1)
        self.assertEqual(a[18]['sfx'],0)
    def test_camera_learning(self):
        from studio.ascension_support import camera_experiments, fit_camera, predict_camera
        c=candidates([[-.2,-.2,0],[.2,.2,1.7]])
        groups=camera_experiments([{'id':g,'split':s,'candidates':c} for g,s in [('a','train'),('b','train'),('c','holdout')]])
        ids=list(groups['a']['candidates'])
        labels=[{'group':'a' if i<3 else 'b','winner':ids[0],'loser':ids[i+1],'reviewer':'synthetic test'} for i in range(5)]
        with self.assertRaises(ValueError):fit_camera(groups,labels[:4])
        m=fit_camera(groups,labels)
        self.assertEqual(set(predict_camera(groups,m)['scores']),{'c'})
        self.assertEqual(m,fit_camera(groups,labels+[{'group':'c','winner':ids[1],'loser':ids[0],'reviewer':'test'}]))
