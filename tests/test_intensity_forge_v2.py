import copy
import tempfile
import unittest
from studio.intensity_forge_v2 import compile_plan, inspect, cache_plan, DIMENSIONS


def recipe():
    return {'id':'demo','fps':24,'style':'spirit','asset_revision':'test','beats':[
        {'id':'a','phase':'stillness','frames':24}, {'id':'b','phase':'anticipation','frames':24,'rate':.5},
        {'id':'c','phase':'climax','frames':48}, {'id':'d','phase':'resolution','frames':24}]}


class CataclysmTests(unittest.TestCase):
    def test_deterministic(self): self.assertEqual(compile_plan(recipe()),compile_plan(recipe()))
    def test_coverage(self):
        p=compile_plan(recipe()); self.assertEqual(p['frames'],120); self.assertTrue(inspect(p)['passed'])
    def test_dimensions(self): self.assertEqual(set(compile_plan(recipe())['layers']['timeline'][0]['genome']),set(DIMENSIONS))
    def test_time(self):
        p=compile_plan(recipe()); self.assertAlmostEqual(p['layers']['timeline'][48]['source_time'],1.5)
    def test_quiet(self):
        s=recipe(); s['beats'][0]['dimensions']={'vfx_intensity':1,'cinematic_energy':1}; d=compile_plan(s)['layers']['timeline'][0]['genome']; self.assertEqual(d['vfx_intensity'],.25); self.assertEqual(d['cinematic_energy'],.35)
    def test_camera_revision(self):
        s=recipe(); a=compile_plan(s); s['camera']='wide'; b=compile_plan(s)
        for k in ('animation','effects','audio'): self.assertEqual(a['keys'][k],b['keys'][k])
        self.assertNotEqual(a['keys']['camera'],b['keys']['camera'])
    def test_palette_revision(self):
        s=recipe(); a=compile_plan(s); s['palette']='azure'; b=compile_plan(s); self.assertEqual(a['keys']['animation'],b['keys']['animation']); self.assertNotEqual(a['keys']['effects'],b['keys']['effects'])
    def test_cache(self):
        s=recipe(); a=compile_plan(s)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cache_plan(a,d)['writes'],5); self.assertEqual(cache_plan(a,d)['hits'],5)
            s['camera']='wide'; self.assertEqual(cache_plan(compile_plan(s),d),{'hits':4,'writes':1,'scope':'layer JSON only; not render or simulation cache'})
    def test_bad_phase(self):
        s=recipe(); s['beats'][0]['phase']='invalid'; self.assertRaises(ValueError,compile_plan,s)
    def test_bad_number(self):
        s=recipe(); s['beats'][0]['rate']=float('nan'); self.assertRaises(ValueError,compile_plan,s)
    def test_duplicate(self):
        s=recipe(); s['beats'][1]['id']='a'; self.assertRaises(ValueError,compile_plan,s)
    def test_tamper(self):
        a=compile_plan(recipe()); a['frames']=5; self.assertRaises(ValueError,inspect,a)
    def test_asset_revision(self):
        s=recipe(); a=compile_plan(s); s['asset_revision']='changed'; b=compile_plan(s); self.assertNotEqual(a['keys']['animation'],b['keys']['animation'])
    def test_unknown_dimension(self):
        s=recipe(); s['beats'][0]['dimensions']={'bad':1}; self.assertRaises(ValueError,compile_plan,s)
    def test_saturation(self):
        s=recipe(); s['beats']=[{'id':'a','phase':'climax','frames':120}]; self.assertTrue(inspect(compile_plan(s))['warnings'])


if __name__=='__main__': unittest.main()
