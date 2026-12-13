"""Automated tests for StoryForge Cinematic Anime Production Architecture."""
from pathlib import Path
import tempfile
import unittest

import bpy

from storyforge import (
    CanonicalCharacter,
    CharacterCanonRegistry,
    CinematographyDirector,
    ContinuityTracker,
    CreatureEntity,
    EpisodeSpec,
    IterationPipelineRunner,
    PartSpec,
    PostDeliveryConfig,
    ProductionHierarchy,
    ProductionResourceTracker,
    PronunciationDictionary,
    ReviewCanonRegistry,
    SeasonSpec,
    SeriesSpec,
    SupernaturalCreatureDirector,
    WorldCivilizationEngine,
    audit_continuity,
    direct_character_performance,
    inspect_scene_aware_quality,
    parse_script_to_plan,
    prepare_post_delivery,
    reframe_camera_for_aspect,
)
from rigging import generate_humanoid_skeleton, apply_semantic_skin_weights, setup_facial_rig


class StoryForgeArchitectureTests(unittest.TestCase):
    def test_hierarchy_parts_and_reframing(self):
        with tempfile.TemporaryDirectory() as td:
            hier = ProductionHierarchy(root_dir=td)
            sc1 = parse_script_to_plan(
                [
                    {"kind": "establish", "purpose": "Open over plaza", "location_id": "Radawn"},
                    {"kind": "ots", "speaker": "rosery", "listener": "kordian", "dialogue": "Stay sharp."},
                ],
                scene_id="s1",
            )
            ep = EpisodeSpec(
                episode_id="ep1",
                episode_number=1,
                title="Test Episode",
                parts=[PartSpec("p1", 1, scenes=[sc1], delivery_format="vertical_social")],
            )
            ser = SeriesSpec("ser1", "Chronicle", seasons=[SeasonSpec("sn1", 1, episodes=[ep])], voice_assignments={"rosery": "v1"})
            hier.register_series(ser)
            plans = hier.build_part_and_episode_plans("ser1", "ep1")
            self.assertEqual(len(plans["parts"]), 1)
            self.assertGreater(len(plans["full_episode"]["shots"]), 0)
            v_eye = plans["parts"][0]["shots"][0]["reframed"]["eye"]
            w_eye = plans["full_episode"]["shots"][0]["reframed"]["eye"]
            # Vertical framing intentionally pulls back rather than naive crop
            self.assertNotEqual(v_eye, w_eye)

            saved = hier.save_series("ser1")
            self.assertTrue(Path(saved).is_file())
            _, loaded = ProductionHierarchy.load_series(saved, root_dir=td)
            self.assertEqual(loaded.series_id, "ser1")

    def test_review_canon_locks_and_selective_invalidation(self):
        rev = ReviewCanonRegistry()
        rev.submit_draft("character", "rosery", {"coat": "crimson"})
        rev.approve_canon("character", "rosery", lock=True, reviewer="director")
        with self.assertRaises(PermissionError):
            rev.submit_draft("character", "rosery", {"coat": "blue"})

        dirty = rev.dependency_invalidate(
            {"rosery": "d2", "plaza": "d1"},
            {"shot_1": {"rosery": "d1", "plaza": "d1"}, "shot_2": {"plaza": "d1"}},
        )
        self.assertEqual(dirty, ["shot_1"])

    def test_continuity_contradiction_detection(self):
        ct = ContinuityTracker("ser1")
        ct.record_state(
            part_id="p1", scene_id="sc1", shot_id="sh1", location_id="Radawn",
            architecture_digest="archA", weather="clear",
            characters={"rosery": {"costume": "coat", "accessories": ["brooch"], "voice_id": "v1", "position": [0, 0, 0]}},
            delivered_dialogue_ids=["line1"],
        )
        ct.record_state(
            part_id="p1", scene_id="sc1", shot_id="sh2", location_id="Radawn",
            architecture_digest="archB", weather="rain",
            characters={"rosery": {"costume": "gown", "accessories": [], "voice_id": "v2", "position": [10, 0, 0]}},
            delivered_dialogue_ids=["line1"],
        )
        audit = audit_continuity(ct.snapshots)
        self.assertFalse(audit["passed"])
        codes = {c["type"] for c in audit["contradictions"]}
        self.assertTrue({"building_architecture_drift", "duplicate_dialogue_line", "unexpected_weather_jump", "costume_changed_unexplained", "accessory_disappeared", "character_teleportation", "voice_id_changed"}.issubset(codes))

    def test_world_civilization_pronunciation_creature_and_performance(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pd = PronunciationDictionary({"Radawn": "Rah-dawn"})
        self.assertEqual(pd.normalize_for_tts("Welcome to Radawn"), "Welcome to Rah-dawn")

        w_eng = WorldCivilizationEngine("ser1")
        cap = w_eng.build_settlement(country="Valen", settlement_id="Radawn", tier="capital_prosperous")
        ham = w_eng.build_settlement(country="Valen", settlement_id="Lakstin", tier="rural_hamlet")
        self.assertGreater(len(cap["npcs"]), len(ham["npcs"]))

        reg = CharacterCanonRegistry()
        canon_entry = reg.register(CanonicalCharacter("rosery", "Rosery", voice_id="v_r", accessories=["rose_pin"]), approve=True)
        self.assertEqual(canon_entry["character"].status, "approved_canon")

        # Supernatural creature separation
        cr = SupernaturalCreatureDirector().spawn_and_rig(CreatureEntity("veridian", "spirit", "bird", vfx_enabled=True))
        self.assertTrue(cr["supported"])
        self.assertGreater(len(cr["vfx_objects"]), 0)

        # Speaker + Listener performance & scene-aware quality
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.14, location=(0, 0, 1.55))
        head = bpy.context.active_object
        sp_arm = generate_humanoid_skeleton([head], name="SpArm", tier="preview")
        ls_arm = generate_humanoid_skeleton(name="LsArm", tier="preview")
        apply_semantic_skin_weights([head], sp_arm)
        setup_facial_rig([head], sp_arm)
        perf = direct_character_performance(sp_arm, [head], listener_arm=ls_arm, transcript="Calm dialogue")
        self.assertIsNotNone(perf["listener"])

        prepare_post_delivery(bpy.context.scene, PostDeliveryConfig(profile_name="vertical_social", width=1080, height=1920, fps=24))
        q_ok = inspect_scene_aware_quality(pacing_type="dialogue", measured_motion_score=0.02, audio_present=True)
        self.assertTrue(q_ok["passed"])
        q_bad = inspect_scene_aware_quality(pacing_type="dialogue", measured_motion_score=0.02, audio_present=False)
        self.assertFalse(q_bad["passed"])

        # Iteration Forge never auto-approves failed gate
        it_fail = IterationPipelineRunner("proj_x").run_stages(lambda st: {"passed": False})
        self.assertFalse(it_fail["approved"])


if __name__ == "__main__":
    unittest.main()
