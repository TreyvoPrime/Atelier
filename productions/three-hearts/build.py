import bpy,sys,os
from mathutils import Vector,Matrix
sys.path.insert(0,os.path.dirname(__file__))
from biosona import *
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.max_bounces=3;s.cycles.use_denoising=True;s.cycles.device='GPU';s.render.use_persistent_data=True;s.eevee.taa_render_samples=2;s.render.resolution_x=1080;s.render.resolution_y=1920;s.render.fps=60;s.frame_end=1980
s.world=bpy.data.worlds.new('Pelagic');s.world.color=(.004,.032,.063)
mat=bpy.data.materials.new('Marine');mat.use_nodes=True;n=mat.node_tree.nodes;l=mat.node_tree.links.new;bs=n.get('Principled BSDF');col=n.new('ShaderNodeVertexColor');col.layer_name='Tint';l(col.outputs[0],bs.inputs[0]);info=n.new('ShaderNodeObjectInfo');l(info.outputs['Alpha'],bs.inputs['Alpha']);bs.inputs['Roughness'].default_value=.38

mat.surface_render_method='BLENDED';mat.use_transparency_overlap=False
tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=13;tex.inputs['Detail'].default_value=6
coord=n.new('ShaderNodeTexCoord');l(coord.outputs['Object'],tex.inputs[0])
ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.32;ramp.color_ramp.elements[0].color=(.13,.047,.03,1);ramp.color_ramp.elements[1].position=.65;ramp.color_ramp.elements[1].color=(1.6,1.42,1.22,1)
l(tex.outputs[0],ramp.inputs[0]);mix=n.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.87;l(col.outputs[0],mix.inputs[1]);l(ramp.outputs[0],mix.inputs[2])
plain=mat.copy();plain.surface_render_method='DITHERED'
l(mix.outputs[0],bs.inputs[0]);bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.015;l(tex.outputs[0],bump.inputs['Height']);l(bump.outputs[0],bs.inputs['Normal'])
objects={}
for g,v in G.items():
 m=bpy.data.meshes.new(g);m.from_pydata(v[:,:3].tolist(),[],np.arange(len(v)).reshape(-1,3).tolist());m.update();m.materials.append(mat if g.startswith(('Head','Mantle','Arm','Eyes')) else plain)
 c=m.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT');c.data.foreach_set('color',np.column_stack((v[:,3:]**2.2,np.ones(len(v)))).astype('f').ravel())
 if g!='Reef':
  import bmesh
  bm=bmesh.new();bm.from_mesh(m);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free()
  for poly in m.polygons:poly.use_smooth=True
 for i in range(8 if g=='Tracer' else 1):
  o=bpy.data.objects.new(g,m);s.collection.objects.link(o);objects[g,i]=o;o['species']='Octopus vulgaris'
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.type='ORTHO'
for p,power,c in [((-3,-4,5),610,(1,.79,.61)),((2,1,4),830,(.27,.75,1)),((3,-3,0),140,(.5,.84,1))]:
 bpy.ops.object.light_add(type='AREA',location=p);o=bpy.context.object;o.data.energy=power;o.data.color=c;o.data.shape='DISK';o.data.size=4;o.rotation_euler=(-Vector(p)).to_track_quat('-Z','Y').to_euler()
for f in sorted(set(range(1,1981,6))|{round(i*60)+k for i in [3.25,6,9.64,15.5,22.86,29.8] for k in [0,1]}):
 t=(f-1)/60;target,size,a=camera(t);cam.location=Vector(target)+Vector((8*sin(a),-8*cos(a),(2.54 if t<3.25 or t>=22.86 else .84)));cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=size
 for k in ['location','rotation_euler']:cam.keyframe_insert(k,frame=f)
 cam.data.keyframe_insert('ortho_scale',frame=f)
 j=0;seen=set()
 for g,m,alpha in pose(t):
  o=objects[g,j if g=='Tracer' else 0];j+=int(g=='Tracer');seen.add(o);o.matrix_world=Matrix(m.tolist());o.color=(1,1,1,alpha)
  for k in ['location','rotation_euler','scale','color']:o.keyframe_insert(k,frame=f)
 for o in objects.values():
  h=o not in seen
  if f==1 or o.hide_render!=h:
   o.hide_render=h;o.hide_viewport=h;o.keyframe_insert('hide_render',frame=f);o.keyframe_insert('hide_viewport',frame=f)

for i,name in zip([0,3.25,6,9.64,15.5,22.86,29.8],['Question','Pair','Gills','Systemic','Jet','Crawl','Habitat']):
 marker=s.timeline_markers.new(name,frame=round(i*60)+1);marker.camera=cam
for o in list(s.objects):
 if o.type!='MESH':continue
 if o.name.startswith(('Arm','Artery')):
  idx=int(o.name[-1]);o.shape_key_add(name='Rest')
  for k in range(2):
   key=o.shape_key_add(name=['Lift','Curl'][k]);key.slider_min=-1
   for v in key.data:
    x,y,z=v.co;u=min(1,max(0,(-z-.2)/1.66))
    amp=.21*u*sin(5*u+k*1.57+idx)
    v.co.x+=amp*cos(idx*pi/4);v.co.y-=amp*sin(idx*pi/4)
    v.co.z+=.12*sin(pi*u)*sin(4*u+k*1.57)
   for f in range(1,1982,12):
    key.value=sin(f/60*2.6+idx*1.78+k*1.57);key.keyframe_insert('value',frame=f)
 if o.name.startswith(('Branchial','Systemic')):
  for v in o.data.vertices:
   x,y,z=v.co;v.co.x+=.03*sin(14*z);v.co.y+=.016*sin(19*x+12*z)
 if o.name.startswith('Mantle'):
  for v in o.data.vertices:
   x,y,z=v.co;v.co.x*=1+.13*(z-1);v.co.z+=.036*sin(8*x+3*z)
bpy.ops.mesh.primitive_plane_add(size=110,location=(0,0,-2.29));floor=bpy.context.object;floor.name="Sand";sand=bpy.data.materials.new("Sand");sand.diffuse_color=(.11,.23,.23,1);floor.data.materials.append(sand);s.frame_set(1);bpy.context.preferences.filepaths.save_version=0
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('ThreeHearts.blend'),compress=True)

