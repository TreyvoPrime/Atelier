import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from forge.surface_memory import digest
from production.environment_v4_compare import compare,file_hash


class CompareTests(unittest.TestCase):
    def review(self,root,mode,color,triangles=12):
        root.mkdir(); plan={'building_count':1,'landmarks':[],'cameras':[{'id':'view'}]}
        (root/'plan.json').write_text(json.dumps(plan))
        (root/'city.blend').write_bytes(b'SYNTHETIC TEST FIXTURE, NOT A BLEND')
        Image.new('RGB',(4,4),color).save(root/'view-00.png')
        report={'mode':mode,'plan_digest':digest(plan),'stage_sha256':file_hash(root/'city.blend'),
                'native_buildings':1,'validation':[{'validation':{'passed':True}}],
                'render_settings':{'engine':'fixture'},'stats':{'meshes':1,'vertices':8,'triangles':triangles},
                'images':[{'camera':'view','file':'view-00.png','sha256':file_hash(root/'view-00.png'),'seconds':1}]}
        (root/'native-report.json').write_text(json.dumps(report))
    def test_matched(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'; self.review(a,'adaptive','black'); self.review(b,'pigment','white')
            self.assertEqual(compare(a,b)['views'][0]['mean_absolute_rgb_difference'],1.)
            Image.new('RGB',(4,4),'red').save(b/'view-00.png')
            with self.assertRaises(ValueError): compare(a,b)
    def test_geometry_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'; self.review(a,'adaptive','black'); self.review(b,'pigment','white',20)
            with self.assertRaises(ValueError): compare(a,b)
    def test_stage_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a',Path(d)/'b'; self.review(a,'adaptive','black'); self.review(b,'fixed','white',20)
            self.assertEqual(compare(a,b)['after_stats']['triangles'],20)
            (b/'city.blend').write_bytes(b'changed')
            with self.assertRaises(ValueError): compare(a,b)
