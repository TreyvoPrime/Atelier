"""End-to-end headless pipeline integration verification across Atelier core & subsystems."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types
import unittest


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _ensure_stub(name: str, attrs: dict) -> None:
    pkg = name.split(".")[0]
    if pkg not in sys.modules and pkg != "studio":
        sys.modules[pkg] = types.ModuleType(pkg)
    mod = sys.modules.get(name)
    if mod is None:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
    for k, v in attrs.items():
        if not hasattr(mod, k):
            setattr(mod, k, v)


def _load_mod(alias: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(ROOT, rel_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _write_fake_exr(path: Path, channels: tuple[str, ...]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = b"\x76\x2f\x31\x01\x00" + b",".join(c.encode("ascii") for c in channels)
    path.write_bytes(header + b"0" * 2048)


class TestEndToEndPipelineRC(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _ensure_stub("engine.spec", {"ROOT": ROOT, "digest": lambda p: "e2e_digest"})
        _ensure_stub("studio.world", {"fingerprint": lambda obj: "e2e_fp"})
        _ensure_stub(
            "studio.execution",
            {
                "require_review": lambda *a, **k: "ok",
                "require_edit": lambda *a, **k: "ok",
                "edit_evidence": lambda *a, **k: {},
                "write_record": lambda *a, **k: None,
            },
        )
        _ensure_stub(
            "director.core",
            {
                "ForgeRequest": object,
                "ForgeResponse": object,
                "ProductionDirectionProfile": object,
                "SceneIntentManifest": object,
                "build_scene_intent": lambda *a, **k: None,
                "discover_studio_forges": lambda *a, **k: {},
                "resolve_creative_conflict": lambda *a, **k: {},
            },
        )
        _ensure_stub("storyforge.continuity", {"ContinuityTracker": object, "audit_continuity": lambda *a, **k: {}})
        _ensure_stub("storyforge.hierarchy", {"EpisodeSpec": object, "ShotSpec": object, "reframe_camera_for_aspect": lambda *a, **k: {}})
        _ensure_stub("storyforge.narrative", {"CinematographyDirector": object, "direct_character_performance": lambda *a, **k: {}})
        _ensure_stub("studio.intensity_forge", {"IntensityForge": object})

        cls.direction = _load_mod("e2e_direction", "studio/direction.py")
        cls.edit = _load_mod("e2e_edit", "studio/edit.py")
        cls.orch = _load_mod("e2e_orch", "director/orchestrator.py")

    def test_full_action_reels_episode_chain(self) -> None:
        plan = {
            "fps": 24,
            "pacing": "action",
            "delivery_format": "vertical_social",
            "blocking": {"protagonist": [0, 0, 0]},
            "shots": [
                {
                    "id": "shot-001",
                    "subject": "protagonist",
                    "seconds": 1.1,
                    "lens": 50,
                    "movement": "static",
                    "transition": "cut",
                    "eye": [0.0, -3.0, 1.5],
                    "aim": [0.0, 0.0, 1.4],
                    "subject_box": [0.18, 0.14, 0.72, 0.64],
                    "hitstop_frames": 4,
                },
                {
                    "id": "shot-002",
                    "subject": "protagonist",
                    "seconds": 0.9,
                    "lens": 28,
                    "movement": "push",
                    "distance": 0.4,
                    "transition": "cut",
                    "eye": [1.8, -2.6, 1.6],
                    "aim": [0.0, 0.0, 1.4],
                    "subject_box": [0.20, 0.16, 0.70, 0.62],
                    "hitstop_frames": 3,
                },
            ],
            "audio": [{"shot": "shot-001", "file": "blade_clash.wav"}],
        }

        # 1. Direction validation (ASL, 9:16 safe-zone, hit-stop)
        warnings = self.direction.validate(plan)
        self.assertFalse(any("ASL" in w[1] for w in warnings))
        self.assertFalse(any("safe zone" in w[1] for w in warnings))
        self.assertFalse(any("Hit-stop" in w[1] for w in warnings))

        # 2. Edit readiness report
        edit_rep = self.edit.episode_readiness_report(plan)
        self.assertTrue(edit_rep["ready"])
        self.assertTrue(edit_rep["exr_split_required"])
        self.assertEqual(edit_rep["shot_count"], 2)

        # 3. Split EXR frame contract check
        with TemporaryDirectory() as tmp:
            exr_dir = Path(tmp) / "exr"
            _write_fake_exr(exr_dir / "color" / "0001.exr", ("Combined", "Mist", "Albedo", "Emit"))
            _write_fake_exr(
                exr_dir / "data" / "0001.exr",
                ("Depth", "Normal", "Vector", "CryptoMaterial00", "CryptoObject00"),
            )
            res = self.edit.verify_split_exr_frame(exr_dir, 1, split_passes=True)
            self.assertEqual(res["mode"], "split")

        # 4. Orchestrator readiness gate discovers all 8/8 pillar modules cleanly
        orch_rep = self.orch.evaluate_production_readiness(
            "even_roses_die_ep01",
            exr_split_passes=True,
            exr_data_codec="ZIP",
            native_blender_verified=False,
            virtosi_bundle_verified=False,
            shot_count=edit_rep["shot_count"],
            fps=plan["fps"],
        )
        self.assertTrue(orch_rep["headless_exr_safe"])
        self.assertFalse(orch_rep["ready_for_production"])
        self.assertEqual(orch_rep["missing_modules"], ())
        self.assertEqual(orch_rep["warnings"], ())
        self.assertEqual(len(orch_rep["blockers"]), 2)


if __name__ == "__main__":
    unittest.main()
