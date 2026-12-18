"""Headless verification suite for Run #5 non-overlapping Atelier upgrades."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from studio.camera_framing import (
    NormalizedBox,
    compute_16x9_to_9x16_center_crop,
    evaluate_headroom_and_eyeline,
    recommend_focal_length_mm,
    validate_vertical_safe_zone,
)
from studio.render_bridge_manifest import (
    build_render_bridge_packet,
    discover_subsystems,
    verify_render_bridge_packet,
)
from studio.world_chunk_budget import (
    TerrainChunkSpec,
    assign_chunk_lod,
    check_lod_seam_alignment,
    evaluate_chunk_budget,
)


class TestWorldChunkBudget(unittest.TestCase):
    def test_lod_bands_and_instancing_policy(self) -> None:
        self.assertEqual(assign_chunk_lod(20.0), "lod0")
        self.assertEqual(assign_chunk_lod(85.0), "lod1")
        self.assertEqual(assign_chunk_lod(200.0), "lod2")
        self.assertEqual(assign_chunk_lod(350.0), "culled")

        instanced = TerrainChunkSpec("c_hero", (10.0, 10.0), 12000, 1500, 200, realized_instances=False)
        res = evaluate_chunk_budget(instanced, (0.0, 0.0))
        self.assertTrue(res["passed"])
        self.assertEqual(res["effective_triangles"], 12200)

        realized = TerrainChunkSpec("c_heavy", (10.0, 10.0), 12000, 1500, 200, realized_instances=True)
        res_bad = evaluate_chunk_budget(realized, (0.0, 0.0))
        self.assertFalse(res_bad["passed"])
        self.assertFalse(res_bad["instancing_ok"])

    def test_seam_alignment_checker(self) -> None:
        self.assertTrue(check_lod_seam_alignment([1.0, 1.5, 2.0], [1.01, 1.49, 2.02])["sealed"])
        cracked = check_lod_seam_alignment([1.0, 1.5, 2.0], [1.0, 1.9, 2.0])
        self.assertFalse(cracked["sealed"])
        self.assertEqual(cracked["crack_indices"], (1,))


class TestCameraFraming(unittest.TestCase):
    def test_safe_zone_and_eyeline(self) -> None:
        good = NormalizedBox(0.20, 0.14, 0.72, 0.66)
        self.assertTrue(validate_vertical_safe_zone(good)["passed"])
        bad = NormalizedBox(0.20, 0.04, 0.92, 0.85)
        res = validate_vertical_safe_zone(bad)
        self.assertFalse(res["passed"])
        self.assertIn("right_ui_overlap", res["violations"])
        self.assertIn("top_header_overlap", res["violations"])
        self.assertIn("bottom_caption_ui_overlap", res["violations"])

        self.assertTrue(evaluate_headroom_and_eyeline(0.16, 0.34)["passed"])
        self.assertEqual(recommend_focal_length_mm("medium_single"), (35, 50))

    def test_16x9_to_9x16_crop_math(self) -> None:
        fhd = compute_16x9_to_9x16_center_crop(1920, 1080)
        uhd = compute_16x9_to_9x16_center_crop(3840, 2160)
        self.assertFalse(fhd["meets_1080_vertical_native"])
        self.assertAlmostEqual(fhd["retained_width_fraction"], 0.3167, places=3)
        self.assertTrue(uhd["meets_1080_vertical_native"])


class TestRenderBridgeManifest(unittest.TestCase):
    def test_discovery_and_checksum_integrity(self) -> None:
        cinema_mods = discover_subsystems(pillar="dynamic_cinema", headless_only=True)
        self.assertEqual(set(cinema_mods.keys()), {"camera_pacing", "camera_framing"})

        pkt = build_render_bridge_packet(
            "ep01_cut07",
            metadata={"title": "Even Roses Die"},
        )
        self.assertTrue(verify_render_bridge_packet(pkt))
        tampered = dict(pkt)
        tampered["fps"] = 60
        self.assertFalse(verify_render_bridge_packet(tampered))


if __name__ == "__main__":
    unittest.main()
