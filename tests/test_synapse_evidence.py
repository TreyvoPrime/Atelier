import tempfile
import unittest
from pathlib import Path
from PIL import Image
from studio.core_state import WorldLedger,digest
from studio.ascension import write_new
from studio import synapse as s, synapse_evidence as e
from production.synapse import fixture


class EvidenceTests(unittest.TestCase):
    def test_pinned_world_projection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'world.sqlite'; w=WorldLedger(p)
            state=w.commit(0,0,[{'op':'create','entity':'actor','kind':'character','asset_revision':'r1'}],operator='fixture',evidence='fixture')
            w.close(); base=fixture(); base['world_revision']=state['hash']
            bound=e.bind_world(base,p,{'shot-00':['actor']})
            c=s.capsule(s.graph(bound),'job:shot-00:camera')
            self.assertIn('input:world:shot-00:actor',c['records'])
            self.assertNotIn('world:shot-00:actor',base['inputs'])
            with self.assertRaises(ValueError): e.bind_world(fixture(),p,{'shot-00':['actor']})

    def observation(self,folder,revision,world,color,frame=1):
        folder.mkdir(); im=folder/'beauty.png'; Image.new('RGB',(16,16),color).save(im)
        write_new(folder/'observation.json',{'version':'atelier.observation/1','revision':revision,'world_revision':world,'shot':'shot-00','frame':frame,'stage_sha256':'fixture','bindings':{'a':{'object':'Fixture','asset_revision':'r1'}},'camera':{'object':'Camera'},'render_settings':{'engine':'fixture'},'beauty_sha256':e.file_hash(im)})

    def test_review_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); base=fixture(); alt=s.alternative(base,{'shot-00.scale':'medium'},expected=digest(base))
            self.observation(p/'a',alt['baseline'],base['world_revision'],'black')
            self.observation(p/'b',alt['candidate'],base['world_revision'],'white')
            r=e.record_review(p/'reviews',base,alt,p/'a',p/'b',operator='TEST FIXTURE',choice='candidate',note='synthetic unit test',group='g',split='train')
            self.assertEqual(r['record']['status'],'preference_recorded_not_production_approval')
            groups,labels=e.preference_data(p/'reviews'); self.assertEqual(len(labels),1)
            self.assertEqual(len(groups['g']['candidates']),2)
            with self.assertRaises(ValueError): e.learn(p/'reviews')
            Image.new('RGB',(16,16),'red').save(p/'b'/'beauty.png')
            with self.assertRaises(ValueError): e.compare_observations(p/'a',p/'b')

    def test_unmatched_frames(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.observation(p/'a','r1','world','black'); self.observation(p/'b','r2','world','white',2)
            with self.assertRaises(ValueError): e.compare_observations(p/'a',p/'b')

    def test_comparison_workspace(self):
        from production.synapse_review import comparison_workspace
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); self.observation(p/'a','r1','world','black'); self.observation(p/'b','r2','world','white')
            result=comparison_workspace(p/'a',p/'b',p/'review.html')
            self.assertEqual(result['delta']['histogram_distance'],1)
            self.assertIn('data:image/png;base64,',(p/'review.html').read_text(encoding='utf-8'))
