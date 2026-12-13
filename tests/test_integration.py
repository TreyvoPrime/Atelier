import unittest

from studio.integration import resolve_integration


class IntegrationTests(unittest.TestCase):
    def test_override_precedence(self):
        settings = resolve_integration(
            {"integration": {"physical_mix": 0.67}},
            {"integration": {"physical_mix": 0.75}},
        )
        self.assertEqual(settings["physical_mix"], 0.75)
        self.assertTrue(settings["enabled"])

    def test_invalid_controls(self):
        for value in (
            {"ground_search": -1},
            {"enabled": 1},
            {"physical_mix": float("nan")},
            {"unknown": True},
        ):
            with self.assertRaises(ValueError):
                resolve_integration({}, {"integration": value})

    def test_local_ground(self):
        import bpy
        from studio.integration import ground

        bpy.ops.wm.read_factory_settings(use_empty=True)
        for z in (0, 3):
            bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, z))
        bpy.context.view_layer.update()
        self.assertAlmostEqual(
            ground(bpy.context.scene, (0, 0, 0.1), 0.45), 0, places=5
        )
        self.assertIsNone(ground(bpy.context.scene, (5, 5, 0.1), 0.45))
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_step_and_wind_on_cached_character(self):
        import bpy
        from engine.spec import ROOT, asset_record
        from geometry.character import import_character
        from production.assets import prepare
        from studio.integration import settle, cloth_motion, contact_report

        record = asset_record("hair-study")
        if not (ROOT / ".cache/assets" / (record["sha256"] + ".glb")).exists():
            self.skipTest("Requires local character cache")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        import_character(prepare(record), record)
        rig = next(o for o in scene.objects if o.type == "ARMATURE")
        for x, z in [(0, -0.15), (0.5, 0.024)]:
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z))
            bpy.context.object.scale = (
                1 if x else 60,
                1 if x else 60,
                0.048 if x else 0.3,
            )
        bpy.context.view_layer.update()
        report = settle(scene, rig, dict(contact_tolerance=0.002, ground_search=0.48))
        self.assertEqual(set(report["feet"]), {"L", "R"})
        self.assertIsNone(report["issue"])
        cloth_motion(scene, rig, {}, 0.5)
        bone = rig.pose.bones["J_Sec_L_SkirtSide1"]
        scene.frame_set(1)
        start = bone.tail.copy()
        scene.frame_set(14)
        self.assertGreater((bone.tail - start).length, 0.0001)
        self.assertIsNone(contact_report(scene, rig, 0.002)["issue"])

        # Exercise the same actor on a clear floor with a two-handed release.
        from studio.contact_motion import bake

        for obj in list(scene.objects):
            if obj.name.startswith("Cube") and obj.location.x > 0.1:
                bpy.data.objects.remove(obj, do_unlink=True)
        rig.rotation_mode = "XYZ"
        rig.rotation_euler.z = 3.14159265
        anchor = bpy.data.objects.new("Book", None)
        scene.collection.objects.link(anchor)
        bpy.context.view_layer.update()
        plan = dict(
            frames=[1, 24],
            travel=[0, -0.25, 0],
            step=0.14,
            carry=dict(
                object="Book",
                width=0.3,
                hands={"L": "J_Bip_L_Hand", "R": "J_Bip_R_Hand"},
                place_frames=[30, 38],
                rest=[0, -0.56, 1.14],
                offset=[0, -0.29, 1.14],
            ),
        )
        self.assertLess(bake(scene, rig, plan), 0.001)
        self.assertLess(rig["wrist_tracking_error_m"], .001)
        scene.frame_set(30)
        position = anchor.location.copy()
        scene.frame_set(38)
        self.assertLess((anchor.location - position).length, 0.0001)
        bpy.ops.wm.read_factory_settings(use_empty=True)
