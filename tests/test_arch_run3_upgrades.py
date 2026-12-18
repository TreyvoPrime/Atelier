"""Headless verification suite for Run #3 non-overlapping Atelier upgrades."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from studio.camera_pacing import (
    ShotSpec,
    analyze_shot_pacing,
    compute_damped_shake_amplitude,
    detect_180_degree_flips,
    generate_shake_curve,
)
from studio.sakuga_vfx_budget import (
    VfxBurstSpec,
    estimate_overdraw_factor,
    evaluate_vfx_burst,
    normalize_emission_peak,
    validate_impact_frame_contrast,
)
from studio.uss_virtosi_bridge import (
    compute_genome_fingerprint,
    detect_workflow_file_overlaps,
    evaluate_virtosi_evidence_bundle,
    validate_uss_asset_contract,
)


class TestSakugaVfxBudget(unittest.TestCase):
    def test_valid_faceted_burst_passes(self) -> None:
        spec = VfxBurstSpec(
            name="rose_slash_burst",
            triangle_count=1280,
            layer_count=3,
            screen_coverage=0.45,
            peak_emission=9.5,
            is_ribbon=False,
            is_faceted=True,
        )
        report = evaluate_vfx_burst(spec)
        self.assertTrue(report.passed)
        self.assertEqual(report.overdraw_factor, 1.35)
        self.assertEqual(report.normalized_emission, 9.5)

    def test_ribbon_and_overdraw_fail_gate(self) -> None:
        spec = VfxBurstSpec(
            name="legacy_ribbon_smear",
            triangle_count=3200,
            layer_count=8,
            screen_coverage=0.65,
            peak_emission=25.0,
            is_ribbon=True,
            is_faceted=False,
        )
        report = evaluate_vfx_burst(spec)
        self.assertFalse(report.passed)
        self.assertFalse(report.within_tri_budget)
        self.assertFalse(report.within_overdraw_budget)
        self.assertFalse(report.ribbon_policy_ok)
        self.assertLessEqual(report.normalized_emission, 12.0)

    def test_overdraw_and_emission_helpers(self) -> None:
        self.assertEqual(estimate_overdraw_factor(4, 0.5), 2.0)
        knee_val = normalize_emission_peak(13.0, budget_peak=12.0)
        self.assertLess(knee_val, 12.0)
        self.assertGreater(knee_val, 10.2)
        self.assertLessEqual(normalize_emission_peak(30.0, budget_peak=12.0), 12.0)

    def test_impact_frame_contrast_validator(self) -> None:
        crisp = [0.02, 0.04, 0.05, 0.96, 0.98, 0.95, 0.03, 0.99]
        muddy = [0.40, 0.45, 0.50, 0.55, 0.48, 0.52]
        self.assertTrue(validate_impact_frame_contrast(crisp)["passed"])
        self.assertFalse(validate_impact_frame_contrast(muddy)["passed"])


class TestCameraPacing(unittest.TestCase):
    def test_quiet_scene_shake_locked_to_zero(self) -> None:
        curve = generate_shake_curve(0.5, fps=24, peak_amplitude=0.3, is_quiet_scene=True)
        self.assertTrue(all(v == 0.0 for v in curve))

    def test_damped_shake_respects_restraint_cap_and_decays(self) -> None:
        a0 = compute_damped_shake_amplitude(0.0, peak_amplitude=1.5, restraint_cap=0.35)
        a_late = compute_damped_shake_amplitude(0.4, peak_amplitude=1.5, restraint_cap=0.35, frequency_hz=0.0)
        self.assertAlmostEqual(a0, 0.35, places=6)
        self.assertLess(abs(a_late), 0.01)

    def test_asl_pacing_and_180_flip_detection(self) -> None:
        shots = [
            ShotSpec("s1", 0.8, "action", 10.0, "left"),
            ShotSpec("s2", 1.1, "action", 170.0, "right"),
            ShotSpec("s3", 0.9, "action", 15.0, "left", is_intentional_flip=True),
        ]
        pacing = analyze_shot_pacing(shots, mode="action")
        self.assertTrue(pacing["in_band"])
        flips = detect_180_degree_flips(shots)
        self.assertEqual(len(flips), 1)
        self.assertEqual(flips[0]["from_shot"], "s1")
        self.assertEqual(flips[0]["to_shot"], "s2")


class TestUssVirtosiBridge(unittest.TestCase):
    def test_genome_fingerprint_is_deterministic(self) -> None:
        r1 = {"style": "sakuga", "poly": "mid", "palette": ["crimson", "ink"]}
        r2 = {"palette": ["crimson", "ink"], "poly": "mid", "style": "sakuga"}
        self.assertEqual(compute_genome_fingerprint(r1), compute_genome_fingerprint(r2))

    def test_uss_contract_validation(self) -> None:
        fp = compute_genome_fingerprint({"asset": "rose_blade"})
        good = {
            "asset_id": "rose_blade_v2",
            "schema_version": "uss-v8",
            "pillar": "sakuga_vfx",
            "source_owner": "AtelierStudio",
            "license_status": "owned",
            "genome_fingerprint": fp,
            "render_target": "Blender 4.5.3 EEVEE Next",
        }
        self.assertTrue(validate_uss_asset_contract(good).valid)
        bad = dict(good)
        bad["license_status"] = "external_unverified"
        self.assertFalse(validate_uss_asset_contract(bad).valid)

    def test_virtosi_evidence_gate_and_overlap_check(self) -> None:
        fp = compute_genome_fingerprint({"recipe": "even_roses_die_ep1"})
        bundle = {
            "bundle_id": "virtosi-003",
            "recipe_fingerprint": fp,
            "independently_verified": True,
            "verified_capabilities": {
                "headless_pytest": True,
                "native_blender_render": False,
            },
        }
        res = evaluate_virtosi_evidence_bundle(bundle, expected_recipe_fingerprint=fp)
        self.assertFalse(res["promotion_ready"])
        self.assertEqual(res["missing_capabilities"], ("native_blender_render",))

        res_headless = evaluate_virtosi_evidence_bundle(
            bundle,
            required_capabilities=("headless_pytest",),
            expected_recipe_fingerprint=fp,
        )
        self.assertTrue(res_headless["promotion_ready"])

        overlaps = detect_workflow_file_overlaps(
            ["studio/sakuga_vfx_budget.py", "studio/camera_pacing.py", "studio/uss_virtosi_bridge.py"],
            {
                "arch-run1-sakuga-genesis-cinema": ["studio/temporal_sculpting.py", "director/genesis.py"],
                "arch-run2-terrain-exr-conditioning": ["studio/terrain_lod.py", "studio/exr_conditioning.py"],
            },
        )
        self.assertEqual(overlaps, {})


if __name__ == "__main__":
    unittest.main()
