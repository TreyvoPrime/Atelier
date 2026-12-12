import tempfile
from pathlib import Path
import unittest

from PIL import Image, ImageDraw
from studio.references import store_revision, checkout, compare
from studio.jobs import command


class StudioTests(unittest.TestCase):
    def test_locked_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = {"id":"actor", "evidence":{}, "design":{"hair":"brown"}, "locks":["hair"]}
            store_revision(root, "actor", spec, 0)
            spec["design"]["hair"] = "gold"
            with self.assertRaises(ValueError):
                store_revision(root, "actor", spec, 1)
            store_revision(root, "actor", spec, 1, ["hair"])
            self.assertEqual(checkout(root, "actor", 1)[1]["design"]["hair"], "brown")
            with self.assertRaises(ValueError):
                store_revision(root, "actor", spec, 1)

    def test_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            im = Image.new("RGBA", (100, 200))
            draw = ImageDraw.Draw(im)
            draw.rectangle((25, 20, 75, 170), fill="black")
            im.save(root / "a.png")
            draw.rectangle((20, 40, 30, 80), fill="black")
            im.save(root / "b.png")
            report = compare(root / "a.png", root / "b.png", root / "review")
            self.assertGreater(report["silhouette_disagreement_pixels"], 0)

    def test_job_allowlist(self):
        for job in [{"action":"python"}, {"action":"guides", "character":"../outside"},
                    {"action":"inspect","command":"bad"}]:
            with self.assertRaises(ValueError):
                command(job, Path("."))
