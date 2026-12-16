import copy
import unittest
from director.actors_guilde import compile_performance, VERSION


def scene():
    return {'version':VERSION,'fps':24,'frames':120,'actors':{'Kordian':'reserved','Astrea':'warm'},'beats':[
        {'actor':'Kordian','start':1,'end':60,'emotion':'concern','intent':'speak','gaze':'Astrea','jaw_keys':[[1,0],[15,.4],[30,.15],[60,0]]},
        {'actor':'Astrea','start':1,'end':60,'emotion':'grief','intent':'listen','gaze':'Kordian'},
        {'actor':'Astrea','start':61,'end':120,'emotion':'relief','intent':'reflect','still':True}]}


class GuildeTests(unittest.TestCase):
    def test_deterministic_and_order_independent(self):
        a = scene(); b = copy.deepcopy(a); b['beats'].reverse()
        self.assertEqual(compile_performance(a),compile_performance(b))
    def test_listening_and_speech(self):
        a = compile_performance(scene())['actors']
        self.assertEqual(a['Kordian'][14]['controls']['jawOpen'],.4)
        self.assertEqual(a['Astrea'][14]['controls']['jawOpen'],0)
        self.assertGreater(a['Astrea'][14]['controls']['browInnerUp'],0)
        self.assertEqual(a['Astrea'][14]['gaze'],'Kordian')
    def test_fades(self):
        a = compile_performance(scene())['actors']['Astrea']
        self.assertEqual(a[0]['controls']['browInnerUp'],0)
        self.assertEqual(a[59]['controls']['browInnerUp'],0)
        self.assertGreater(a[30]['controls']['browInnerUp'],.1)
    def test_stillness(self):
        a = scene(); b = copy.deepcopy(a); b['beats'][-1]['still'] = False
        x = compile_performance(a)['actors']['Astrea'][80:100]
        y = compile_performance(b)['actors']['Astrea'][80:100]
        self.assertLess(sum(abs(z['controls']['breath']) for z in x),sum(abs(z['controls']['breath']) for z in y))
    def test_missing_speech(self):
        a = scene(); del a['beats'][0]['jaw_keys']
        with self.assertRaises(ValueError): compile_performance(a)
    def test_overlap(self):
        a = scene(); a['beats'][-1]['start'] = 59
        with self.assertRaises(ValueError): compile_performance(a)
    def test_bad_gaze(self):
        a = scene(); a['beats'][0]['gaze'] = 'unknown'
        with self.assertRaises(ValueError): compile_performance(a)
    def test_nan(self):
        a = scene(); a['beats'][0]['strength'] = float('nan')
        with self.assertRaises(ValueError): compile_performance(a)
    def test_controls_bounded(self):
        a = compile_performance(scene())
        self.assertEqual(a['status'],'planned_not_rendered')
        for samples in a['actors'].values():
            self.assertEqual(len(samples),120)
            for s in samples:
                self.assertTrue(all(-1 <= v <= 1 for v in s['controls'].values()))


if __name__ == '__main__': unittest.main()
