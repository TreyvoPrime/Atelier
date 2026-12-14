import copy
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from studio import synapse as s
from studio.core_state import digest
from production.synapse import fixture, benchmark


class SynapseTests(unittest.TestCase):
    def test_context_closure(self):
        g=s.graph(fixture())
        c=s.capsule(g,'job:shot-00:diagnostic')
        self.assertIn('input:delivery',c['records'])
        self.assertIn('input:shot-00.bounds',c['records'])
        self.assertIn('cap:camera_candidates',c['records'])
        self.assertNotIn('input:shot-01.bounds',c['records'])
        self.assertLessEqual(c['payload_bytes'],c['budget_bytes'])
        with self.assertRaises(ValueError): s.capsule(g,'job:shot-00:diagnostic',budget=10)

    def test_optional_knowledge(self):
        g=s.graph(fixture(),[{'capability_id':'lens','note':'camera'}])
        c=s.capsule(g,'job:shot-00:camera',terms=['camera'])
        self.assertIn('knowledge:lens',c['records'])
        self.assertEqual(c['optional_records'],1)

    def test_isolated_alternative(self):
        base=fixture(); snapshot=copy.deepcopy(base)
        alt=s.alternative(base,{'shot-00.scale':'medium'},expected=digest(base))
        self.assertEqual(base,snapshot)
        self.assertEqual(set(alt['affected']),{'shot-00:camera','shot-00:diagnostic'})
        self.assertEqual(len(alt['unchanged']),46)
        self.assertEqual(alt['spec']['inputs']['shot-00.scale']['value'],'medium')

    def test_protected_and_stale(self):
        base=fixture()
        for changes,expected in [({'delivery':{}},digest(base)),({'shot-00.scale':'bad'},digest(base)),({'shot-00.scale':'medium'},'stale')]:
            with self.assertRaises(ValueError): s.alternative(base,changes,expected=expected)
        base['inputs']['delivery']['edit']={'choices':[base['inputs']['delivery']['value']]}
        with self.assertRaises(ValueError): s.compile_spec(base)

    def test_world_revision_invalidates(self):
        base=fixture(); old=s.compile_spec(base)
        base['world_revision']='new-world'; new=s.compile_spec(base)
        self.assertNotEqual(old['jobs']['shot-00:camera']['key'],new['jobs']['shot-00:camera']['key'])

    def test_bad_dependencies(self):
        base=fixture(); base['jobs']['shot-00:camera']['deps']=['shot-00:diagnostic']
        with self.assertRaises(ValueError): s.compile_spec(base)

    def test_image_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            p,q=Path(d)/'a.png',Path(d)/'b.png'
            Image.new('RGB',(16,16),'black').save(p); Image.new('RGB',(16,16),'white').save(q)
            r=s.compare_images(p,q,baseline_revision='a',candidate_revision='b',shot='s',frame=1)
            self.assertEqual(r['delta']['histogram_distance'],1)
            self.assertNotEqual(*r['sha256'])
            Image.new('RGB',(17,16),'white').save(q)
            with self.assertRaises(ValueError): s.compare_images(p,q,baseline_revision='a',candidate_revision='b',shot='s',frame=1)

    def test_residual(self):
        r=s.residual(target=1,observed=.2,tolerance=.1,evidence='fixture',hypotheses=['lighting'])
        self.assertTrue(r['outside_tolerance']); self.assertEqual(r['causal_status'],'unconfirmed')

    def test_prioritization(self):
        p=[{'id':'a','benefit':.9,'information':.9,'risk':.1,'seconds':3,'bytes':20}, {'id':'b','benefit':.1,'information':.1,'risk':.5,'seconds':2,'bytes':20}]
        r=s.prioritize(p,seconds=3,bytes_limit=20,count=2)
        self.assertEqual([x['id'] for x in r['selected']],['a'])
        p[0]['seconds']=0
        with self.assertRaises(ValueError): s.prioritize(p,seconds=3,bytes_limit=20,count=2)

    def test_benchmark(self):
        with tempfile.TemporaryDirectory() as d:
            r=benchmark(Path(d)/'run')
            self.assertEqual(r['fresh_jobs'],48); self.assertEqual(r['selective_jobs'],2)
            self.assertEqual(r['coarse_invalidated_jobs'],4); self.assertTrue(r['identical_artifacts'])
            self.assertTrue((Path(d)/'run'/'workspace.html').exists())
