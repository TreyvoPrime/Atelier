"""Native synthetic relationship/route review (requires Atelier bpy)."""
import unittest
from types import SimpleNamespace
try:
    import bpy
except ImportError:
    bpy=None


@unittest.skipIf(bpy is None,'Blender Python required')
class DraftWireV2Native(unittest.TestCase):
    def test_structure_and_route(self):
        from production.draftwire import mesh_snapshot,audit
        from production.draftwire_v2 import analyze
        bpy.ops.wm.read_factory_settings(use_empty=True)
        def cube(name,loc,scale):
            bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
            o=bpy.context.object; o.name=name; o.scale=scale
        cube('Ground',(0,0,-.5),(10,10,1))
        cube('Wall',(0,2,.5),(1,1,1))
        cube('Crate',(1,0,.5),(.4,.4,1))
        bpy.context.view_layer.update()
        meshes,_,_=mesh_snapshot(bpy.context.evaluated_depsgraph_get(),set(),
            dict(vertices=1000,edges=1000,triangles=1000,objects=50))
        opts=SimpleNamespace(tolerance=.001,pair_budget=1000,narrow_budget=100,triangle_product=100000)
        rules={'allow_pairs':[['Ground','Wall'],['Ground','Crate']]}
        spec={'roots':['Ground'],'components':['Ground','Wall'],
              'connections':[{'id':'wall-foundation','child':'Wall','support':'Ground',
                              'child_anchor':[0,0,-.5],'support_anchor':[0,.2,.5]}],
              'routes':[{'id':'street','points':[[-2,0,0],[2,0,0]],'supports':['Ground'],
                         'half_width':.3,'height':1.8}]}
        base=audit(meshes,rules,tolerance=opts.tolerance,pair_budget=opts.pair_budget,
                   narrow_budget=opts.narrow_budget,triangle_product=opts.triangle_product)
        result=analyze(meshes,spec,base,rules,opts,1)
        self.assertEqual(result['connections'][0]['status'],'contact')
        self.assertEqual(result['structure']['unrooted'],[])
        self.assertIn('Crate',[h['object'] for h in result['routes'][0]['clearance_candidates']])
        self.assertEqual(result['routes'][0]['support_issues'],[])


if __name__=='__main__': unittest.main()
