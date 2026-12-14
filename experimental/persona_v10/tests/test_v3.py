import json,unittest,io
from pathlib import Path
from dataclasses import replace
import numpy as np
import trimesh
from persona.v3 import Design,generate,scene
from persona.audit import audit,eye_audit,inside
from persona.core import rgba

class V3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs={p.stem:Design(**json.loads(p.read_text())) for p in Path('designs_v3').glob('*.json')}
        cls.base=cls.specs['traveler-short'];cls.parts=generate(cls.base);cls.long=generate(cls.specs['court-long'])
    def test_styles_independent_of_presentation(self):
        for p,h in [('male','long_layered'),('female','short_crop'),('neutral','medium_part')]:
            d=replace(self.base,presentation=p,hairstyle=h);d.validate();self.assertEqual('hair_back_00' in generate(d),h in ('long_layered','medium_part'))
    def test_four_specs(self):
        for d in self.specs.values():
            p=generate(d);self.assertTrue(all(np.isfinite(m.vertices).all() and (m.area_faces>1e-12).all() for m in p.values()));self.assertLess(sum(len(m.faces) for m in p.values()),18001)
    def test_invalid(self):
        for patch in (dict(schema=2),dict(hairstyle='x'),dict(face_width=float('nan')),dict(setting='x'),dict(presentation='x')):
            with self.assertRaises(ValueError):replace(self.base,**patch).validate()
    def test_long_hair(self):
        self.assertIn('hair_side_L_0',self.long);self.assertLess(self.long['hair_back_05'].bounds[0,2],1.20);self.assertNotIn('hair_back_05',self.parts)
    def test_closed_locks(self):
        self.assertTrue(all(m.is_watertight for k,m in self.long.items() if k.startswith(('hair_','bang_')) and k!='hair_base'))
    def test_eye_visibility(self):
        for p in (self.parts,self.long):
            for r in eye_audit(p):self.assertGreater(r['visible_samples'],10);self.assertEqual(r['blocked_fraction'],0)
    def test_detect_blocked_eye(self):
        p=dict(self.parts); m=trimesh.creation.box(extents=[.15,.03,.15]);m.apply_translation([.09,-.24,1.65]);p['hair_injected_eye']=m
        r=eye_audit(p);self.assertGreater(max(v['blocked_fraction'] for v in r if v['angle']==0 and v['eye']=='R'),.9)
    def test_sampled_point_inside(self):
        b=trimesh.creation.box(extents=[1,1,1]);np.testing.assert_array_equal(inside([[.1,.1,.1],[2,0,0]],b),[True,False])
    def test_detect_penetration_and_spike(self):
        p=dict(self.parts);m=trimesh.creation.icosphere(subdivisions=1,radius=.027);m.apply_translation([0,0,1.63]);p['hair_injected_head']=m
        b=trimesh.creation.box(extents=[.04,.04,.24]);b.apply_translation([0,0,2.08]);p['hair_injected_spike']=b
        c=trimesh.creation.icosphere(subdivisions=1,radius=.025);c.apply_translation([0,.03,1.10]);p['hair_injected_garment']=c
        result=audit(p,self.base);codes={(x['code'],x['component']) for x in result['issues']};self.assertIn(('head_penetration','hair_injected_head'),codes);self.assertIn(('crown_spike','hair_injected_spike'),codes);self.assertIn(('hair_garment_penetration','hair_injected_garment'),codes)
    def test_detect_overlap(self):
        p=dict(self.parts); m=trimesh.creation.icosphere(subdivisions=2,radius=.055);m.apply_translation([0,.3,1.35]);p['hair_fake_big']=m; n=trimesh.creation.icosphere(subdivisions=1,radius=.02);n.apply_translation([0,.3,1.35]);p['hair_fake_small']=n
        r=audit(p,self.base);self.assertTrue(any(x['code']=='excess_lock_overlap' and {x['component'],x['other']}=={'hair_fake_big','hair_fake_small'} for x in r['issues']))
    def test_local_edits(self):
        b=generate(replace(self.base,hairstyle='long_layered'));np.testing.assert_array_equal(self.parts['face'].vertices,b['face'].vertices);np.testing.assert_array_equal(self.parts['tunic'].vertices,b['tunic'].vertices)
    def test_setting(self):
        self.assertIn('mend_0',self.parts);self.assertIn('court_braid_L',self.long);d=generate(replace(self.base,setting='radawn'));self.assertNotIn('mend_0',d);np.testing.assert_array_equal(d['face'].vertices,self.parts['face'].vertices)
    def test_export_deterministic(self):
        data=scene(self.parts).export(file_type='glb');self.assertEqual(data,scene(generate(self.base)).export(file_type='glb'));loaded=trimesh.load(io.BytesIO(data),file_type='glb');self.assertEqual(sum(len(m.faces) for m in loaded.geometry.values()),sum(len(m.faces) for m in self.parts.values()))
if __name__=='__main__':unittest.main()
