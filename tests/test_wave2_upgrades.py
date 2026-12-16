"""Real Python verification test suite for Atelier Wave 2 upgrades."""
import math
import unittest
import numpy as np

from animation.combat_motion import (
    CombatTimingSpec,
    compute_smear_vectors,
    evaluate_combat_timing_curve,
    quantize_to_stepped_cadence,
    sample_combat_curve,
)
from director.core import (
    EmotionalBeat,
    ProductionDirectionProfile,
    discover_studio_forges,
    evaluate_beat_camera_grammar,
)
from director.genesis import GENESIS_ACTIONS, WAVE2_COMBAT_ACTIONS, expand_combat_intent
from studio.action_cinema import (
    ACTION_CAMERA_MOVES,
    VerticalSafeZoneTracker,
    compute_beat_dutch_tilt,
    compute_match_cut_frame,
    evaluate_action_camera,
    suggest_axis_safe_eye,
    validate_180_axis,
)
from terrain.anime_battle import (
    AnimeBattleTerrainSpec,
    AnimeDepthFogProfile,
    apply_impact_crater,
    compute_depth_fog_layers,
    decimate_to_stylized_grid,
    generate_battle_terrain,
)


class Wave2TerrainTests(unittest.TestCase):
    def test_stylized_battle_terrain_and_masks(self):
        spec = AnimeBattleTerrainSpec(width=100.0, length=100.0, grid_x=40, grid_y=40, arena_radius=15.0, seed=11)
        res = generate_battle_terrain(spec)
        hf = res["heightfield"]
        masks = res["masks"]

        self.assertEqual(hf.shape, (40, 40))
        self.assertTrue(np.isfinite(hf).all())
        center_patch = hf[18:22, 18:22]
        self.assertLess(float(np.max(center_patch) - np.min(center_patch)), 0.2)
        self.assertGreater(float(np.max(hf)), 5.0)
        for key in ("arena_mask", "cliff_mask", "erosion_wear_mask", "scorch_eligibility_mask"):
            self.assertGreaterEqual(float(np.min(masks[key])), 0.0)
            self.assertLessEqual(float(np.max(masks[key])), 1.0)

        mesh = decimate_to_stylized_grid(hf, spec.width, spec.length, step=2)
        self.assertEqual(mesh["vertices"].shape[0], 20 * 20)
        self.assertEqual(mesh["face_normals"].shape[0], mesh["poly_count"])
        norms = np.linalg.norm(mesh["face_normals"], axis=-1)
        self.assertTrue(np.allclose(norms, 1.0, atol=1e-5))

    def test_impact_crater_and_decal_hooks(self):
        spec = AnimeBattleTerrainSpec(width=80.0, length=80.0, grid_x=41, grid_y=41, arena_radius=16.0, seed=5)
        hf = generate_battle_terrain(spec)["heightfield"]
        before_center = float(hf[20, 20])

        crater = apply_impact_crater(hf, 80.0, 80.0, center_xy=(0.0, 0.0), radius=6.0, depth=1.5, rim_height=0.5, seed=9)
        after_center = float(crater.heightfield[20, 20])
        self.assertLess(after_center, before_center - 1.0)
        self.assertGreater(float(np.max(crater.rim_mask)), 0.8)
        self.assertEqual(len(crater.decal_hooks), 3)
        decal_types = [d["type"] for d in crater.decal_hooks]
        self.assertEqual(decal_types, ["surface_discoloration", "cracks", "dirt_stain"])

    def test_atmospheric_depth_fog_layering(self):
        pts = np.array([
            [0.0, 0.0, 1.5],
            [0.0, 30.0, 2.0],
            [0.0, 100.0, 12.0],
        ])
        fog = compute_depth_fog_layers((0.0, -4.0, 1.6), pts, AnimeDepthFogProfile())
        factors = fog["fog_factor"]
        self.assertLess(factors[0], 0.05)
        self.assertGreater(factors[2], factors[1])
        self.assertGreater(factors[2], 0.75)
        self.assertTrue(fog["atmosphere_recipe"]["layered_fog"])


class Wave2ActionCinemaTests(unittest.TestCase):
    def test_whip_pan_crash_zoom_and_shake_restraint(self):
        profile = ProductionDirectionProfile.from_preset("erd_action", "action_short")
        whip_mid = evaluate_action_camera({"eye": [0, -4, 1.5], "aim": [0, 0, 1.5], "lens": 35, "movement": "whip_pan", "sweep_deg": 90.0}, 0.5, profile=profile)
        whip_end = evaluate_action_camera({"eye": [0, -4, 1.5], "aim": [0, 0, 1.5], "lens": 35, "movement": "whip_pan", "sweep_deg": 90.0}, 1.0, profile=profile)
        self.assertGreater(whip_mid["motion_blur_hint"], 0.8)
        self.assertLess(whip_end["motion_blur_hint"], 0.1)

        zoom_start = evaluate_action_camera({"eye": [0, -4, 1.5], "aim": [0, 0, 1.5], "lens": 35, "movement": "crash_zoom", "zoom_multiplier": 2.4}, 0.0)
        zoom_end = evaluate_action_camera({"eye": [0, -4, 1.5], "aim": [0, 0, 1.5], "lens": 35, "movement": "crash_zoom", "zoom_multiplier": 2.4}, 1.0)
        self.assertAlmostEqual(zoom_start["lens_mm"], 35.0, places=2)
        self.assertGreater(zoom_end["lens_mm"], 80.0)

        restrained = ProductionDirectionProfile.from_preset("erd_drama", "dark_political_fantasy")
        shk = evaluate_action_camera({"eye": [0, -4, 1.5], "aim": [0, 0, 1.5], "lens": 50, "movement": "impact_shake", "shake_amp": 0.9}, 0.05, profile=restrained)
        disp = math.hypot(shk["eye"][0] - 0.0, shk["eye"][2] - 1.5)
        self.assertLessEqual(disp, restrained.max_camera_shake + 1e-4)

    def test_dutch_tilt_on_emotional_beat_peak(self):
        beat_calm = EmotionalBeat("b1", "quiet_walk", 2.0, start_emotion="calm", end_emotion="calm")
        beat_peak = EmotionalBeat("b2", "blade_clash_climax", 1.2, start_emotion="tense", end_emotion="furious", camera_emphasis="climax")
        prof = ProductionDirectionProfile.from_preset("erd", "action_short")
        self.assertEqual(compute_beat_dutch_tilt(beat_calm, prof), 0.0)
        self.assertGreater(abs(compute_beat_dutch_tilt(beat_peak, prof)), 10.0)

        grammar = evaluate_beat_camera_grammar(beat_peak, prof)
        self.assertIn(grammar["recommended_movement"], ACTION_CAMERA_MOVES)

    def test_180_axis_validation_and_match_cut(self):
        line = ((-2.0, 0.0, 0.0), (2.0, 0.0, 0.0))
        shots = [
            {"id": "s1", "eye": [0.0, -3.5, 1.5], "aim": [0.0, 0.0, 1.4], "roll": 5.0},
            {"id": "s2", "eye": [1.5, 3.5, 1.5], "aim": [0.0, 0.0, 1.4], "roll": 4.0},
        ]
        audit = validate_180_axis(shots, line_of_action=line)
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["violations"][0]["shot_id"], "s2")

        safe_eye = suggest_axis_safe_eye(shots[0]["eye"], shots[0]["aim"], shots[1]["eye"], line_of_action=line)
        self.assertLess(safe_eye[1], 0.0)

        mc = compute_match_cut_frame(shots[0], {"eye": [0.2, -2.5, 1.5], "aim": [0.0, 0.0, 1.4], "roll": 5.0}, subject_velocity=(3.0, 0.0, 0.0))
        self.assertGreater(mc["continuity_score"], 0.9)
        self.assertGreater(mc["aim_lead_offset"][0], 0.0)

    def test_vertical_9_16_safe_zone_tracker(self):
        tracker = VerticalSafeZoneTracker("vertical_social")
        pts = {"head": (0.0, 0.0, 1.72), "hip": (0.0, 0.0, 0.92), "sword_tip": (1.1, 0.0, 1.4)}
        bad = tracker.evaluate_points(pts, eye=(0.0, -1.3, 1.4), aim=(0.0, 0.0, 1.4), lens_mm=50.0)
        self.assertFalse(bad["in_safe_zone"])
        self.assertIn("sword_tip", bad["out_of_bounds_points"])
        self.assertGreater(bad["recommended_adjustment"]["pullback_factor"], 1.1)

        good = tracker.evaluate_points(pts, eye=(0.0, -6.5, 1.4), aim=(0.0, 0.0, 1.3), lens_mm=32.0)
        self.assertTrue(good["in_safe_zone"])
        self.assertTrue(good["headroom_ok"])


class Wave2CombatMotionTests(unittest.TestCase):
    def test_sakuga_timing_curve_invariants(self):
        spec = CombatTimingSpec(anticipation_end=0.22, anticipation_depth=0.20, impact_t=0.42, hitstop_duration=0.14, hitstop_jitter=0.0, overshoot_t=0.72, overshoot_amount=0.18)
        self.assertLess(evaluate_combat_timing_curve(0.18, spec), -0.1)
        h1 = evaluate_combat_timing_curve(0.45, spec)
        h2 = evaluate_combat_timing_curve(0.52, spec)
        self.assertAlmostEqual(h1, 1.0, places=6)
        self.assertAlmostEqual(h2, 1.0, places=6)
        self.assertGreater(evaluate_combat_timing_curve(0.72, spec), 1.15)
        self.assertAlmostEqual(evaluate_combat_timing_curve(1.0, spec), 1.0, places=6)

    def test_stepped_twos_threes_and_adaptive_cadence(self):
        frames = np.arange(1, 13)
        vals = np.linspace(0.0, 1.1, 12)
        twos = quantize_to_stepped_cadence(frames, vals, step_mode="twos", hold_frames={6})
        self.assertEqual(twos[0], twos[1])
        self.assertAlmostEqual(twos[5], vals[5], places=6)

        threes = quantize_to_stepped_cadence(frames, vals, step_mode="threes")
        self.assertEqual(threes[0], threes[1])
        self.assertEqual(threes[1], threes[2])

        sampled = sample_combat_curve(24, step_mode="twos")
        self.assertEqual(len(sampled["stepped_curve"]), 24)

    def test_smear_velocity_vectors_preserve_volume(self):
        t = np.linspace(0.0, 1.0, 9)
        positions = np.stack([t * 4.0, np.zeros_like(t), np.ones_like(t) * 1.4], axis=-1)
        smears = compute_smear_vectors(positions, dt=1.0 / 24.0, camera_eye=(0.0, -5.0, 1.4), camera_aim=(2.0, 0.0, 1.4))
        mid = smears[4]
        self.assertTrue(mid["is_smear_frame"])
        self.assertGreater(mid["stretch_factor"], 1.5)
        self.assertAlmostEqual(mid["stretch_factor"] * (mid["perp_squash"] ** 2), 1.0, places=3)
        self.assertEqual(len(mid["trail_points"]), 4)

    def test_genesis_and_director_forge_discovery(self):
        forges = discover_studio_forges()
        for key in ("action_cinema", "combat_motion", "anime_battle_terrain"):
            self.assertTrue(forges[key]["available"], f"{key} should be discoverable: {forges[key]}")
        self.assertIn("walk", GENESIS_ACTIONS)
        self.assertIn("strike", WAVE2_COMBAT_ACTIONS)
        cues = expand_combat_intent({"actor": "Kordian", "target": "Rival", "start": 1, "end": 25}, fps=24)
        self.assertEqual(len(cues), 4)
        self.assertEqual(cues[2].action, "impact_hold")


if __name__ == "__main__":
    unittest.main()
