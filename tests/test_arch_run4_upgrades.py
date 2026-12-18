"""Headless verification suite for Run #4 non-overlapping Atelier upgrades."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from studio.combat_timing import (
    HitStopSpec,
    build_hitstop_schedule,
    compute_effective_drawings_per_sec,
    estimate_smear_window,
    validate_combat_action_windows,
)
from studio.exr_render_plan import (
    is_utility_data_pass,
    plan_exr_output_groups,
    score_temporal_flicker,
    validate_exr_pass_safety,
)
from studio.usc_scheduler import (
    StageNode,
    compute_stage_cache_key,
    find_invalidated_stages,
    plan_execution_waves,
)


class TestCombatTiming(unittest.TestCase):
    def test_hitstop_schedule_heavy_tier(self) -> None:
        sched = build_hitstop_schedule(
            HitStopSpec(impact_frame=18, hold_frames=3, impact_tier="heavy", cadence_before=2, cadence_after=1)
        )
        self.assertTrue(sched["in_recommended_range"])
        self.assertEqual(sched["held_frame_indices"], (18, 19, 20))
        self.assertEqual(sched["resume_frame"], 21)
        self.assertAlmostEqual(sched["hold_duration_ms"], 125.0, places=2)

    def test_smear_window_threshold(self) -> None:
        slow = estimate_smear_window(360.0, fps=24)  # 15 deg/frame
        fast = estimate_smear_window(1800.0, fps=24)  # 75 deg/frame
        self.assertFalse(slow["needs_smear"])
        self.assertTrue(fast["needs_smear"])
        self.assertEqual(fast["recommended_smear_frames"], 2)
        self.assertLessEqual(fast["stretch_factor"], 2.6)

    def test_combat_windows_and_cadence(self) -> None:
        ok = validate_combat_action_windows(
            anticipation_frames=4,
            active_frames=3,
            recovery_frames=7,
            cancel_window_start=10,
        )
        self.assertTrue(ok["valid"])
        bad = validate_combat_action_windows(
            anticipation_frames=4,
            active_frames=3,
            recovery_frames=7,
            cancel_window_start=5,
        )
        self.assertFalse(bad["valid"])
        self.assertAlmostEqual(compute_effective_drawings_per_sec([2, 2, 2, 2], fps=24), 12.0)


class TestExrRenderPlan(unittest.TestCase):
    def test_split_exr_groups_protect_utility_passes(self) -> None:
        passes = ["Combined", "Emission", "Depth", "Normal", "Vector", "CryptoObject00", "CryptoMaterial00"]
        groups = plan_exr_output_groups(passes, color_codec="DWAA", data_codec="ZIP")
        self.assertEqual(groups["color"].bit_depth, 16)
        self.assertEqual(groups["color"].pixel_type, "HALF")
        self.assertEqual(groups["color"].codec, "DWAA")
        self.assertEqual(groups["data"].bit_depth, 32)
        self.assertEqual(groups["data"].pixel_type, "FLOAT")
        self.assertEqual(groups["data"].codec, "ZIP")
        self.assertTrue(groups["data"].lossless)

    def test_single_file_lossy_16bit_flags_hazards(self) -> None:
        audit = validate_exr_pass_safety(
            ["Combined", "Depth", "CryptoObject00"],
            bit_depth=16,
            codec="DWAA",
        )
        self.assertFalse(audit["safe"])
        self.assertEqual(len(audit["hazards"]), 2)
        self.assertTrue(is_utility_data_pass("Z"))
        self.assertFalse(is_utility_data_pass("Emit"))

    def test_temporal_flicker_scorer(self) -> None:
        smooth = score_temporal_flicker([0.40, 0.42, 0.43, 0.44, 0.45])
        spiky = score_temporal_flicker([0.40, 0.65, 0.30, 0.72, 0.35])
        self.assertTrue(smooth["passed"])
        self.assertFalse(spiky["passed"])
        self.assertEqual(len(spiky["flicker_frame_indices"]), 4)


class TestUscScheduler(unittest.TestCase):
    def test_waves_and_cache_invalidation(self) -> None:
        stages = [
            StageNode("terrain", "world", (), "t1"),
            StageNode("rig_anim", "combat", (), "r1"),
            StageNode("vfx_burst", "sakuga_vfx", ("rig_anim",), "v1"),
            StageNode("camera", "cinema", ("terrain", "rig_anim"), "c1"),
            StageNode("exr_render", "render_bridge", ("vfx_burst", "camera"), "e1"),
        ]
        waves = plan_execution_waves(stages)
        self.assertEqual(waves[0], ("rig_anim", "terrain"))
        self.assertEqual(waves[1], ("camera", "vfx_burst"))
        self.assertEqual(waves[2], ("exr_render",))

        invalidated = find_invalidated_stages(stages, ["terrain"])
        self.assertEqual(invalidated, ("camera", "exr_render", "terrain"))

        k1 = compute_stage_cache_key(stages[2], {"rig_anim": "aaa"})
        k2 = compute_stage_cache_key(stages[2], {"rig_anim": "bbb"})
        self.assertNotEqual(k1, k2)

    def test_cycle_detection_raises(self) -> None:
        cyclic = [
            StageNode("a", "p1", ("b",)),
            StageNode("b", "p2", ("a",)),
        ]
        with self.assertRaises(ValueError):
            plan_execution_waves(cyclic)


if __name__ == "__main__":
    unittest.main()
