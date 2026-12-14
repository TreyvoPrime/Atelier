import unittest,json
from dataclasses import replace
from pathlib import Path
import numpy as np
from persona.v4 import Design,generate,inspect,apply_landmarks
from persona.environment import fixture,check
class FullBodyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=Design(**json.loads(Path('designs/court-long.json').read_text()));cls.parts,cls.head=generate(cls.d)
    def test_reject_bad_design(self):
        with self.assertRaises(ValueError):replace(self.d,outfit='missing').validate()
    def test_reference_inputs(self):
        self.assertEqual(apply_landmarks(self.d,{'face_width':1.01}).face_width,1.01)
        with self.assertRaises(ValueError):apply_landmarks(self.d,{'unknown':1})
    def test_dress_and_fingers(self):
        self.assertTrue({'skirt','overskirt','hem_trim','bodice','belt'}<=set(self.parts))
        for side in ('L','R'):
            self.assertEqual(sum(k.startswith('finger_'+side) for k in self.parts),4);self.assertIn('thumb_'+side,self.parts)
    def test_full_body_and_coverage(self):
        r=inspect(self.parts,self.d,self.head);self.assertEqual(r['errors'],0);self.assertGreaterEqual(r['body_core_coverage'],.97);self.assertTrue(6<r['head_height_ratio']<8.3)
    def test_missing_finger(self):
        p=dict(self.parts);del p['finger_L_0'];r=inspect(p,self.d,self.head);self.assertIn('missing_digit',[i['code'] for i in r['issues']])
    def test_ground_fault(self):
        p=dict(self.parts);p['sole_L']=p['sole_L'].copy();p['sole_L'].apply_translation([0,0,.08]);self.assertIn('ground_contact',[i['code'] for i in inspect(p,self.d,self.head)['issues']])
    def test_environment(self):
        self.assertTrue(check(self.parts,fixture())['static_fit'])
        p={k:m.copy() for k,m in self.parts.items()}
        for m in p.values():m.apply_translation([.8,0,0])
        self.assertFalse(check(p,fixture())['static_fit'])
    def test_repair_does_not_worsen(self):
        a,b=self.head['head_before'],self.head['head_after'];self.assertLessEqual((b['errors'],b['warnings']),(a['errors'],a['warnings']))
