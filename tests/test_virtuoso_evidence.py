"""Synthetic ZIP integrity tests; never native Blender evidence."""
from hashlib import sha256
from io import BytesIO
import json
import unittest
import zipfile
from PIL import Image
from studio.core_state import digest
from production.virtuoso_evidence import verify_bundle


def fixture(*,change=None):
    plan={'wards':[{'buildings':[{'id':'house'}]}],'landmarks':[],
          'cameras':[{'id':'wide','resolution':[16,16]}]}
    image=BytesIO(); Image.new('RGB',(8,8),'blue').save(image,format='PNG'); png=image.getvalue()
    stage=b'SYNTHETIC TEST STAGE, NOT BLENDER'
    report={'mode':'adaptive','plan_digest':digest(plan),'native_buildings':1,
            'validation':[{'id':'house','validation':{'passed':True}}],
            'stage_sha256':sha256(stage).hexdigest(),
            'images':[{'camera':'wide','file':'view-00.png','sha256':sha256(png).hexdigest()}]}
    files={'plan.json':json.dumps(plan).encode(),'native-report.json':json.dumps(report).encode(),
           'city.blend':stage,'view-00.png':png}
    if change: change(files)
    b=BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for k,v in files.items(): z.writestr(k,v)
    return b.getvalue(),plan


class EvidenceTests(unittest.TestCase):
    def test_valid_integrity_fixture(self):
        data,plan=fixture(); report=verify_bundle(data,plan)
        self.assertEqual(report['verified_cameras'],['wide']); self.assertEqual(report['verified_buildings'],1)
    def test_changed_plan(self):
        data,plan=fixture(); plan['extra']='unreviewed change'
        with self.assertRaises(ValueError): verify_bundle(data,plan)
    def test_changed_image_and_stage(self):
        for name in ('city.blend','view-00.png'):
            data,plan=fixture(change=lambda files:files.update({name:b'changed'}))
            with self.assertRaises(ValueError): verify_bundle(data,plan)
    def test_unexpected_member(self):
        data,plan=fixture(change=lambda files:files.update({'../other':b'not authorized'}))
        with self.assertRaises(ValueError): verify_bundle(data,plan)
    def test_wrong_building(self):
        def change(files):
            report=json.loads(files['native-report.json']); report['validation'][0]['id']='another-house'
            files['native-report.json']=json.dumps(report).encode()
        data,plan=fixture(change=change)
        with self.assertRaises(ValueError): verify_bundle(data,plan)
