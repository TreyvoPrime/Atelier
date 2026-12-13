import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from studio.direction import revise, shot_camera, shot_ranges


def example():
    shot = dict(id="one", seconds=1, lens=50, movement="static", transition="cut",
                subject="actor", eye=[0,-4,1], aim=[0,0,1])
    return dict(scene="test", fps=12, blocking={"actor":{}}, shots=[shot],
                audio=[dict(shot="one", file="line.wav")])


class Director(unittest.TestCase):
    def test_revision(self):
        base = example()
        draft = revise(base, "one", duplicate="two", index=0, changes={"seconds":.5})
        edited = revise(draft, "two", changes={"lens":85})
        self.assertEqual(base, example())
        self.assertEqual(edited["shots"][1], base["shots"][0])
        self.assertEqual(edited["audio"], base["audio"])
        self.assertEqual(draft["shots"][0]["lens"], 50)
        self.assertEqual([(a,b) for _,a,b in shot_ranges(edited)], [(1,6),(7,18)])
        for changes in ({"near":1001}, {"sensor":0}, {"anchor":"head"}, {"focus":-1}):
            with self.assertRaises(ValueError):
                revise(base, "one", changes=changes)
        with self.assertRaises(ValueError):
            revise(base, "one", duplicate="one")

    def test_blender_recovery(self):
        import bpy
        from studio.cinema import bind_shots
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        actor = bpy.data.objects.new("actor", None)
        scene.collection.objects.link(actor)
        actor.keyframe_insert("location", frame=1)
        actor.location.x = 2
        actor.keyframe_insert("location", frame=12)
        plan = revise(example(), "one", duplicate="two", changes=dict(
            projection="ORTHO", ortho_scale=3, shift_y=.1, aperture=4, focus=3, focus_shift=1))
        bind_shots(scene, plan)
        shot_camera(scene, "one").name = "Creator renamed"
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp)/"test.blend")
            bpy.ops.wm.save_as_mainfile(filepath=path)
            bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
            scene = bpy.context.scene
            self.assertEqual(json.loads(scene["director_plan"]), plan)
            for frame, key in [(1,"one"), (12,"one"), (13,"two"), (24,"two")]:
                scene.frame_set(frame)
                camera = shot_camera(scene, key)
                self.assertEqual(scene.camera, camera)
                self.assertAlmostEqual(camera.location.x, scene.objects["actor"].location.x)
            self.assertEqual(camera.data.type, "ORTHO")
            self.assertAlmostEqual(camera.data.dof.focus_distance, 4)
            self.assertEqual(camera["start_frame"], 13)
            self.assertEqual(camera.data.lens, 50)
            bpy.ops.wm.read_factory_settings(use_empty=True)
