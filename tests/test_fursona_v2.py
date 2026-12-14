"""V2 regional geometry regression checks."""
from pathlib import Path
import tempfile
import unittest
import numpy as np
from studio.fursona_v2 import creature, export, showcase

class FursonaV2Tests(unittest.TestCase):
    def test_geometry_and_repeatability(self):
        for name,counts in [('black_wolf',(36,1582,1884)),('phoenix',(68,2092,2606))]:
            with self.subTest(name=name):
                a,b=creature(name),creature(name)
                report=a.audit()
                self.assertEqual(tuple(report[k] for k in ('parts','faces','vertices')),counts)
                self.assertTrue(report['closed_regions'])
                for x,y in zip(a.parts,b.parts):
                    self.assertTrue(np.array_equal(x['vertices'],y['vertices']))
                    self.assertEqual(x['faces'],y['faces'])
                with tempfile.TemporaryDirectory() as d:
                    root=Path(d)
                    self.assertEqual(export(a,root/'a')['sha256'],export(b,root/'b')['sha256'])
    def test_showcase(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'review.jpg'
            showcase([creature('black_wolf'),creature('phoenix')],p)
            with Image.open(p) as im:
                self.assertEqual(im.size,(1700,1150))
    def test_bad_preset(self):
        with self.assertRaises(ValueError):
            creature('unknown')

if __name__=='__main__': unittest.main()
