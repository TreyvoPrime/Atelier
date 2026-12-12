"""Catch missing cells, duplicate variants and accidentally truncated review outputs."""
import unittest

from PIL import Image, ImageChops, ImageStat

from engine.spec import ROOT, read


class PublishedFrames(unittest.TestCase):
    def test_benchmark_cells(self):
        spec = read("benchmarks/scenes.json")
        w, h = spec["preview"]["size"]
        names = [s for s in spec["shots"] if s != "hero"]
        with Image.open(ROOT / "benchmarks/contact-sheet.png") as sheet:
            self.assertEqual(sheet.size, (len(names)*w, (h+28)*2))
            def cell(name, row):
                x, y = names.index(name)*w, row*(h+28)
                return sheet.crop((x, y, x+w, y+h))
            for name in names:
                first, second = cell(name, 0), cell(name, 1)
                self.assertGreater(max(ImageStat.Stat(first).stddev), 15, name)
                delta = ImageChops.difference(first, second)
                self.assertGreater(max(ImageStat.Stat(delta).mean), 0.12, name)
            for match in ("profile", "full-body", "sunset"):
                self.assertGreater(max(ImageStat.Stat(ImageChops.difference(cell("front", 0), cell(match, 0))).mean), 8)

    def test_demonstration_size(self):
        with Image.open(ROOT / "benchmarks/hero-final.png") as frame:
            self.assertEqual(list(frame.size), read("benchmarks/scenes.json")["final"]["size"])
            frame.verify()
