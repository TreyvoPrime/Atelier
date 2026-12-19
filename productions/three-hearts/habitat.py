import bpy,os,sys,random,math
from mathutils import Vector
random.seed(77);rr=random.uniform
s=bpy.context.scene;bpy.context.preferences.filepaths.save_version=0
def mat(name,c):
 m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links.new
 bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.76
 noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=6;noise.inputs['Detail'].default_value=6
 coord=n.new('ShaderNodeTexCoord');l(coord.outputs['Object'],noise.inputs[0]);r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.22;r.color_ramp.elements[0].color=(*[x*.09 for x in c],1);r.color_ramp.elements[1].color=(*c,1);r.color_ramp.elements[1].position=.77;l(noise.outputs[0],r.inputs[0]);l(r.outputs[0],bs.inputs[0])
 b=n.new('ShaderNodeBump');b.inputs['Distance'].default_value=.064;b.inputs['Strength'].default_value=.46;l(noise.outputs[0],b.inputs['Height']);l(b.outputs[0],bs.inputs['Normal'])
 return m
floor=mat('Shell sand',(.31,.44,.38));rock=mat('Limestone',(.14,.27,.24));s.objects['Sand'].data.materials[0]=floor;s.objects['Reef'].hide_render=True
algae=[mat('Frond',c) for c in [(.087,.34,.23),(.28,.35,.11),(.42,.115,.045)]]
def shape(name,v,f,m):
 a=bpy.data.meshes.new(name);a.from_pydata(v,[],f);a.update();a.materials.append(m);o=bpy.data.objects.new(name,a);s.collection.objects.link(o)
 for poly in a.polygons:poly.use_smooth=True
 return o
import bmesh
bm=bmesh.new()
for i in range(330):
 x=rr(-8,8);y=rr(-3,11);r=rr(.3,1.64) if y>2 else rr(.025,.21)
 if y<0 and abs(x)>2:r*=3
 vs=bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)['verts']
 for v in vs:
  a,b,h=v.co;v.co=(x+a*r*rr(.76,1.24),y+b*r,-2.32+h*r*rr(.43,.83)+max(0,y-2)*.153)
me=bpy.data.meshes.new('Reef shelf');bm.to_mesh(me);bm.free();me.materials.append(rock);obj=bpy.data.objects.new('Reef shelf',me);s.collection.objects.link(obj)
for poly in me.polygons:poly.use_smooth=True
for j,m in enumerate(algae):
 v=[];f=[]
 for i in range(54):
  x=rr(-5,5);y=rr(.97,6.8)
  for k in range(8):
   h=rr(.31,1.5);a=rr(0,6.28);idx=len(v)
   for z in range(12):
    u=z/11;w=.046*math.sin(math.pi*u)**.65
    for sign in [-1,1]:v.append((x+u*.34*math.cos(a)+sign*w+.08*math.sin(5*u+a),y+u*.3*math.sin(a)+sign*w*.6,-2.32+h*u+max(0,y-2)*.16))
    if z:f.append((len(v)-4,len(v)-3,len(v)-1,len(v)-2))
 o=shape('Seagrass',v,f,m);o.shape_key_add(name='Rest');key=o.shape_key_add(name='Current');key.slider_min=-1
 for vert in key.data:vert.co.x+=.15*max(0,vert.co.z+2.23)*math.cos(vert.co.y)
 key.driver_add('value').driver.expression='sin(frame/71+'+str(j)+')'
fish=mat('Shoal',(.2,.5,.62))
for j in range(16):
 y=rr(2,5);z=rr(-1,1.98);x=rr(-5,-1)
 o=shape('Shoal',[(-.16,0,0),(0,-.035,0),(0,0,.065),(0,.035,0),(0,0,-.065),(.14,0,0),(-.23,0,.065),(-.23,0,-.065)],[(i,k,1+k%4) for i in [0,5] for k in range(1,5)]+[(0,6,7)],fish)
 for f in range(1,2002,40):
  o.location=(x+.0043*f,y,z+.14*math.sin(f/85+j));o.keyframe_insert('location',frame=f)
for o in s.objects:
 if o.type=='LIGHT':o.data.color=(.34,.78,1) if o.location.y>0 else (.82,.94,1)
s.cycles.samples=6;s.cycles.use_denoising=False;s.cycles.max_bounces=3
s.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
