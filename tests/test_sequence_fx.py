import copy
import unittest
from studio.sequence_fx import compile_cues


def recipe():
    return {'version':'atelier.sequence-fx/1','fps':30,'end':60,
            'shots':[{'id':'a','start':1,'end':30,'world':'lake'}, {'id':'b','start':31,'end':60,'world':'forest'}],
            'cues':[{'id':'water','shot':'a','kind':'ripple','start':2,'end':20,'center':[0,0,0], 'color':[.4,.7,1], 'count':2},
                    {'id':'lights','shot':'b','kind':'glimmers','start':33,'end':55,'center':[1,0,0], 'color':[1,.7,.2], 'count':4}]}


class SequenceFX(unittest.TestCase):
    def test_repeat(self):
        a=compile_cues(recipe()); self.assertEqual(a,compile_cues(recipe())); self.assertEqual(len(a['objects']),6)
        self.assertEqual(a['worlds'],['forest','lake'])
    def test_cut(self):
        r=recipe(); r['cues'][0]['end']=31
        with self.assertRaises(ValueError): compile_cues(r)
    def test_gap(self):
        r=recipe(); r['shots'][1]['start']=32
        with self.assertRaises(ValueError): compile_cues(r)
    def test_budget(self):
        r=recipe(); r['cues'][1]['count']=25
        with self.assertRaises(ValueError): compile_cues(r)
    def test_envelope(self):
        a=compile_cues(recipe())['objects'][2]['frames']
        self.assertLess(a[0]['scale'][0],a[len(a)//2]['scale'][0])
        self.assertLess(a[-1]['scale'][0],a[len(a)//2]['scale'][0])
    def test_invalid(self):
        r=recipe(); r['cues'][0]['radius']=float('nan')
        with self.assertRaises(ValueError): compile_cues(r)
    def test_duplicate(self):
        r=recipe(); r['cues'].append(copy.deepcopy(r['cues'][0]))
        with self.assertRaises(ValueError): compile_cues(r)


if __name__=='__main__': unittest.main()
