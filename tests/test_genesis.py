"""Tests for Atelier Genesis Universal Production Engine."""
import json
import tempfile
import unittest
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

from director.equalization import (
    classify_quality_gates,
    discover_capabilities,
    evaluate_cross_model_trials,
    prepare_cross_model_trial_package,
    validate_no_silent_bypass,
)
from director.genesis import GENESIS_ACTIONS, VERSION_V2, compile_universal_scene
from director.score import Invalid
from forge.radawn_urban import build_radawn_district_plan
from production.letter_score import DATA, read
from studio.knowledge_library import KnowledgeCapability, ProductionKnowledgeLibrary
from studio.physical_validator import validate_mesh_penetration, validate_shoe_grounding
from studio.semantic_world import SemanticCharacter, SemanticObject, SemanticWorld


class GenesisEngineTests(unittest.TestCase):
    def _base_world(self):
        return SemanticWorld(
            objects=[
                SemanticObject("RoomWall", "architecture", (0.0, 1.0, 0.0), (0.4, 2.2, 2.5), walkable=False, occludes=True),
                SemanticObject("Chair_1", "seat", (2.2, 1.5, 0.0), (0.55, 0.55, 0.90), seating_surface={"z": 0.45, "normal": (0, 0, 1)}),
                SemanticObject("Table_1", "table", (-1.0, 1.5, 0.0), (1.2, 0.8, 0.78)),
                SemanticObject("Scroll_1", "prop", (-1.0, 1.5, 0.78), (0.24, 0.12, 0.06), occludes=False),
            ],
            characters=[
                SemanticCharacter("ActorA", position=(-2.0, -1.0, 0.0), facing_deg=0.0),
                SemanticCharacter("ActorB", position=(1.2, 0.4, 0.0), facing_deg=-90.0),
            ],
        )

    def test_v1_backward_compatibility(self):
        recipe = read(DATA / "score.json")
        bindings = read(DATA / "bindings.json")
        plan = compile_universal_scene(recipe, bindings=bindings)
        self.assertEqual(plan.version, "atelier.performance/1")
        self.assertGreater(len(plan.cues), 0)

    def test_universal_gaze_and_path(self):
        world = self._base_world()
        gaze = world.solve_gaze_angles("ActorA", "ActorB")
        self.assertIsNotNone(gaze)
        self.assertGreater(gaze["distance_m"], 2.0)
        pts = world.walkable_path((-2.0, -1.0), (2.2, 1.5))
        self.assertGreaterEqual(len(pts), 2)

    def test_enter_and_sit_different_room(self):
        world = self._base_world()
        plan = compile_universal_scene(
            {"version": VERSION_V2, "fps": 24, "frames": 72, "intentions": [{"intent": "enter_and_sit", "actor": "ActorA", "target": "Chair_1", "start": 1, "end": 72}]},
            world,
        )
        actions = [c.action for c in plan.cues]
        self.assertIn("walk", actions)
        self.assertIn("sit", actions)
        self.assertTrue(any(t["event"] == "sit" for t in plan.world_transitions))

    def test_object_exchange_neither_holds(self):
        world = self._base_world()
        plan = compile_universal_scene(
            {"version": VERSION_V2, "fps": 24, "frames": 96, "intentions": [{"intent": "exchange_object", "actor": "ActorA", "receiver": "ActorB", "target": "Scroll_1", "place_target": "Table_1", "start": 1, "end": 96}]},
            world,
        )
        events = [t["event"] for t in plan.world_transitions]
        self.assertEqual(events, ["walk", "pick_up", "carry", "transfer", "place"])

    def test_outdoor_notice_while_walking(self):
        world = self._base_world()
        plan = compile_universal_scene(
            {"version": VERSION_V2, "fps": 24, "frames": 60, "intentions": [{"intent": "notice_in_passing", "actor": "ActorA", "target": "ActorB", "destination": (0.0, 4.0, 0.0), "start": 1, "end": 60}]},
            world,
        )
        self.assertTrue(any(k.startswith("ActorA:notice:") for k in plan.resolved_gaze))

    def test_silent_emotional_reaction(self):
        world = self._base_world()
        plan = compile_universal_scene(
            {"version": VERSION_V2, "fps": 24, "frames": 48, "intentions": [{"intent": "silent_reaction", "actor": "ActorA", "target": "Scroll_1", "emotion": "concern", "start": 1, "end": 48}]},
            world,
        )
        self.assertFalse(any(c.action == "speak" for c in plan.cues))
        self.assertTrue(any(c.action == "express" for c in plan.cues))

    def test_populated_market_background_actors(self):
        world = self._base_world()
        plan = compile_universal_scene(
            {
                "version": VERSION_V2, "fps": 24, "frames": 60,
                "intentions": [
                    {"intent": "background_stroll", "actor": "ActorA", "target": "North", "destination": (0.0, 6.0, 0.0), "start": 1, "end": 60},
                    {"intent": "background_stroll", "actor": "ActorB", "target": "South", "destination": (0.0, -4.0, 0.0), "start": 1, "end": 60},
                ],
            },
            world,
        )
        self.assertEqual(len(plan.resolved_paths), 2)

    def test_mesh_physical_validation(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0, 0, 0))
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0, 0, 0.2))
        shoe = bpy.context.active_object
        rep = validate_shoe_grounding(scene, None, [shoe], [1], tolerance_m=0.05)
        self.assertTrue(rep["passed"])
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0.1, 0.1, 0.2))
        other = bpy.context.active_object
        pen = validate_mesh_penetration(scene, shoe, other, 1)
        self.assertTrue(pen["has_penetration"])

    def test_knowledge_library_rejects_unverified(self):
        with tempfile.TemporaryDirectory() as td:
            lib = ProductionKnowledgeLibrary(Path(td) / "reg.json")
            self.assertGreaterEqual(len(lib.list_capabilities()), 5)
            with self.assertRaises(ValueError):
                lib.promote(KnowledgeCapability("bad", "1.0", "x", [], [], [], ["t1"], provenance="p", verified=False))

    def test_radawn_urban_ward_plan(self):
        plan = build_radawn_district_plan(seed=11, ward="market_ward")
        self.assertGreater(len(plan["buildings"]), 6)
        self.assertGreater(len(plan["props"]), 2)
        self.assertFalse(any("slavic" in str(v).lower() for v in plan.values()))

    def test_equalization_and_trial_package(self):
        caps = discover_capabilities()
        self.assertEqual(caps["primary_delivery"]["width"], 1920)
        self.assertEqual(caps["primary_delivery"]["height"], 1080)
        self.assertTrue(set(GENESIS_ACTIONS).issubset(set(caps["actions"])))

        gates = classify_quality_gates(
            technical_report={"passed": True},
            physical_report={"passed": True},
            generalization_passed=True,
            cross_model_status="pending",
            artistic_approved=False,
        )
        self.assertTrue(gates["technical_correctness"])
        self.assertFalse(gates["ready_for_final_release"])

        with tempfile.TemporaryDirectory() as td:
            pkg = prepare_cross_model_trial_package(td)
            self.assertIn("Astra", pkg["packages"])
            self.assertIn("Hydrogen", pkg["packages"])
            ev = evaluate_cross_model_trials([{"operator": "Hydrogen", "execution": {"score": {"fingerprint": "a"}, "dependencies": {}, "seconds": 1, "state": "ok"}, "brief_sha256": "x", "interventions": 0, "custom_lines": 0}, {"operator": "Astra", "execution": None}])
            self.assertEqual(ev["status"], "pending")


if __name__ == "__main__":
    unittest.main()
