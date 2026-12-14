import unittest,json,io
from pathlib import Path
from dataclasses import replace
from PIL import Image
import numpy as np
from persona import wardrobe4 as w, wardrobe3 as w3, identity, motion, release_v10 as rc, performance as p

class Wardrobe4Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  d,i=identity.load(json.loads(Path('designs_v7/rosery.json').read_text()));cls.base,cls.d,_,_=identity.generate(d,i)
  cls.c=w.Composer(cls.d,w.Costume());cls.parts=cls.c.build(cls.base)
 @classmethod
 def tearDownClass(cls):pass
 def test_config_validation(self):
  for change in ({'style':'unknown'},{'motif':'unknown'},{'hem':.02},{'flare':float('nan')},{'detail':'unknown'}):
   with self.assertRaises(ValueError):replace(w.Costume(),**change).validate()
 def test_identity(self):
  for k,m in self.base.items():
   if k.startswith(('face','iris','pupil','hair','bang','body_core','neck')):np.testing.assert_array_equal(m.vertices,self.parts[k].vertices)
 def test_uv_and_pattern(self):
  for k,uv in self.c.uv.items():
   self.assertEqual(uv.shape,(len(self.parts[k].vertices),2));self.assertTrue(np.isfinite(uv).all());self.assertTrue((uv>=0).all() and (uv<=1).all())
   r=self.c.patterns[k];self.assertTrue(all(x>0 for x in r['seams_m'].values()));self.assertEqual(len(r['outline_m']),r['grid'][0]*2)
 def test_matched_upper_seams(self):
  for group in ('bodice_under_','bodice_'):
   l=self.parts[group+'L'].vertices.reshape(*self.c.patterns[group+'L']['grid'],3);r=self.parts[group+'R'].vertices.reshape(*self.c.patterns[group+'R']['grid'],3)
   np.testing.assert_allclose(l[:,-1],r[:,0],atol=1e-10);np.testing.assert_allclose(l[:,0],r[:,-1],atol=1e-10)
 def test_motif_changes_only_texture(self):
  d=w.Composer(self.d,replace(w.Costume(),motif='storm'));q=d.build(self.base)
  np.testing.assert_array_equal(q['identity_skirt_panel_L'].vertices,self.parts['identity_skirt_panel_L'].vertices)
  self.assertFalse(np.array_equal(d.textures['identity_skirt_panel_L'],self.c.textures['identity_skirt_panel_L']))
 def test_support_budget(self):
  q=w.Composer(self.d,replace(w.Costume(),detail='support'));parts=q.build(self.base)
  self.assertLess(sum(len(m.faces) for m in parts.values()),sum(len(m.faces) for m in self.parts.values()))
 def test_textured_glb(self):
  b,weights,t=rc.bind(self.parts,self.d);raw=self.c.export(rc.append_performance(p.export(self.parts,self.d,b,weights,t,'silk'),rc.DEMO,1.8));g=motion.GLB(raw);self.assertEqual(len(g.g['animations']),13);self.assertEqual(len(g.g['skins'][0]['joints']),40)
  for node in g.g['nodes']:
   if 'mesh' not in node or node['name'] not in self.c.uv:continue
   prim=g.g['meshes'][node['mesh']]['primitives'][0];a=g.g['accessors'][prim['attributes']['TEXCOORD_0']];self.assertEqual(a['count'],len(self.parts[node['name']].vertices));self.assertIn('JOINTS_0',prim['attributes']);self.assertIn('WEIGHTS_0',prim['attributes'])
   ti=g.g['materials'][prim['material']]['pbrMetallicRoughness']['baseColorTexture']['index'];im=g.g['images'][g.g['textures'][ti]['source']];v=g.g['bufferViews'][im['bufferView']];png=bytes(g.bin[v['byteOffset']:v['byteOffset']+v['byteLength']]);np.testing.assert_array_equal(np.array(Image.open(io.BytesIO(png))),self.c.textures[node['name']])
 def test_cloth_targets(self):
  b,weights,t=rc.bind(self.parts,self.d)
  for k in ('identity_skirt_panel_L','identity_skirt_panel_R','cape','identity_skirt_tab'):
   self.assertIn('cloth_x_pos',t[k]);self.assertTrue(np.allclose(weights[k][1].sum(1),1));self.assertTrue(np.isfinite(t[k]['cloth_x_pos']).all())
 def test_budget_reduction_vs_v3(self):
  old=w3.wardrobe(self.base,self.d,w3.Pattern(style='ember'));new=sum(len(m.faces) for m in self.parts.values());self.assertLess(new,sum(len(m.faces) for m in old.values())*.70)
