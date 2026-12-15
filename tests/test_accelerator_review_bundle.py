"""Synthetic verified camera bundle tests, not evidence of native rendering."""
from hashlib import sha256
from io import BytesIO
import json
import unittest
import zipfile
from PIL import Image
from studio.core_state import digest
from studio.accelerator_review import review_native_bundle


def fixture(*,tamper=False):
    plan={'wards':[{'buildings':[{'id':'house'}]}],'landmarks':[],
          'cameras':[{'id':'a','resolution':[16,16]},{'id':'b','resolution':[16,16]}]}
    image=BytesIO(); Image.new('RGB',(8,8),'blue').save(image,format='PNG'); png=image.getvalue()
    stage=b'SYNTHETIC FIXTURE ONLY'
    report={'mode':'adaptive','plan_digest':digest(plan),'native_buildings':1,
            'validation':[{'id':'house','validation':{'passed':True}}],
            'stage_sha256':sha256(stage).hexdigest(),'images':[{'camera':k,'file':k+'.png','sha256':sha256(png).hexdigest()} for k in ('a','b')]}
    b=BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        z.writestr('plan.json',json.dumps(plan)); z.writestr('native-report.json',json.dumps(report))
        z.writestr('city.blend',stage); z.writestr('a.png',png); z.writestr('b.png',b'bad' if tamper else png)
    return b.getvalue(),plan


class BundleTests(unittest.TestCase):
    def test_all_cameras(self):
        data,plan=fixture(); r=review_native_bundle(data,plan)
        self.assertEqual(r['selected'],['a','b']); self.assertEqual(r['unique_decodes'],1)
        self.assertTrue(all(x['rgb_delta'] is None for x in r['frames']))
    def test_tamper(self):
        data,plan=fixture(tamper=True)
        with self.assertRaises(ValueError): review_native_bundle(data,plan)
    def test_wrong_plan(self):
        data,plan=fixture(); plan['extra']='changed'
        with self.assertRaises(ValueError): review_native_bundle(data,plan)
