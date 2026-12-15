import unittest
from io import BytesIO
from PIL import Image
from studio.accelerator import cpu_probe,priority_order,economics,compare_cost
from studio.accelerator_review import review_frames


def png(color):
    b=BytesIO(); Image.new('RGB',(32,18),color).save(b,format='PNG'); return b.getvalue()


class AcceleratorTests(unittest.TestCase):
    def test_cpu(self):
        r=cpu_probe(3); self.assertTrue(r['qualified']); self.assertEqual(r['observed_device'],'CPU')
        self.assertEqual(len(r['samples_seconds']),3)
    def test_critical_path(self):
        p={'jobs':{'a':{'deps':[]},'b':{'deps':[]},'c':{'deps':['b']}},'order':['a','b','c']}
        self.assertEqual(priority_order(p,{'a':3,'b':2,'c':4})[0],'b')
    def test_cost_unknown(self):
        r=economics(accepted_seconds=60,external_usd=None,energy_kwh=1,tariff_usd_kwh=.2,other_usd=0,quality_accepted=True)
        self.assertIsNone(r['usd_per_accepted_minute']); self.assertIsNone(compare_cost(r,r)['reduction_fraction'])
    def test_cost_accepted(self):
        def e(external,approved=True): return economics(accepted_seconds=60,external_usd=external,energy_kwh=0,tariff_usd_kwh=.2,other_usd=0,quality_accepted=approved)
        self.assertTrue(compare_cost(e(100),e(10))['target_90_percent_met']); self.assertIsNone(e(10,False)['usd_per_accepted_minute'])
    def test_review_reuses_exact_content(self):
        a,b=png('gray'),png('magenta'); r=review_frames([('a',a),('b',a),('c',b),('d',a)],limit=3)
        self.assertEqual(r['unique_decodes'],2); self.assertEqual(r['cache_hits'],2)
        self.assertEqual(r['selected'],['a','c','d']); self.assertEqual(r['frames'][1]['rgb_delta'],0)
    def test_required_review_budget(self):
        a=png('gray'); frames=[('a',a),('b',a),('c',a)]
        with self.assertRaises(ValueError): review_frames(frames,mandatory=['b'],limit=2)
        with self.assertRaises(ValueError): review_frames(frames,mandatory=['unknown'])
    def test_invalid_frame(self):
        with self.assertRaises((ValueError,OSError)): review_frames([('a',b'bad')],limit=1)


class DeviceTests(unittest.TestCase):
    def test_inventory(self):
        from studio.accelerator_devices import inventory
        r=inventory(); self.assertIn('runtimes',r); self.assertGreater(r['free_bytes'],0)
    def test_explicit_device(self):
        from studio.accelerator_devices import openvino_probe
        with self.assertRaises(ValueError): openvino_probe('AUTO')
    def test_encoder_allowlist(self):
        from studio.accelerator_devices import encoder_probe
        with self.assertRaises(ValueError): encoder_probe('unknown')
    def test_software_encoder(self):
        import shutil
        from studio.accelerator_devices import encoder_probe
        if not shutil.which('ffmpeg'): self.skipTest('FFmpeg unavailable')
        r=encoder_probe('libx264'); self.assertEqual(r['frames'],24); self.assertTrue(r['qualified'])
