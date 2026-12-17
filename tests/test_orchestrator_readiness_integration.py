"""Integration tests for director/orchestrator.py evaluate_production_readiness()."""

from __future__ import annotations

import importlib.util
import os
import sys
import types
import unittest


def _load_orchestrator():
    for name, attrs in [
        ("engine.spec", {"ROOT": "."}),
        (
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
        ),
        ("storyforge.continuity", {"ContinuityTracker": object, "audit_continuity": lambda *a, **k: {}}),
        ("storyforge.hierarchy", {"EpisodeSpec": object, "ShotSpec": object, "reframe_camera_for_aspect": lambda *a, **k: {}}),
        ("storyforge.narrative", {"CinematographyDirector": object, "direct_character_performance": lambda *a, **k: {}}),
        ("studio.intensity_forge", {"IntensityForge": object}),
    ]:
        pkg = name.split(".")[0]
        if pkg not in sys.modules:
            sys.modules[pkg] = types.ModuleType(pkg)
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        sys.modules[name] = mod

    orch_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "director", "orchestrator.py")
    )
    spec = importlib.util.spec_from_file_location("atelier_director_orch_under_test", orch_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestOrchestratorReadiness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.orch = _load_orchestrator()

    def test_blocks_when_native_and_virtosi_unverified(self) -> None:
        rep = self.orch.evaluate_production_readiness(
            "even_roses_die_ep01",
            exr_split_passes=True,
            exr_data_codec="ZIP",
            native_blender_verified=False,
            virtosi_bundle_verified=False,
            shot_count=12,
            fps=24,
        )
        self.assertFalse(rep["ready_for_production"])
        self.assertTrue(rep["headless_exr_safe"])
        self.assertEqual(len(rep["blockers"]), 2)

    def test_flags_unsafe_exr_configuration(self) -> None:
        rep = self.orch.evaluate_production_readiness(
            "even_roses_die_ep01",
            exr_split_passes=True,
            exr_data_codec="DWAA",
            native_blender_verified=True,
            virtosi_bundle_verified=True,
            shot_count=12,
            fps=24,
        )
        self.assertFalse(rep["ready_for_production"])
        self.assertFalse(rep["headless_exr_safe"])

    def test_passes_when_all_gates_verified(self) -> None:
        rep = self.orch.evaluate_production_readiness(
            "even_roses_die_ep01",
            exr_split_passes=True,
            exr_data_codec="ZIP",
            native_blender_verified=True,
            virtosi_bundle_verified=True,
            shot_count=12,
            fps=24,
        )
        self.assertTrue(rep["ready_for_production"])
        self.assertTrue(rep["headless_exr_safe"])
        self.assertEqual(rep["blockers"], ())


if __name__ == "__main__":
    unittest.main()
