"""Tests for studio/execution.py split-EXR evidence tracking."""

from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest


def _load_execution():
    pkg = types.ModuleType("engine")
    spec_mod = types.ModuleType("engine.spec")
    spec_mod.digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]
    sys.modules["engine"] = pkg
    sys.modules["engine.spec"] = spec_mod

    studio_pkg = types.ModuleType("studio")
    world_mod = types.ModuleType("studio.world")
    world_mod.fingerprint = lambda obj: "fp"
    sys.modules["studio"] = studio_pkg
    sys.modules["studio.world"] = world_mod

    path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "studio", "execution.py"))
    spec = importlib.util.spec_from_file_location("atelier_exec_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestStudioExecutionExrEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ex = _load_execution()

    def test_default_backward_compatible_and_split_exr_tracking(self) -> None:
        plan = {"shots": [{"id": "s1"}]}
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "edit.blend").write_bytes(b"blend")
            (out / "s1.mp4").write_bytes(b"mp4")
            (out / "s1" / "exr" / "color").mkdir(parents=True)
            (out / "s1" / "exr" / "data").mkdir(parents=True)
            (out / "s1" / "exr" / "color" / "0001.exr").write_bytes(b"color")
            (out / "s1" / "exr" / "data" / "0001.exr").write_bytes(b"data")

            base = self.ex.edit_evidence(out, plan)
            self.assertEqual(set(base.keys()), {"edit.blend", "s1.mp4"})

            with_exr = self.ex.edit_evidence(out, plan, include_exr=True)
            self.assertIn("s1/exr/color/0001.exr", with_exr)
            self.assertIn("s1/exr/data/0001.exr", with_exr)

            # Removing data EXR must raise mismatch
            (out / "s1" / "exr" / "data" / "0001.exr").unlink()
            with self.assertRaises(ValueError):
                self.ex.edit_evidence(out, plan, include_exr=True)


if __name__ == "__main__":
    unittest.main()
