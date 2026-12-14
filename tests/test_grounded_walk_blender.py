"""Real Blender test on a synthetic armature. Never imports production assets."""
import json
import os
from pathlib import Path
import unittest

import bpy

from rigging.performance_rig import LocomotionSolver


class GroundedWalkBlenderTest(unittest.TestCase):
    def test_synthetic_walk(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.frame_start, scene.frame_end = 1, 121
        scene.render.fps = 24
        bpy.ops.mesh.primitive_plane_add(size=12)
        bpy.context.object.name = "Synthetic floor"
        arm = bpy.data.armatures.new("Synthetic skeleton")
        rig = bpy.data.objects.new("Synthetic actor", arm)
        scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        pelvis = arm.edit_bones.new("pelvis")
        pelvis.head, pelvis.tail = (0, 0, 0.89), (0, 0, 1.10)
        for side, x in (("L", -0.11), ("R", 0.11)):
            thigh = arm.edit_bones.new("thigh." + side)
            thigh.head, thigh.tail = (x, 0, 0.89), (x, -0.08, 0.50)
            thigh.parent = pelvis
            shin = arm.edit_bones.new("shin." + side)
            shin.head, shin.tail = thigh.tail, (x, 0, 0.10)
            shin.parent = thigh
            foot = arm.edit_bones.new("foot." + side)
            foot.head, foot.tail = shin.tail, (x, -0.16, 0.05)
            foot.parent = shin
        bpy.ops.object.mode_set(mode="OBJECT")
        rig["foot_bindings"] = json.dumps({"L": "foot.L", "R": "foot.R"})
        scene.frame_set(1)
        bpy.context.view_layer.update()
        solver = LocomotionSolver(rig, profile="reserved")
        tracking = solver.bake_grounded_walk(
            start_frame=1, end_frame=121, travel=(0.0, -0.8, 0.0),
            step_m=0.20, clearance_m=0.05, ramp=0.15,
        )
        samples = []
        for f in range(1, 122):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            samples.append({
                "frame": f,
                "root": list(rig.matrix_world.translation),
                "ankles": {s: list(rig.matrix_world @ rig.pose.bones["foot." + s].head)
                           for s in ("L", "R")},
            })
        metrics = {"blender": bpy.app.version_string, "fps": 24,
                   "max_ankle_target_error_m": tracking, "samples": samples,
                   "scope": "synthetic skeleton, no skinned mesh or visual approval"}
        path = os.environ.get("ATELIER_REVIEW_METRICS")
        if path:
            Path(path).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        self.assertLessEqual(tracking, 0.005)
        self.assertAlmostEqual(samples[-1]["root"][1] - samples[0]["root"][1],
                               -0.8, places=4)


if __name__ == "__main__":
    unittest.main()
