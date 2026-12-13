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

    def test_seeded_particle_field_and_local_fog(self):
        import bpy
        for recipe in ({"particle_extent": [1, 0, 2]}, {"seed": True},
                       {"particle_count": -1}, {"layered_fog": "yes"}):
            with self.assertRaises(ValueError):
                resolve(recipe)

        def sample():
            bpy.ops.wm.read_factory_settings(use_empty=True)
            scene = bpy.context.scene
            scene.render.engine = "BLENDER_EEVEE_NEXT"
            recipe = dict(quality="draft", particle="petals", particle_count=29,
                          particle_extent=[4, 7, 2], seed=13, origin=[1, 2, 3],
                          fog=.025, fog_extent=[4, 5, 6], layered_fog=True)
            apply(scene, recipe, Path("."))
            bands = sorted((obj for obj in scene.objects if obj.name.startswith("petals band")),
                           key=lambda obj: obj.name)
            self.assertEqual(sum(len(obj.data.polygons) for obj in bands), 29)
            self.assertEqual(tuple(scene.objects["Low atmosphere"].dimensions), (4, 5, 6))
            fog = scene.objects["Low atmosphere"].active_material.node_tree
            self.assertFalse(fog.nodes["Material Output"].inputs["Surface"].is_linked)
            self.assertTrue(fog.nodes["Material Output"].inputs["Volume"].is_linked)
            scene.frame_set(3)
            early = [obj.location.z for obj in bands]
            scene.frame_set(30)
            later = [obj.location.z for obj in bands]
            self.assertNotEqual(early, later)
            self.assertTrue(all(3 < z < 5.09 for z in early + later))
            return later

        try:
            self.assertEqual(sample(), sample())
        finally:
            bpy.ops.wm.read_factory_settings(use_empty=True)
