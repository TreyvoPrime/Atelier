"""Feature contract tests with fake inference only; no model or accelerator qualification."""
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image
from studio.accelerator_neural import FeatureCache,compare_features,preprocess,pinned_model


def image(color):
    b=BytesIO(); Image.new('RGB',(64,36),color).save(b,format='PNG'); return b.getvalue()


class NeuralTests(unittest.TestCase):
    def test_preprocess_contract(self):
        x,stats=preprocess(image('gray')); self.assertEqual(x.shape,(1,3,224,224)); self.assertEqual(stats.shape,(15,)); self.assertEqual(x.dtype,np.float32)
    def test_feature_cache_and_copy(self):
        c=FeatureCache(lambda x:np.ones((1,1,384),np.float32),capacity=1); a=image('gray'); b=image('blue')
        first=c.extract(a); first[0]=999; second=c.extract(a); self.assertLess(second[0],1); self.assertEqual(c.calls,1)
        c.extract(b); c.extract(a); self.assertEqual(c.calls,3); self.assertEqual(c.hits,1)
    def test_reject_changed_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.onnx'; p.write_bytes(b'not the pinned model')
            with self.assertRaises(ValueError): pinned_model(p)
    def test_feature_agreement(self):
        x=FeatureCache(lambda x:np.ones((1,384),np.float32)).extract(image('gray'))
        y=x.copy(); y[:384]*=-1
        self.assertTrue(compare_features(x,x)['passed']); self.assertFalse(compare_features(x,y)['passed'])
    def test_invalid_embedding(self):
        c=FeatureCache(lambda x:np.zeros((1,384),np.float32))
        with self.assertRaises(ValueError): c.extract(image('gray'))
