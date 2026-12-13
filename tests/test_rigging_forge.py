"""Automated unit & integration tests for Rigging Forge 2.0."""
from math import radians
from pathlib import Path
import tempfile
import unittest

import bpy
from mathutils import Vector

from rigging import (
    AccessorySocketSystem,
    EnvironmentalInteractionRig,
    GazeController,
    HandPoseLibrary,
    LocomotionSolver,
    MovementProfile,
    PerformanceLayerBlender,
    RigManifest,
    SecondaryMotionController,
    apply_semantic_skin_weights,
    classify_mesh_regions,
    create_collision_proxies,
    generate_creature_skeleton,
    generate_humanoid_skeleton,
    generate_lipsync_tracks,
    inspect_model,
    inspect_rig,
    iteration_stage_process,
    repair_rig,
    retarget_animation,
    rig_garments,
    rig_hair,
    roundtrip_export_verify,
    setup_facial_rig,
    workbench_summary,
)


def _make_test_humanoid_mesh():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.14, location=(0, 0, 1.55))
    head = bpy.context.active_object
    head.name = "Char_Head"
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.18, depth=0.9, location=(0, 0, 0.90))
    body = bpy.context.active_object
    body.name = "Char_CoatSkirt"
    mat_coat = bpy.data.materials.new("LongCoat_Mat")
    body.data.materials.append(mat_coat)
    return [head, body]


class RiggingForgeTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_inspection_classification_skeleton_weighting_garment_hair(self):
        meshes = _make_test_humanoid_mesh()
        rep = inspect_model(None, meshes)
        self.assertEqual(rep["anatomy"], "humanoid")
        self.assertFalse(rep["has_armature"])
        self.assertIn("generate_new_rig", rep["recommended_actions"])

        reg = classify_mesh_regions(meshes)
        self.assertGreater(reg["region_counts"].get("coat_tails", 0), 0)

        arm = generate_humanoid_skeleton(meshes, tier="standard")
        self.assertIn("pelvis", arm.data.bones)
        self.assertIn("finger_index.01.L", arm.data.bones)
        self.assertIn("pole_elbow.L", arm.data.bones)
        self.assertFalse(arm.data.bones["pole_elbow.L"].use_deform)

        gar = rig_garments(arm, meshes, region_map=reg)
        self.assertIn("coat_tail_B", gar["chains"])
        hair = rig_hair(arm, meshes)
        self.assertIn("hair_back", hair["strands"])
        proxies = create_collision_proxies(arm)
        self.assertIn("Proxy_Pelvis", proxies)

        sw = apply_semantic_skin_weights(meshes, arm, region_map=reg)
        self.assertGreater(sw["bound_vertices"], 50)
        val = inspect_rig(arm, meshes)
        self.assertTrue(val["passed"])
        self.assertEqual(val["metrics"]["arm_skirt_leak_vertices"], 0)
        self.assertEqual(val["metrics"]["over_4_influences"], 0)

    def test_facial_lipsync_gaze_layers_retarget_interaction_manifest(self):
        meshes = _make_test_humanoid_mesh()
        arm = generate_humanoid_skeleton(meshes, tier="standard")
        apply_semantic_skin_weights(meshes, arm)

        fac = setup_facial_rig(meshes, arm)
        self.assertEqual(fac["capability"], "full_morph_hybrid")
        lip = generate_lipsync_tracks(meshes, arm, transcript="Even roses die", start_frame=1, fps=12, emotion="warm")
        self.assertGreater(lip["frames"], 4)

        gaze = GazeController(arm).look_at((0.8, -2.0, 1.6), frame=2)
        self.assertLessEqual(abs(gaze["yaw_rad"]), radians(26.1))

        hand = HandPoseLibrary.apply_pose(arm, side="R", pose_name="hold_paper", frame=2)
        self.assertTrue(hand["detailed_fingers_supported"])

        blender = PerformanceLayerBlender(arm)
        blender.set_layer_pose("upper_body", {"chest": (0.1, 0.0, 0.0)})
        blender.evaluate(frame=2)

        prof = MovementProfile.from_preset("reserved")
        loco = LocomotionSolver(arm, profile=prof).bake_cycle(mode="walk", start_frame=1, end_frame=6)
        self.assertEqual(loco["frames"], 6)

        bpy.ops.mesh.primitive_cube_add(size=0.6, location=(1.0, -0.5, 0.35))
        table = bpy.context.active_object
        bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0.0, 0.0, 1.0))
        letter = bpy.context.active_object
        inter = EnvironmentalInteractionRig(arm)
        inter.attach_prop_to_hand(letter, side="R", frame=2)
        rel = inter.release_prop_to_surface(letter, table, frame=5)
        self.assertGreater(rel["resting_z"], 0.6)

        AccessorySocketSystem(arm).attach(bpy.data.objects.new("Brooch", None), "chest_brooch")
        SecondaryMotionController(arm).bake_frames(1, 6)

        # Target humanoid retargeting test
        arm2 = generate_humanoid_skeleton(meshes, name="TargetRig", height_m=1.9, tier="preview")
        ret = retarget_animation(arm, arm2, frame_range=(1, 4))
        self.assertTrue(ret["success"])

        # Deliberate arm-on-skirt contamination defect & targeted repair verification
        body = meshes[1]
        hand_g = body.vertex_groups.get("hand.L") or body.vertex_groups.new(name="hand.L")
        bpy.context.view_layer.update()
        min_bz = min((body.matrix_world @ v.co).z for v in body.data.vertices)
        for v in body.data.vertices:
            if (body.matrix_world @ v.co).z < min_bz + 0.30:
                hand_g.add([v.index], 0.9, "REPLACE")
        broken = inspect_rig(arm, meshes, run_pose_tests=False)
        self.assertFalse(broken["passed"])
        self.assertGreater(broken["metrics"]["arm_skirt_leak_vertices"], 0)

        fixed = repair_rig(arm, meshes)
        self.assertTrue(fixed["after"]["passed"])
        self.assertEqual(fixed["after"]["metrics"]["arm_skirt_leak_vertices"], 0)

        with tempfile.TemporaryDirectory() as td:
            res = iteration_stage_process("char_test", arm, meshes, stage="precision_polish", manifest_dir=td)
            self.assertTrue(res["manifest_path"])
            loaded_m = RigManifest.load(res["manifest_path"])
            summary = workbench_summary(loaded_m)
            self.assertEqual(summary["asset_id"], "char_test")
            rt = roundtrip_export_verify(arm, meshes, Path(td) / "rt.glb")
            self.assertTrue(rt["passed"])

    def test_creature_skeletons_and_unsupported_rejection(self):
        quad = generate_creature_skeleton("quadruped", scale_m=1.4)
        self.assertTrue(quad["supported"])
        self.assertIn("hind_hock.L", quad["armature"].data.bones)

        bird = generate_creature_skeleton("bird", scale_m=1.1)
        self.assertTrue(bird["supported"])
        self.assertIn("wing_primary_feathers.R", bird["armature"].data.bones)

        bad = generate_creature_skeleton("unsupported")
        self.assertFalse(bad["supported"])


if __name__ == "__main__":
    unittest.main()
