import bpy,os,sys
p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='HIP';p.get_devices()
for d in p.devices:d.use=d.type=='HIP'
s=bpy.context.scene;s.cycles.device='GPU'
test='--test' in sys.argv
if test:s.render.resolution_percentage=25;s.cycles.samples=3
for f in ([1,280,480,648,810,1190,1267,1570,1920] if test else range(1,1981)):
 path=os.path.abspath('../../work/rc2/master/'+('test' if test else '')+('%04d.jpg'%f))
 if not test and os.path.exists(path) and open(path,'rb').read()[-2:]==bytes([255,217]):continue
 s.frame_set(f);s.render.filepath=path;bpy.ops.render.render(write_still=True)


