import tempfile
from pathlib import Path
import unittest
from studio.production_format import check_mode, validate_format, check_panels
from studio.reserve_intake import sha, verify
from PIL import Image


class ReserveIntake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = {'format':'vertical-30','fps':30,'shots':[{'id':'one','asset_ids':['lake','rue','line'],'dialogue':'Example'}],
                     'audio':[{'shot':'one','file':'line.wav','asset_id':'line'}]}
        assets=[]
        for key,kind,suffix in [('lake','environment','.glb'),('rue','character','.glb'),('line','dialogue','.wav')]:
            p=self.root/(key+suffix); p.write_bytes(key.encode())
            a=dict(id=key,kind=kind,path=p.name,sha256=sha(p),author='test',source='fixture',license='test',revision='1')
            if kind=='dialogue': a.update(speaker='Rue',voice_profile='test voice')
            assets.append(a)
        self.manifest={'version':'atelier.reserve-intake/1','assets':assets}
    def test_valid(self):
        self.assertEqual(verify(self.root,self.manifest,self.plan)['asset_count'],3)
    def test_changed_asset(self):
        (self.root/'rue.glb').write_bytes(b'changed')
        with self.assertRaises(ValueError): verify(self.root,self.manifest,self.plan)
    def test_missing_dialogue(self):
        self.plan['audio']=[]
        with self.assertRaises(ValueError): verify(self.root,self.manifest,self.plan)
    def test_wrong_cue(self):
        self.plan['audio'][0]['asset_id']='rue'
        with self.assertRaises(ValueError): verify(self.root,self.manifest,self.plan)
    def test_missing_rights(self):
        del self.manifest['assets'][0]['license']
        with self.assertRaises(ValueError): verify(self.root,self.manifest,self.plan)
    def test_format(self):
        validate_format(self.plan); check_mode(self.plan,'vertical-1080p'); check_mode({'fps':24},'1080p')
        for p,m in [(self.plan,'1080p'),({'fps':24},'vertical-1080p'),({'fps':30},'1080p'),({'fps':24,'format':'vertical-30'},'vertical-1080p')]:
            with self.assertRaises(ValueError): check_mode(p,m)
    def test_panels(self):
        p=self.root/'one.png'; Image.new('RGB',(90,160)).save(p)
        check_panels(self.root,self.plan,'vertical-1080p')
        Image.new('RGB',(160,90)).save(p)
        with self.assertRaises(ValueError): check_panels(self.root,self.plan,'vertical-1080p')


if __name__=='__main__': unittest.main()
