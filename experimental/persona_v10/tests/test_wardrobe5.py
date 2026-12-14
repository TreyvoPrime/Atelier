import unittest,json
from pathlib import Path
import numpy as np
from persona import wardrobe5 as w, wardrobe5_bake as bake, wardrobe4 as w4, identity, release_v10 as rc, motion, performance as p
from persona.core import mesh

class Wardrobe5Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  d,i=identity.load(json.loads(Path('designs_v7/rosery.json').read_text()));base,cls.d,_,_=identity.generate(d,i);cls.c=w4.Composer(cls.d,w4.Costume(detail='support'));cls.parts=cls.c.build(base);cls.b,cls.w,cls.t=rc.bind(cls.parts,cls.d)
 def test_cloth_pins_and_gravity(self):
  grid=(4,5);v=np.array([(x*.05,0,z*.05+1) for z in range(4) for x in range(5)]);c=w.Cloth(v,grid,'silk');c.advance(.02,np.array([1.,0.,-9.81]),v);c.solve(v);np.testing.assert_array_equal(c.x[c.pin],v[c.pin]);self.assertGreater(np.linalg.norm(c.x-v),0)
 def test_collision_envelope(self):
  v=np.array([(x*.02,.01,z*.03+.1) for z in range(4) for x in range(5)]);c=w.Cloth(v,(4,5),'wool');w.collide(c,[(np.array([0.,0.,0.]),np.array([0.,0.,1.]),.1)]);self.assertTrue((np.linalg.norm(c.x[c.inv>0,:2],axis=1)>=.10499).all())
 def test_contacts(self):
  v=np.array([(x*.02,0,z*.03+.1) for z in range(4) for x in range(5)]);a=w.Cloth(v,(4,5),'silk');b=w.Cloth(v+[0,.001,0],(4,5),'silk');w.contact(a,b);self.assertTrue((np.linalg.norm(a.x[:-5]-b.x[:-5],axis=1)>.0039).all())
 def test_lod_weights_and_uv(self):
  q,ww,tt,r=w.lod(self.parts,self.c,self.b,self.w,self.t);self.assertLess(r['triangles'],sum(len(m.faces) for m in self.parts.values()));self.assertTrue(all(np.allclose(a[1].sum(1),1) for a in ww.values()));self.assertTrue(all(len(q[k].vertices)==len(uv) for k,uv in self.c.uv.items()));self.assertTrue(all(np.all(m.area_faces>1e-12) for m in q.values()))
 def test_baked_clip_and_emission(self):
  parts=self.parts;raw=w.emissive(self.c.export(rc.append_performance(p.export(parts,self.d,self.b,self.w,self.t,'silk'),rc.DEMO,1.8)),self.c);k='cape';v=parts[k].vertices;frames={k:np.stack((v,v+np.array([0,.002,0])))};out,err=bake.bake(raw,parts,self.b,self.w,frames,[{},{}]);g=motion.GLB(out);self.assertLess(err,1e-6);self.assertEqual(len(g.g['animations']),14);self.assertTrue(any('emissiveTexture' in m for m in g.g['materials']));
  for a in g.g['animations']:
   for ch in a['channels']:
    if ch['target']['path']!='weights':continue
    sm=a['samplers'][ch['sampler']];node=g.g['nodes'][ch['target']['node']];m=g.g['meshes'][node['mesh']];self.assertEqual(g.g['accessors'][sm['output']]['count'],g.g['accessors'][sm['input']]['count']*len(m['weights']))
 def test_determinism_short(self):
  a,_,_=w.simulate(self.parts,self.c,self.b,self.w,self.t,seconds=.0833333);b,_,_=w.simulate(self.parts,self.c,self.b,self.w,self.t,seconds=.0833333);self.assertTrue(all(np.array_equal(a[k],b[k]) for k in a));self.assertTrue(all(np.isfinite(v).all() for v in a.values()))
