import bpy; s=bpy.context.scene
bpy.data.libraries.write(bpy.path.abspath('//Common-Octopus.blend'),{o for o in s.objects if o.name.startswith(('Head','Eyes','Arm','Mantle','Branchial','Systemic','Gills','Return','Artery','Aorta','Tracer'))},fake_user=True,compress=True)

