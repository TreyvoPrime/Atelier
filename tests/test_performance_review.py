import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from engine.spec import digest
from studio.performance_review import check_sources, check_speech, inspect_sequence


class Evidence(unittest.TestCase):
    def test_revisions(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "part.fbx"
            path.write_bytes(b"revision 1")
            records = [{"file": path.name, "sha256": digest(path)}]
            self.assertEqual(check_sources(d, records), [])
            path.write_bytes(b"revision 2")
            self.assertEqual(check_sources(d, records)[0][1], "revision_changed")
            path.unlink()
            self.assertEqual(check_sources(d, records)[0][1], "missing_source")

    def test_jaw(self):
        track = {"timeline": [{"frame": 7, "jawOpen": 0.6}]}
        self.assertFalse(check_speech(track, {7: 0.6}))
        self.assertTrue(check_speech(track, {8: 0.6}))
        self.assertTrue(check_speech(track, {7: 0}))

    def test_media(self):
        with TemporaryDirectory() as d:
            a = Path(d) / "a.png"
            b = Path(d) / "b.png"
            Image.new("RGB", (16, 9), "red").save(a)
            Image.new("RGB", (16, 9), "blue").save(b)
            self.assertEqual(inspect_sequence([a, b], (16, 9), cuts=[2])["issues"], [])
            result = inspect_sequence(
                [a, b, b, b, Path(d) / "absent"], (16, 9), hold_limit=2
            )
            self.assertEqual(
                result["issues"],
                [
                    (2, "unexpected_cut"),
                    (4, "frozen_frame_run"),
                    (5, "unreadable_frame"),
                ],
            )
            Image.new("RGB", (9, 16), "black").save(a)
            self.assertEqual(len(inspect_sequence([a], (16, 9))["issues"]), 2)

    def test_second_camera(self):
        import bpy

        from studio.inspector import inspect_camera_path_obstructions

        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = bpy.context.scene
        s.frame_end = 6
        for f in (1, 4):
            bpy.ops.object.camera_add(location=(f, 0, 1))
            c = bpy.context.object
            s.timeline_markers.new(str(f), frame=f).camera = c
        bpy.ops.mesh.primitive_cube_add(size=0.08, location=(4, 0, 0.8))
        s.frame_set(1)
        results = inspect_camera_path_obstructions(s)
        self.assertEqual([r["frame"] for r in results], [4, 5, 6])
        self.assertEqual(s.frame_current, 1)

    def test_black_preview_cannot_pass(self):
        import bpy

        from studio.inspector import inspect_stage

        bpy.ops.wm.read_factory_settings(use_empty=True)
        with TemporaryDirectory() as d:
            path = Path(d) / "black.png"
            Image.new("RGB", (160, 90), "black").save(path)
            report = inspect_stage(bpy.context.scene, [path], quality="preview")
            self.assertIn(
                "severe_underexposure", [i["check"] for i in report["blocking_defects"]]
            )

    def test_bad_kit_geometry(self):
        from studio.kit_stage import qualify

        for dims in ((1, 2, 0), (1, 2, float("nan")), (1, 2)):
            with self.assertRaises(ValueError):
                qualify([("wall", (0, 0, 0), dims, 0)])
        self.assertEqual(len(qualify(iter([("wall", (0, 0, 0), (2, 1, 3), 90)]))), 1)

    def test_performance_hold_remains_blocking(self):
        from studio.execution import blockers

        report = {
            "technical_validation": {"passed": True},
            "passed": False,
            "blocking_defects": [{"check": "performance_review"}],
        }
        self.assertEqual(blockers(report), ["performance_review"])
        report["blocking_defects"] = []
        self.assertTrue(blockers(report))
