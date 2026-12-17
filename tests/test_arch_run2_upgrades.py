"""Headless verification tests for Run #2: Terrain LOD/Culling & EXR/AI Conditioning."""
import unittest

from studio.exr_conditioning import (
    BEAUTY_PASSES,
    UTILITY_DATA_PASSES,
    audit_exr_profile,
    evaluate_temporal_flicker,
    plan_exr_output_profiles,
    schedule_ai_conditioning_weights,
)
from studio.terrain_lod import TerrainChunk, assign_terrain_lod_tiers, is_sphere_in_camera_cone


class TestArchRun2Upgrades(unittest.TestCase):
    def test_terrain_frustum_culling_and_lod_budget(self):
        cam_pos = (0.0, 0.0, 1.8)
        cam_fwd = (0.0, 1.0, 0.0)
        vis_front, d_front = is_sphere_in_camera_cone(cam_pos, cam_fwd, (0.0, 20.0, 0.0), 4.0)
        vis_back, _ = is_sphere_in_camera_cone(cam_pos, cam_fwd, (0.0, -30.0, 0.0), 4.0)
        vis_far, _ = is_sphere_in_camera_cone(cam_pos, cam_fwd, (0.0, 320.0, 0.0), 5.0, far_m=200.0)
        self.assertTrue(vis_front)
        self.assertGreater(d_front, 18.0)
        self.assertFalse(vis_back)
        self.assertFalse(vis_far)

        chunks = [
            TerrainChunk("near_0", (0.0, 12.0, 0.0), 5.0, 40_000),
            TerrainChunk("mid_0", (2.0, 50.0, 0.0), 6.0, 40_000),
            TerrainChunk("far_0", (-4.0, 120.0, 0.0), 8.0, 40_000),
            TerrainChunk("behind_0", (0.0, -40.0, 0.0), 6.0, 40_000),
        ]
        res = assign_terrain_lod_tiers(chunks, cam_pos, cam_fwd, triangle_budget=62_000)
        self.assertTrue(res["within_budget"])
        self.assertEqual(res["raw_triangles"], 160_000)
        self.assertLessEqual(res["final_triangles"], 62_000)
        self.assertGreater(res["triangle_savings_ratio"], 0.60)
        by_id = {c["chunk_id"]: c for c in res["chunks"]}
        self.assertEqual(by_id["behind_0"]["lod_tier"], "culled")
        self.assertEqual(by_id["near_0"]["lod_tier"], "hero")

    def test_exr_profile_audit_catches_lossy_dwaa_data_corruption(self):
        legacy = audit_exr_profile("16", "DWAA", list(BEAUTY_PASSES) + list(UTILITY_DATA_PASSES))
        self.assertFalse(legacy["passed"])
        self.assertEqual(len(legacy["issues"]), 2)
        self.assertIn("CryptoObject00", legacy["issues"][0])

        split = plan_exr_output_profiles("/renders/shot01")
        data_audit = audit_exr_profile(
            split["data"]["color_depth"],
            split["data"]["exr_codec"],
            split["data"]["passes"],
        )
        self.assertTrue(data_audit["passed"])
        self.assertEqual(split["beauty"]["color_depth"], "16")
        self.assertEqual(split["data"]["color_depth"], "32")
        self.assertFalse(split["data"]["lossy"])

        with self.assertRaises(ValueError):
            plan_exr_output_profiles("/renders/bad", data_codec="DWAA")

    def test_ai_conditioning_impact_relief_and_temporal_flicker_qc(self):
        sched = schedule_ai_conditioning_weights(12, impact_frames={6})
        self.assertEqual(len(sched), 12)
        normal_f = sched[2]
        impact_f = sched[5]
        self.assertFalse(normal_f["is_impact_frame"])
        self.assertTrue(impact_f["is_impact_frame"])
        self.assertLess(impact_f["weights"]["depth"], normal_f["weights"]["depth"])
        self.assertLess(impact_f["weights"]["optical_flow"], normal_f["weights"]["optical_flow"])
        self.assertGreater(impact_f["weights"]["canny"], normal_f["weights"]["canny"])
        self.assertEqual(impact_f["weights"]["pose"], normal_f["weights"]["pose"])

        clean_series = [0.42, 0.43, 0.44, 0.43, 0.45, 0.95, 0.44, 0.43]
        qc_ok = evaluate_temporal_flicker(clean_series, impact_frames={6})
        self.assertTrue(qc_ok["passed"])

        flicker_series = [0.42, 0.43, 0.78, 0.43, 0.45, 0.95, 0.44, 0.43]
        qc_fail = evaluate_temporal_flicker(flicker_series, impact_frames={6})
        self.assertFalse(qc_fail["passed"])
        self.assertTrue(any(s["frame"] == 3 for s in qc_fail["unmotivated_spikes"]))


if __name__ == "__main__":
    unittest.main()
