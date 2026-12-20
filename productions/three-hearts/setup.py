import bpy
s=bpy.context.scene;s.cycles.samples=8;s.cycles.use_denoising=True
for o in s.objects:
 if o.name.startswith('Shoal'):
  o.scale=(.74,.74,.74)
  for f,h in [(1,False),(159,True),(930,False),(1150,True),(1374,False)]:
   o.hide_render=h;o.keyframe_insert('hide_render',frame=f)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
bpy.data.libraries.write(bpy.path.abspath('//Common-Octopus.blend'),{o for o in s.objects if o.name.startswith(('Head','Eyes','Arm','Mantle','Branchial','Systemic','Gills','Return','Artery','Aorta','Tracer'))},fake_user=True,compress=True)

