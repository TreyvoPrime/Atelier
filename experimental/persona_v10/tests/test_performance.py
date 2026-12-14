import unittest,json
from pathlib import Path
import numpy as np
from persona import motion,performance as p
from persona.run_v9 import build
from test_motion import read
ROOT=Path(__file__).resolve().parent.parent
class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts,cls.d,cls.i,cls.b,cls.w,cls.t=build(ROOT/'designs_v7/rosery.json',p.Wardrobe(material='silk'))
    def test_neutral_preserved(self):
        q=p.deform(self.parts,self.b,self.w,self.t)
        for k in q:np.testing.assert_allclose(q[k].vertices,self.parts[k].vertices,atol=1e-8)
    def test_expression_controls_and_presets(self):
        names=set(n for x in self.t.values() for n in x if not n.startswith('cloth_'))
        self.assertGreaterEqual(len(names),9)
        for name,c in p.EXPRESSIONS.items():
            self.assertTrue(set(c)<=names);self.assertTrue(all(0<=a<=1 for a in c.values()))
            q=p.deform(self.parts,self.b,self.w,self.t,c)
            self.assertTrue(all(np.isfinite(m.vertices).all() for m in q.values()))
            if name!='neutral':self.assertGreater(max(np.abs(q[k].vertices-self.parts[k].vertices).max() for k in ('face','brow_L','brow_R','lip_lower')),1e-4)
    def test_anger_and_sadness_brow_opposition(self):
        a=p.deform(self.parts,self.b,self.w,self.t,p.EXPRESSIONS['anger']);b=p.deform(self.parts,self.b,self.w,self.t,p.EXPRESSIONS['sadness']);self.assertLess(a['brow_L'].vertices[:,2].mean(),b['brow_L'].vertices[:,2].mean())
    def test_speech_shapes_distinct(self):
        a=p.deform(self.parts,self.b,self.w,self.t,p.VISEMES['EE']);b=p.deform(self.parts,self.b,self.w,self.t,p.VISEMES['OO']);self.assertGreater(np.ptp(a['lip_upper'].vertices[:,0]),np.ptp(b['lip_upper'].vertices[:,0]))
    def test_modal_response(self):
        a=p.spring('silk');b=p.spring('wool');self.assertTrue(np.isfinite(a).all());self.assertGreater(np.linalg.norm(a,axis=1).max(),.1);self.assertLess(np.linalg.norm(a[-1]),.02);self.assertFalse(np.allclose(a,b));self.assertEqual(np.abs(p.spring('linen',drive=False)).max(),0)
    def test_anchor_and_coherent_layer_motion(self):
        for k,m in self.parts.items():
            if not p.cloth_target_names(k):continue
            a=1.37 if k=='cape' else 1.035;idx=m.vertices[:,2]>=a*self.d.stature
            if idx.any():self.assertEqual(np.abs(self.t[k]['cloth_x_pos'][idx]).max(),0.)
        x=p.cloth_weights([-.3,.4]);self.assertEqual(x,{'cloth_x_pos':0.,'cloth_x_neg':.3,'cloth_y_pos':.4,'cloth_y_neg':0.})
    def test_modular_outfits(self):
        for style in ('cropped_tunic','layered_dress','travel_coat'):
            q=p.wardrobe(self.parts,self.d,p.Wardrobe(style=style));np.testing.assert_array_equal(q['face'].vertices,self.parts['face'].vertices)
            self.assertTrue(all(np.isfinite(m.vertices).all() and (m.area_faces>1e-12).all() for m in q.values()))
            if style=='cropped_tunic':self.assertGreater(q['bodice'].bounds[0,2],q['skirt'].bounds[1,2])
            elif style=='layered_dress':self.assertIn('identity_skirt_panel_L',q)
            else:self.assertIn('cape',q)
        with self.assertRaises(ValueError):p.Wardrobe(style='unknown').validate()
    def test_serialized_new_clips(self):
        raw=p.export(self.parts,self.d,self.b,self.w,self.t,'silk');g=motion.GLB(raw);a=g.g['animations'];self.assertEqual(len(a),12)
        clip=next(x for x in a if x['name']=='Expression_anger');channel=next(c for c in clip['channels'] if g.g['nodes'][c['target']['node']]['name']=='brow_L');node=g.g['nodes'][channel['target']['node']];names=g.g['meshes'][node['mesh']]['extras']['targetNames'];v=read(g.g,g.bin,clip['samplers'][channel['sampler']]['output']).reshape(4,-1);self.assertAlmostEqual(v[1,names.index('brow_knit')],.85,places=6)
        clip=next(x for x in a if x['name']=='Cloth_wind_silk');c=next(c for c in clip['channels'] if g.g['nodes'][c['target']['node']]['name']=='skirt');node=g.g['nodes'][c['target']['node']];names=g.g['meshes'][node['mesh']]['extras']['targetNames'];v=read(g.g,g.bin,clip['samplers'][c['sampler']]['output']).reshape(73,-1);self.assertGreater(v.max(),.1);self.assertLess(v[-1].max(),.02)
    def test_preserve_hair_ornament_and_open_mouth(self):
        q=p.wardrobe(self.parts,self.d,p.Wardrobe(style='cropped_tunic'))
        for k in self.parts:
            if k.startswith('identity_flower_'):np.testing.assert_array_equal(q[k].vertices,self.parts[k].vertices)
        q=p.deform(self.parts,self.b,self.w,self.t,p.VISEMES['AA']);self.assertGreater(np.ptp(q['lip_seam'].vertices[:,2]),np.ptp(self.parts['lip_seam'].vertices[:,2])*1.4)
    def test_export_material_roles(self):
        raw=p.export(self.parts,self.d,self.b,self.w,self.t);g=motion.GLB(raw).g
        self.assertEqual(len(g['materials']),6)
        def mat(n):
            node=next(x for x in g['nodes'] if x.get('name')==n);return g['materials'][g['meshes'][node['mesh']]['primitives'][0]['material']]['name']
        self.assertEqual(mat('face'),'PersonaV9_skin');self.assertEqual(mat('iris_L'),'PersonaV9_eye');self.assertEqual(mat('skirt'),'PersonaV9_fabric')
