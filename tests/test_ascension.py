import copy
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from studio import ascension as a
from production.ascension import camera_academy, grade


def fixture():
    return {'id':'study','version':'atelier.ascension/1','fps':24,
            'assets':{'set':{'kind':'location','status':'approved','revision':'r1'},
                      'actor':{'kind':'character','status':'approved','revision':'r2'}},
            'scenes':[{'id':'room','location':'set','shots':[
                {'id':'one','frames':48,'intent':'quiet dialogue','assets':['actor'],
                 'dialogue':[{'speaker':'actor','start':5,'end':24,'text':'Hello.'}],
                 'camera':{'bounds':[[0,0,0],[.5,.4,1.7]]}},
                {'id':'two','frames':24,'intent':'hold','assets':['actor']}]}]}


class AscensionTests(unittest.TestCase):
    def test_camera(self):
        rows=a.camera_candidates([[0,0,0],[.5,.4,1.7]])
        self.assertEqual(len(rows),12)
        self.assertFalse(rows[0]['cropped'])
        self.assertEqual(rows[0]['occlusion_fraction'],0)
        blocked=a.camera_candidates([[0,0,0],[.5,.4,1.7]],obstacles=[([-.5,-10,-1],[.7,-.1,4])])
        self.assertGreater(max(x['occlusion_fraction'] for x in blocked),0)
    def test_axis_and_box(self):
        self.assertTrue(a.segment_hits([0,0,0],[2,0,0],[[1,-1,-1],[1.5,1,1]]))
        self.assertFalse(a.segment_hits([0,0,0],[2,0,0],[[1,1,1],[2,2,2]]))
        rows=a.camera_candidates([[0,0,0],[1,1,1]],axis=[[0,0,0],[1,0,0]])
        self.assertTrue(all(r['axis_side']==-1 for r in rows))
    def test_visual(self):
        with tempfile.TemporaryDirectory() as d:
            x,y=Path(d)/'x.png',Path(d)/'y.png'
            Image.new('RGB',(20,20),'black').save(x); Image.new('RGB',(20,20),'white').save(y)
            m,n=a.visual_metrics(x),a.visual_metrics(y)
            self.assertEqual(m['shadow_fraction'],1); self.assertEqual(n['highlight_fraction'],1)
            self.assertAlmostEqual(a.compare_visual(m,n)['histogram_distance'],1)
            self.assertTrue(a.frame_sequence([x,x,y])[0]['near_repeat'])
    def test_compile(self):
        s=fixture(); p=a.compile_production(s)
        self.assertEqual(p,a.compile_production(s)); self.assertEqual(p['frames'],72)
        self.assertEqual(p['audio_plan']['samples'],144000)
        self.assertEqual(p['audio_cues'][0]['global_start'],5)
        self.assertEqual(len(p['camera_plans']['room--one']),12)
        self.assertEqual(set(a.ready_jobs(p,{})),{'asset:set','asset:actor'})
        s['scenes'][0]['shots'][0]['intent']='different'
        q=a.compile_production(s)
        self.assertNotEqual(p['jobs']['room--one:final']['key'],q['jobs']['room--one:final']['key'])
        self.assertEqual(p['jobs']['room--two:final']['key'],q['jobs']['room--two:final']['key'])
    def test_blockers(self):
        s=fixture(); s['assets']['actor']['status']='draft'; p=a.compile_production(s)
        receipts={k:{'key':j['key'],'status':'approved','evidence':'fixture'} for k,j in p['jobs'].items()}
        self.assertNotIn('assemble',a.ready_jobs(p,receipts))
        self.assertIn('asset:actor',p['blockers'])
        self.assertNotIn('asset:actor',a.ready_jobs(p,{}))
    def test_bad_dialogue(self):
        s=fixture(); s['scenes'][0]['shots'][0]['dialogue'][0]['end']=99
        with self.assertRaises(ValueError): a.compile_production(s)
    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            r={'production':'study','category':'camera','status':'experimental','operator':'creator','provenance':'fixture','evidence':'sample'}
            k=a.remember(d,r); self.assertEqual(k,a.remember(d,r)); self.assertEqual(a.recall(d,'study','camera'),[])
            r['status']='approved'; a.remember(d,r)
            self.assertEqual(len(a.recall(d,'study','camera')),1)
            self.assertEqual(len(a.recall(d,'study','camera','experimental')),1)
    def test_academy(self):
        g=camera_academy(); rows=[]
        for name in ('wide-set','portrait'):
            ids=list(g[name]['candidates']); self.assertGreaterEqual(len(ids),4)
            rows.extend({'group':name,'winner':ids[0],'loser':i} for i in ids[1:4])
        model=a.fit_preferences(g,rows); self.assertEqual(model['training_labels'],6)
        p=a.freeze_predictions(g,model); self.assertEqual(set(p['scores']),{'new-subject'})
        ids=list(g['new-subject']['candidates'])
        self.assertEqual(grade(g,p,[{'group':'new-subject','winner':ids[0],'loser':ids[1]}])['total'],1)
        with self.assertRaises(ValueError): a.fit_preferences(g,rows[:2])
        # Held-out labels cannot influence model training.
        self.assertEqual(model,a.fit_preferences(g,rows+[{'group':'new-subject','winner':ids[0],'loser':ids[1]}]))
    def test_world_effect_rig(self):
        s={'npc':[{'start':1,'end':10,'activity':'idle'}]}
        self.assertEqual(a.world_state(s,4),a.world_state(s,4))
        self.assertEqual(a.world_state(s,4)['actors']['npc']['activity'],'idle')
        e=a.effect_envelope(1,21,4,4); self.assertEqual(e[0]['intensity'],0); self.assertEqual(e[10]['intensity'],1)
        self.assertFalse(a.rig_qualification({'bones':['a']},{'bones':{'foot':'b'}})['ready_for_binding_review'])
    def test_audio_budget(self):
        p=a.compile_production(fixture()); self.assertFalse(a.render_budget(p,seconds_per_frame=1,bytes_per_frame=100,free_bytes=5)['disk_ok'])
        with self.assertRaises(ValueError): a.audio_cues(p['audio_cues'],72,silence=[(1,8)])

if __name__=='__main__': unittest.main()
