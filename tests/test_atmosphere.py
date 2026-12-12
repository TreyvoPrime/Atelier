import unittest
from pathlib import Path

from engine.spec import read
from studio.atmosphere import apply, direct, resolve


class AtmosphereTests(unittest.TestCase):
    def test_direction(self):
        self.assertEqual(direct("overcast city with wet streets and muted lighting"),
                         {"preset":"overcast","wet":.72,"exposure":-.25})
        with self.assertRaises(ValueError):
            direct("Change the buildings")
        with self.assertRaises(ValueError):
            resolve({"fog":float("nan")})

    def test_presets_and_transition(self):
        import bpy

        try:
            for name in read("cinematography/atmosphere.json"):
                with self.subTest(preset=name):
                    bpy.ops.wm.read_factory_settings(use_empty=True)
                    scene = bpy.context.scene
                    scene.render.engine = "BLENDER_EEVEE_NEXT"
                    apply(scene,{"preset":name,"transition":{"frame":20,"to":{"wet":.5,"wind":2}}},Path("."))
                    scene.frame_set(20)
                    self.assertAlmostEqual(scene["atmosphere_wind"],2)
                    self.assertTrue(scene.node_tree.nodes.get("Exposure"))
                    self.assertTrue(scene.objects.get("Atmosphere Key"))
        finally:
            bpy.ops.wm.read_factory_settings(use_empty=True)
