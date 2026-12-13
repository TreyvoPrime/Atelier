"""Automated tests for Director Forge Central Cinematic Intelligence & Production Direction."""
import unittest

from director import (
    CameraCandidateEvaluator,
    DirectorForge,
    DirectionMemory,
    ProductionDirectionProfile,
    analyze_narrative_script,
    apply_artistic_restraint,
    build_scene_intent,
    direct_scene_acting,
    director_workbench_snapshot,
    discover_studio_forges,
    resolve_creative_conflict,
    review_against_intent,
)
from storyforge.hierarchy import EpisodeSpec, PartSpec, SceneSpec


class DirectorForgeTests(unittest.TestCase):
    def test_capability_discovery_never_fakes_missing_forges(self):
        caps = discover_studio_forges()
        self.assertTrue(caps["storyforge"]["available"])
        self.assertTrue(caps["rigging_forge"]["available"])
        self.assertTrue(caps["effects_forge"]["available"])
        self.assertFalse(caps["lore_forge_standalone"]["available"])

    def test_profiles_narrative_intent_beats_and_arbitration(self):
        dark_prof = ProductionDirectionProfile.from_preset("p1", "dark_political_fantasy")
        fun_prof = ProductionDirectionProfile.from_preset("p2", "lighthearted_animal_adventure")
        self.assertGreater(dark_prof.music_restraint, fun_prof.music_restraint)
        self.assertTrue(dark_prof.allow_stillness)

        script = {
            "scene_id": "sc_test",
            "location_id": "CouncilChamber",
            "characters": ["rosery", "kordian"],
            "audience_knows_before": ["edict_signed"],
            "character_knowledge": {"kordian": ["edict_signed"], "rosery": []},
            "beats": [
                {"purpose": "Opening tension", "speaker": "rosery", "listener": "kordian", "dialogue": "What happened?", "start_emotion": "hopeful", "end_emotion": "tense", "subtext": "doubt", "pause_sec": 0.6},
                {"purpose": "Reveal decree", "speaker": "kordian", "listener": "rosery", "dialogue": "The border is sealed.", "reveal": "border_sealed", "start_emotion": "tense", "end_emotion": "grief"},
            ],
        }
        intent = build_scene_intent(script, dark_prof)
        self.assertEqual(intent.starting_emotion, "hopeful")
        self.assertEqual(intent.ending_emotion, "grief")
        self.assertEqual(intent.revealed_during_scene, ["border_sealed"])
        self.assertEqual(len(intent.emotional_beats), 2)

        # Rig capability conflict arbitration (never silently fail jaw-only rig)
        acting = direct_scene_acting(intent, dark_prof, rig_capabilities_by_char={"kordian": {"facial_capability": "jaw_bone_only"}})
        self.assertGreater(len(acting["conflicts"]), 0)
        self.assertEqual(acting["conflicts"][0]["resolution"], "posture_and_gaze_subtext")

        c_dur = resolve_creative_conflict("dialogue_duration_conflict", "Shot shorter than audio", preferred_option="trim_audio", fallback_option="expand_shot")
        self.assertEqual(c_dur["resolution"], "expand_shot_duration_to_audio")

    def test_restraint_candidates_orchestrator_memory_and_multipart(self):
        prof = ProductionDirectionProfile.from_preset("prod_a", "dark_political_fantasy")
        rest = apply_artistic_restraint({"camera_shake": 0.8, "effects_density": 0.9, "fog_density": 0.2, "force_dramatic_music": True}, prof, beat_emotion="quiet")
        self.assertLessEqual(rest["controls"]["camera_shake"], prof.max_camera_shake)
        self.assertLessEqual(rest["controls"]["effects_density"], 0.30)
        self.assertFalse(rest["controls"]["force_dramatic_music"])

        # Institutional rejection chooses wide scale candidate & static stillness
        df = DirectorForge(prof, production_id="prod_a")
        bundle = df.direct_scene(
            {
                "scene_id": "sc_reject",
                "location_id": "GrandHall",
                "purpose": "Institutional rejection",
                "characters": ["petitioner", "judge"],
                "beats": [{"kind": "wide", "purpose": "Small petitioner before bench", "subject": "petitioner", "pause_sec": 0.8, "start_emotion": "hopeful", "end_emotion": "grief"}],
            },
            institutional_scale=True,
        )
        self.assertEqual(bundle["shot_plan"]["shots"][0].camera_movement, "static")

        rev = review_against_intent(bundle, audio_present=True, grounding_ok=True)
        self.assertTrue(rev["technical_passed"])
        wb = director_workbench_snapshot(df, bundle, rev)
        self.assertEqual(wb["profile_preset"], "dark_political_fantasy")

        # Learning rule requires >= 2 repeated corrections, scoped to production
        r1 = df.memory.record_correction("prod_a", "lighting", "shadow_contrast", 0.72)
        self.assertFalse(r1["promoted"])
        r2 = df.memory.record_correction("prod_a", "lighting", "shadow_contrast", 0.72)
        self.assertTrue(r2["promoted"])
        self.assertEqual(df.memory.get_rules("unrelated_prod"), {})

        # Multipart vs full-episode boundaries
        ep = EpisodeSpec("ep1", 1, "Ep1", parts=[PartSpec("p1", 1), PartSpec("p2", 2)])
        b_full = df.direct_episode_boundaries(ep, full_episode_mode=True)
        self.assertFalse(any(x["include_part_title"] for x in b_full))


if __name__ == "__main__":
    unittest.main()
