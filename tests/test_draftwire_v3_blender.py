"""Native end-to-end candidate test; requires stock Blender Python."""
from pathlib import Path
import tempfile
import unittest
try:
    import bpy
except ImportError:
    bpy=None


@unittest.skipIf(bpy is None,'Blender Python required')
class DraftWireV3Native(unittest.TestCase):
    def test_floating_cube(self):
        from production.draftwire_v3 import run
        from production.draftwire import file_hash
        bpy.ops.wm.read_factory_settings(use_empty=True)
        def cube(name,loc,scale):
            bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
            o=bpy.context.object; o.name=name; o.scale=scale
        cube('Ground',(0,0,-.5),(10,10,1))
        cube('Crate',(0,0,.7),(1,1,1))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); src=root/'original.blend'
            bpy.ops.wm.save_as_mainfile(filepath=str(src))
            h=file_hash(src); policy={'movable':['Crate'],'supports':['Ground'],'max_drop':.3}
            a=run(src,h,[1,2],policy,{}, {},root/'plan')
            self.assertAlmostEqual(a['moves']['Crate']['dz'],-.2,places=5)
            b=run(src,h,[1,2],policy,{}, {},root/'apply',a['approval_digest'],'Crate')
            self.assertEqual(b['status'],'candidate_review_required')
            self.assertEqual(file_hash(src),h)
            bpy.ops.wm.open_mainfile(filepath=str(root/'apply'/'candidate.blend'),use_scripts=False)
            self.assertAlmostEqual(bpy.data.objects['Crate'].location.z,.5,places=5)


if __name__=='__main__': unittest.main()
