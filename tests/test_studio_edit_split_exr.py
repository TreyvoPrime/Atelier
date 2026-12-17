"""Integration tests for studio/edit.py split-EXR verification & episode readiness."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest


def _load_studio_edit():
    for name, attrs in [
        ("engine.spec", {"digest": lambda p: "stub"}),
        ("studio.direction", {"validate": lambda p: None, "shot_camera": lambda s, k: None}),
        ("studio.world", {"fingerprint": lambda obj: "stub_fp"}),
        (
            "studio.execution",
            {
                "require_review": lambda *a, **k: "ok",
                "require_edit": lambda *a, **k: "ok",
                "edit_evidence": lambda *a, **k: {},
                "write_record": lambda *a, **k: None,
            },
        ),
    ]:
        pkg = name.split(".")[0]
        if pkg not in sys.modules:
            sys.modules[pkg] = types.ModuleType(pkg)
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        sys.modules[name] = mod

    edit_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "studio", "edit.py"))
    spec = importlib.util.spec_from_file_location("atelier_studio_edit_under_test", edit_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _write_fake_exr(path: Path, channels: tuple[str, ...]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = b"\x76\x2f\x31\x01" + b"\x00" + b",".join(c.encode("ascii") for c in channels)
    payload = header + b"0" * 2048
    path.write_bytes(payload)


class TestStudioEditSplitExr(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.edit = _load_studio_edit()

    def test_verify_split_exr_frame_passes_and_fails_on_missing_crypto(self) -> None:
        with TemporaryDirectory() as tmp:
            exr_dir = Path(tmp) / "exr"
            _write_fake_exr(exr_dir / "color" / "0001.exr", ("Combined", "Mist", "Albedo", "Emit"))
            _write_fake_exr(
                exr_dir / "data" / "0001.exr",
                ("Depth", "Normal", "Vector", "CryptoMaterial00", "CryptoObject00"),
            )
            res = self.edit.verify_split_exr_frame(exr_dir, 1, split_passes=True)
            self.assertEqual(res["mode"], "split")
            self.assertEqual(len(res["files"]), 2)

            # Missing CryptoObject00 should fail
            _write_fake_exr(exr_dir / "data" / "0002.exr", ("Depth", "Normal", "Vector"))
            _write_fake_exr(exr_dir / "color" / "0002.exr", ("Combined", "Mist", "Albedo", "Emit"))
            with self.assertRaises(ValueError):
                self.edit.verify_split_exr_frame(exr_dir, 2, split_passes=True)

    def test_verify_split_exr_frame_legacy_mode(self) -> None:
        with TemporaryDirectory() as tmp:
            exr_dir = Path(tmp) / "exr"
            _write_fake_exr(
                exr_dir / "0003.exr",
                ("Combined", "Depth", "Normal", "Albedo", "Emit"),
            )
            res = self.edit.verify_split_exr_frame(exr_dir, 3, split_passes=False)
            self.assertEqual(res["mode"], "combined")

    def test_episode_readiness_report(self) -> None:
        good_plan = {
            "fps": 24,
            "shots": [
                {"id": "s1", "seconds": 1.2, "transition": "cut"},
                {"id": "s2", "seconds": 0.8, "transition": "dissolve"},
            ],
            "audio": [{"shot": "s1", "file": "hit.wav"}],
        }
        report = self.edit.episode_readiness_report(good_plan)
        self.assertTrue(report["ready"])
        self.assertEqual(report["shot_count"], 2)
        self.assertAlmostEqual(report["total_duration_sec"], 2.0)
        self.assertAlmostEqual(report["asl_sec"], 1.0)
        self.assertTrue(report["exr_split_required"])

        bad_plan = {
            "fps": 24,
            "shots": [{"id": "s1", "seconds": 0, "transition": "warp"}],
            "audio": [{"shot": "missing", "file": "hit.wav"}],
        }
        bad = self.edit.episode_readiness_report(bad_plan)
        self.assertFalse(bad["ready"])
        self.assertGreaterEqual(len(bad["issues"]), 3)


if __name__ == "__main__":
    unittest.main()
