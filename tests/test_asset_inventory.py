from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studio.asset_inventory import inventory, resolve_model, search


class AssetInventoryTests(unittest.TestCase):
    def test_discovery_and_safe_resolution(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Pack").mkdir()
            for name in ("Market_Wagon.fbx", "Market_Wagon.obj", "Wagon.png"):
                (root / "Pack" / name).touch()
            records = list(inventory(root))
            self.assertEqual(len(search(records, "wagon", "model")), 2)
            self.assertEqual(len(search(records, "wagon", "image")), 1)
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                resolve_model(root, "Market_Wagon", records)
            with self.assertRaisesRegex(ValueError, "inside"):
                resolve_model(root, "../Market_Wagon.fbx", records)
            for request in ("Market_Wagon.FBX", "Pack/Market_Wagon.fbx"):
                self.assertEqual(resolve_model(root, request, records).name, "Market_Wagon.fbx")
