import unittest
from production.accelerator_preview import exposure_plan

class PreviewPlanTests(unittest.TestCase):
    def test_shot_boundaries_and_mandatory(self):
        samples,mapping=exposure_plan(1,20,[9,15],4,[6,17])
        self.assertEqual(samples,[1,5,6,8,9,13,14,15,17,19,20])
        self.assertEqual(len(mapping),20)
        self.assertEqual([mapping[i-1] for i in (9,15)],[9,15])
        self.assertTrue(all(f<=i for i,f in enumerate(mapping,1)))
    def test_dense(self):
        self.assertEqual(exposure_plan(10,15,[12],1),(list(range(10,16)),list(range(10,16))))
    def test_invalid(self):
        for args in [(1,0,[],4),(1,20,[21],4),(1,20,[],0)]:
            with self.assertRaises(ValueError): exposure_plan(*args)
    def test_24_seconds(self):
        samples,mapping=exposure_plan(1,576,[97,193,313,409],4)
        self.assertEqual(len(mapping),576)
        self.assertLessEqual(len(samples),149)
