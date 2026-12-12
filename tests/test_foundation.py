import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.spec import asset_record, digest, read, thresholds
from production.assets import prepare


class Foundation(unittest.TestCase):
    def test_shot_references(self):
        spec = read("benchmarks/scenes.json")
        cameras = read("cinematography/cameras.json")
        lights = read("lighting/rigs.json")
        for camera, light in spec["shots"].values():
            self.assertIn(camera, cameras)
            self.assertIn(light, lights)
        self.assertEqual(set(spec["shots"]) - {"hero"}, {"front", "three-quarter", "profile", "full-body", "indoor", "daylight", "sunset"})

    def test_threshold_order(self):
        for cuts in ([0.8, 0.2], [0], [], [0.5, 0.5]):
            with self.assertRaises(ValueError):
                thresholds({"bands": {"test": cuts}}, "test")

    def test_missing_license(self):
        with patch("engine.spec.read", return_value={"id": "unreviewed"}):
            with self.assertRaises(ValueError):
                asset_record("test")

    def test_changed_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "mesh.obj"
            local.write_text("mtllib colors.mtl")
            local.with_suffix(".mtl").write_text("newmtl pigment")
            with self.assertRaisesRegex(ValueError, "colors.mtl|mesh.mtl"):
                prepare({"local_file":str(local), "sha256":digest(local), "sidecars":{"mesh.mtl":"wrong"}})
