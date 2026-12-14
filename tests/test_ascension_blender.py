"""Local synthetic camera projection benchmark; requires actual bpy."""
import tempfile
import unittest
from pathlib import Path
import bpy
from production.ascension_camera_review import review


class AscensionBlenderTests(unittest.TestCase):
    def test_camera_projection(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene
        scene.render.resolution_x=1920; scene.render.resolution_y=1080
        bpy.ops.mesh.primitive_cube_add(size=1)
        bpy.context.object.name='Subject'
        with tempfile.TemporaryDirectory() as d:
            blend=Path(d)/'stage.blend'
            bpy.ops.wm.save_as_mainfile(filepath=str(blend))
            rows=review(blend,['Subject'],Path(d)/'review',frame=1,count=3)
            self.assertEqual(len(rows),3)
            for row in rows:
                self.assertEqual(row['behind_camera'],0)
                self.assertLess(max(abs(a-b) for a,b in zip(row['actual_bounds'],row['frame_bounds'])),.002)
            self.assertTrue((Path(d)/'review'/'camera-review.json').is_file())


if __name__=='__main__': unittest.main()
