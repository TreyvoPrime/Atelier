import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from engine.spec import read
from studio.world import layout, check_locks
from studio.direction import propose, validate
from studio.edit import stamp


class Cinema(unittest.TestCase):
    def test_locations(self):
        for name in ("lakstin","radawn"):
            spec = read(f"productions/roses/{name}.json")
            a = layout(spec)
            self.assertEqual(a,layout(spec))
            self.assertEqual(a["lots"], layout(spec | {"hour":9})["lots"])
            self.assertGreater(len(a["lots"]),10)
            self.assertEqual(len(a["lots"]),len({lot["id"] for lot in a["lots"]}))

    def test_world_locks(self):
        original = {"id":"home","locks":["seed"],"seed":1}
        with self.assertRaises(ValueError):
            check_locks(original,original | {"seed":3})
        check_locks(original,original | {"hour":8})

    def test_coverage(self):
        brief = read("productions/roses/commons.json")
        plan = propose(brief,read("cinematography/coverage.json"))
        self.assertEqual(plan["shots"][-1]["subject"],"kordian")
        self.assertEqual(plan["shots"][-1]["movement"],"static")
        plan["shots"].append(plan["shots"][0])
        with self.assertRaises(ValueError):
            validate(plan)

    def test_review_invalidation(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            stage = folder/"stage.blend"
            stage.write_bytes(b"revision one")
            token = stamp(folder,{},"animatic")
            self.assertNotEqual(token, stamp(folder,{},"1080p"))
            stage.write_bytes(b"revision two")
            self.assertNotEqual(token, stamp(folder,{},"animatic"))
    def test_timeline(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("Requires FFmpeg")
        import bpy
        from studio.edit import timeline, export_cut
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root/"portable"/"revision"
            out.mkdir(parents=True)
            (root/"audio").mkdir()
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=blue:s=160x90:r=12:d=1",
                            str(out/"one.mp4")],check=True)
            shutil.copy(out/"one.mp4", out/"two.mp4")
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=duration=1",
                            str(root/"audio"/"test.wav")],check=True)
            try:
                timeline(out, {"fps":12,"shots":[{"id":"one","seconds":1,"transition":"fade"},
                         {"id":"two","seconds":1,"transition":"dissolve"}],
                         "audio":[{"file":"test.wav","shot":"two","offset":-.25}]},160,90)
                scene = bpy.context.scene
                self.assertEqual(scene.frame_end,20)
                self.assertEqual(scene.sequence_editor.strips["test"].frame_start,6)
                self.assertTrue((out/"edit.blend").exists())
                movie = export_cut(out)
                subprocess.run(["ffmpeg","-v","error","-i",str(movie),"-map","0:a","-map","0:v",
                                "-f","null","-"],check=True)
            finally:
                bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_reference_swatches(self):
        from PIL import Image
        from engine.spec import digest
        from studio.world import sample_references
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base/"ref.png"
            Image.new("RGB",(4,4),"#773311").save(source)
            record = dict.fromkeys("id author source license terms version commercial redistribution attribution".split(),"fixture")
            record["sha256"] = digest(source)
            refs = [{"record":record,"image":"ref.png","swatches":{"roof":[0,0,1,1]}}]
            spec = read("productions/roses/lakstin.json")
            result = sample_references(spec,refs,base)
            self.assertEqual(result["palette"]["roof"],"773311")
            self.assertEqual(layout(spec)["lots"],layout(result)["lots"])
            with self.assertRaises(ValueError):
                sample_references(dict(spec,locks=["palette"]),refs,base)
            source.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                sample_references(spec,refs,base)
