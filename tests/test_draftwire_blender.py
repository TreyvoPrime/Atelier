"""Local native DraftWire smoke; no private assets and no beauty render."""
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
try:
    import bpy
except ImportError:
    bpy=None


@unittest.skipIf(bpy is None,'Blender Python is required')
class NativeDraftWireTests(unittest.TestCase):
    def test_grounded_and_floating(self):
        from production.draftwire import review_frame
        bpy.ops.wm.read_factory_settings(use_empty=True)
        def box(name,loc,scale):
            bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
            o=bpy.context.object; o.name=name; o.scale=scale
        box('Ground',(0,0,-.5),(10,10,1))
        box('Grounded',(0,0,.5),(1,1,1))
        box('Floating',(3,0,1.5),(1,1,1))
        box('Overlap',(0.3,0,.6),(1,1,1))
        bpy.context.view_layer.update()
        opts=SimpleNamespace(max_vertices=1000,max_edges=1000,max_triangles=1000,max_objects=100,
            tolerance=.001,pair_budget=1000,narrow_budget=100,triangle_product=100000,
            width=640,height=360,all_edges=False)
        rules={'contacts':[{'object':n,'supports':['Ground']} for n in ('Grounded','Floating')]}
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            result=review_frame(bpy.context.scene,bpy.context.evaluated_depsgraph_get(),rules,out,opts)
            import json
            data=json.loads((out/'report.json').read_text())
            self.assertEqual({c['status'] for c in data['contacts'] if c['object']=='Grounded'},{'contact'})
            # Search reaches ground at its boundary; unresolved is also a problem.
            self.assertTrue(all(c['status']!='contact' for c in data['contacts'] if c['object']=='Floating'))
            self.assertGreater(result['collision_candidates'],0)
            self.assertTrue((out/'top-sketch.svg').is_file())


if __name__=='__main__': unittest.main()
