import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from studio.ascension_runtime import receipt, verified_receipts, workload, automate_stems


class RuntimeTests(unittest.TestCase):
    def test_receipt_hash(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'proof.txt';p.write_text('review')
            task={'stage':'review','key':'k'}
            with self.assertRaises(ValueError):receipt(task,p)
            r=receipt(task,p,approved_by='creator')
            plan={'tasks':{'a':task}}
            self.assertEqual(verified_receipts(plan,{'a':r}),{'a':r})
            p.write_text('changed')
            self.assertEqual(verified_receipts(plan,{'a':r}),{})
    def test_workload(self):
        with TemporaryDirectory() as d:
            r=workload(100,measured_seconds_per_frame=5,measured_bytes_per_frame=20,destination=d,max_minutes=2,reserve_bytes=0)
            self.assertIn('time_limit',r['blockers'])
            self.assertFalse(r['allowed'])
    def test_pcm(self):
        sr=8000;fps=20;frames=20
        stems={k:np.full((sr,2),.1,dtype=np.float32) for k in ('dialogue','music','ambience','sfx')}
        processed,master,report=automate_stems(stems,frames,fps,sr,[{'kind':'dialogue','start':4,'end':10},{'kind':'silence','start':15,'end':16}])
        self.assertTrue(np.allclose(processed['music'][1600],.1*10**(-10/20)))
        self.assertTrue(np.all(master[5600:6400]==0))
        self.assertFalse(report['clipped'])
        self.assertTrue(np.allclose(stems['music'],.1))

class PipelineTests(unittest.TestCase):
    def test_script(self):
        from production.ascension_screenplay import parse_screenplay
        p=parse_screenplay('# SHOW\n\n## Scene 1 - City\n\n**EXT. CITY - DAY**\n\n**The sun rises.**\n\n**NARRATOR:**\n\n**Welcome.**\n\n## Scene 2 - Forest\n\n**A petal falls.**\n\n**TITLE REVEAL:**\n\n# SHOW')
        self.assertEqual(len(p['scenes']),2)
        self.assertEqual(p['scenes'][0]['beats'][-1]['text'],'Welcome.')
        self.assertEqual(p['scenes'][0]['beats'][-1]['speaker'],'NARRATOR')
        self.assertEqual(p['timing_status'],'unassigned')
        self.assertEqual(p['scenes'][1]['beats'][-1],{'kind':'heading','text':'SHOW','id':'scene-02-beat-003'})
    def test_academy_lifecycle(self):
        from studio.ascension_camera import candidates
        from production.ascension_academy import create, choose, freeze, grade
        c=candidates([[-.2,-.2,0],[.2,.2,1.7]])
        with TemporaryDirectory() as d:
            root=Path(d)/'exam'
            groups=create(root,[{'id':g,'split':s,'candidates':c} for g,s in [('a','train'),('b','train'),('c','holdout')]])
            ids=list(groups['a']['candidates'])
            with self.assertRaises(ValueError):choose(root,'c',ids[0],ids[1],'test','fixture')
            for i in range(5):choose(root,'a' if i<3 else 'b',ids[0],ids[i+1],'test','fixture')
            freeze(root)
            with self.assertRaises(ValueError):freeze(root)
            choose(root,'c',ids[0],ids[1],'test','fixture')
            self.assertEqual(grade(root)['comparisons'],1)
