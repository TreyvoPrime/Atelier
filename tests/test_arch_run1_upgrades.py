"""Mathematical, orchestration, and camera-sightline verification tests (Run #1)."""
import unittest
import sys
import types

if "bpy" not in sys.modules:
    bpy_stub = types.ModuleType("bpy")
    bpy_stub.data = types.SimpleNamespace(materials=[], objects=[], images=[], actions=[])
    bpy_stub.ops = types.SimpleNamespace()
    bpy_stub.context = types.SimpleNamespace(scene=None)
    sys.modules["bpy"] = bpy_stub
if "bmesh" not in sys.modules:
    sys.modules["bmesh"] = types.ModuleType("bmesh")
if "bpy_extras" not in sys.modules:
    be = types.ModuleType("bpy_extras")
    be_ou = types.ModuleType("bpy_extras.object_utils")
    be_ou.world_to_camera_view = lambda *_a, **_kw: (0.5, 0.5, 1.0)
    sys.modules["bpy_extras"] = be
    sys.modules["bpy_extras.object_utils"] = be_ou
if "mathutils" not in sys.modules:
    mu_stub = types.ModuleType("mathutils")
    class _Vec:
        def __init__(self, v=(0, 0, 0)):
            self.x, self.y, self.z = float(v[0]), float(v[1]), float(v[2])
        def __sub__(self, o): return _Vec((self.x - o.x, self.y - o.y, self.z - o.z))
        @property
        def length(self): return (self.x**2 + self.y**2 + self.z**2) ** 0.5
        def normalized(self):
            l = self.length or 1.0
            return _Vec((self.x / l, self.y / l, self.z / l))
    mu_stub.Vector = _Vec
    mu_stub.Matrix = object
    mu_stub.Euler = object
    mu_stub.Quaternion = object
    sys.modules["mathutils"] = mu_stub


from director.core import discover_studio_forges, get_subsystem_manifest, EmotionalBeat
from director.genesis import GENESIS_ACTIONS, compile_universal_scene
from director.orchestrator import CameraCandidateEvaluator, evaluate_camera_terrain_clearance
from studio.semantic_world import SemanticCharacter, SemanticWorld
from studio.temporal_sculpting import (
    compute_damped_recoil_curve,
    compute_hit_stop_time_map,
    compute_smear_stretch_factor,
)


class TestArchRun1Upgrades(unittest.TestCase):
    def test_subsystem_manifest_and_forge_discovery(self):
        forges = discover_studio_forges()
        for key in (
            "genesis_usc",
            "temporal_sculpting",
            "render_bridge",
            "cel_shading",
            "cinema_ai_manifest",
        ):
            self.assertIn(key, forges)
        self.assertTrue(forges["genesis_usc"]["available"])
        self.assertTrue(forges["temporal_sculpting"]["available"])
        # Nonexistent planned standalones must remain False
        self.assertFalse(forges["lore_forge_standalone"]["available"])
        self.assertFalse(forges["life_forge_standalone"]["available"])

        manifest = get_subsystem_manifest()
        self.assertEqual(len(manifest["pillars"]), 5)
        self.assertIn("orchestration_usc", manifest["subsystems"])
        self.assertIn("genesis_genome", manifest["subsystems"])
        self.assertIn("virtosi_qualification", manifest["subsystems"])

    def test_hit_stop_time_map_monotonic_and_hold_plateau(self):
        tmap = compute_hit_stop_time_map(total_frames=48, impact_frame=18, hit_stop_frames=4, stepped_cadence=2)
        self.assertEqual(len(tmap), 48)
        self.assertEqual(tmap[1], 1.0)
        self.assertEqual(tmap[48], 48.0)
        # Exact hold plateau on [18..22]
        for f in range(18, 23):
            self.assertEqual(tmap[f], 18.0)
        # Monotonically non-decreasing across entire range
        vals = [tmap[f] for f in range(1, 49)]
        self.assertEqual(vals, sorted(vals))

    def test_damped_recoil_and_smear_math(self):
        curve = compute_damped_recoil_curve(range(1, 37), impact_frame=10, impulse_vec=(0.0, 2.0, 0.4))
        for row in curve[:10]:
            self.assertEqual(row["displacement"], (0.0, 0.0, 0.0))
            self.assertEqual(row["envelope"], 0.0)
        envs = [row["envelope"] for row in curve[10:]]
        self.assertTrue(all(envs[i] >= envs[i + 1] for i in range(len(envs) - 1)))
        self.assertLess(envs[-1], envs[0])

        idle_smear = compute_smear_stretch_factor((1.0, 0.5, 0.0), threshold_speed=4.0)
        self.assertFalse(idle_smear["active"])
        self.assertEqual(idle_smear["stretch"], 1.0)

        fast_smear = compute_smear_stretch_factor((18.0, 0.0, 0.0), max_stretch=2.2, threshold_speed=4.0)
        self.assertTrue(fast_smear["active"])
        self.assertLessEqual(fast_smear["stretch"], 2.2)
        self.assertGreater(fast_smear["stretch"], 1.0)
        self.assertAlmostEqual(fast_smear["axis"][0], 1.0, places=5)

    def test_genesis_sakuga_clash_intent_compilation(self):
        for action in ("dash", "strike", "parry", "clash", "recoil", "hit_stop"):
            self.assertIn(action, GENESIS_ACTIONS)
        world = SemanticWorld(
            characters=[
                SemanticCharacter("hero", position=(0.0, 0.0, 0.0), rig_capabilities={"armature": True, "hands": True, "head": True}),
                SemanticCharacter("rival", position=(3.0, 0.0, 0.0), rig_capabilities={"armature": True, "hands": True, "head": True}),
            ],
            objects=[],
        )
        spec = {
            "version": "atelier.genesis/2",
            "fps": 24,
            "frames": 48,
            "intentions": [
                {
                    "intent": "sakuga_clash",
                    "actor": "hero",
                    "defender": "rival",
                    "start": 1,
                    "end": 48,
                    "destination": (2.2, 0.0, 0.0),
                    "hit_stop_frames": 4,
                }
            ],
        }
        plan = compile_universal_scene(spec, world=world)
        actions = [c.action for c in plan.cues]
        self.assertIn("dash", actions)
        self.assertIn("strike", actions)
        self.assertIn("hit_stop", actions)
        self.assertIn("clash", actions)
        self.assertIn("recoil", actions)
        self.assertTrue(any(t["event"] == "hit_stop" for t in plan.world_transitions))

    def test_terrain_sightline_and_sakuga_camera_candidates(self):
        # Ridge blocking low-angle cameras at y = -2.0
        ridge = lambda x, y: 1.2 if (-2.6 <= y <= -1.6) else 0.0
        clr_blocked = evaluate_camera_terrain_clearance([0.0, -3.1, 0.72], [0.0, 0.0, 1.35], terrain_height_fn=ridge)
        self.assertFalse(clr_blocked["occlusion_free"])
        self.assertLess(clr_blocked["min_ray_clearance_m"], 0.35)

        beat = EmotionalBeat(
            beat_id="b_clash",
            purpose="clash",
            start_emotion="combat",
            end_emotion="supernatural_climax",
            camera_emphasis="medium",
            duration_sec=2.0,
        )
        cands = CameraCandidateEvaluator.generate_candidates(beat, terrain_height_fn=ridge)
        ids = {c["candidate_id"]: c for c in cands}
        self.assertIn("candidate_sakuga_low_dutch", ids)
        self.assertIn("candidate_impact_snap", ids)
        self.assertFalse(ids["candidate_sakuga_low_dutch"]["occlusion_free"])
        self.assertTrue(ids["candidate_impact_snap"]["occlusion_free"])
        self.assertGreater(ids["candidate_impact_snap"]["score"], ids["candidate_sakuga_low_dutch"]["score"])


if __name__ == "__main__":
    unittest.main()
