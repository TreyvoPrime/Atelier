import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from engine.spec import ROOT
from production.scene_spec import load_recipe


class SceneRecipes(unittest.TestCase):
    def test_examples(self):
        for name in ("arrival", "sunset"):
            scene, catalog = load_recipe(ROOT / f"benchmarks/scene-{name}.json")
            self.assertEqual(scene["duration"] * scene["fps"], 72)
            self.assertIn(scene["environment"], catalog["environments"])

    def test_reject_invalid_scene(self):
        scene = json.loads((ROOT / "benchmarks/scene-arrival.json").read_text())
        invalid = [{"character": "../character"}, {"duration": 5}, {"fps": True},
                   {"camera": []}, {"expression": []}, {"unknown": 0},
                   {"sequence": [{"clip": "arrival", "seconds": 6, "blend": .5}]}]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.json"
            for change in invalid:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    path.write_text(json.dumps(scene | change))
                    load_recipe(path)

    def test_catalog_curves_are_ordered(self):
        from engine.spec import read
        for path in read("production/catalog.json")["clips"].values():
            clip = read(path)
            for channel, keys in clip["channels"].items():
                with self.subTest(path=path, channel=channel):
                    times = [time for time, value in keys]
                    self.assertTrue(times)
                    self.assertEqual(times, sorted(set(times)))
                    self.assertGreaterEqual(times[0], 0)
                    self.assertLessEqual(times[-1], clip["seconds"])
