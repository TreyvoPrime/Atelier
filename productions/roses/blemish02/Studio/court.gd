extends Node3D
var cam=Camera3D.new()
var env=Environment.new()
var actors=[]
var anim
var key
var rim
var stage=Node3D.new()
func lamp(p,c,e):
 var l=DirectionalLight3D.new()
 add_child(l)
 l.position=p
 l.look_at(Vector3.ZERO)
 l.light_color=Color(c)
 l.light_energy=e
 return l
func put(p,size,c,glow=false):
 var obj=MeshInstance3D.new()
 obj.mesh=BoxMesh.new()
 obj.mesh.size=size
 var mat=StandardMaterial3D.new()
 mat.albedo_color=Color(c)
 if glow:
  mat.emission_enabled=true
  mat.emission=Color(c)
  mat.emission_energy_multiplier=3
 obj.material_override=mat
 obj.position=p
 stage.add_child(obj)
func view(y,span,x=0.0):
 cam.size=span
 cam.position=Vector3(x,y,6)
func mood(k):
 stage.visible=k==3
 env.background_color=Color(["413543","602e28","172039","222035"][k])
 env.ambient_light_color=Color(["fff1fa","ffbf9b","91acff","bed1ff"][k])
 env.ambient_light_energy=[.45,.39,.31,.39][k]
 key.light_color=Color(["fff8f1","ffca92","aec9ff","f8c19a"][k])
 rim.light_color=Color(["ffd1dd","ffad69","9cbeff","ff9047"][k])
 rim.light_energy=[1.05,1.6,2.2,2.5][k]
func snap(label):
 for j in range(3):await RenderingServer.frame_post_draw
 get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://../Review/"+label+".png"))
func _ready():
 add_child(stage)
 var world=WorldEnvironment.new()
 world.environment=env
 add_child(world)
 env.background_mode=Environment.BG_COLOR
 env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
 key=lamp(Vector3(-3,4,5),"ffffff",.86)
 rim=lamp(Vector3(3,2,-3),"ffffff",1.)
 add_child(cam)
 cam.projection=Camera3D.PROJECTION_ORTHOGONAL
 for id in ["blemish","flamora","mystery","rosery"]:
  var file="res://"+id+".glb"
  if not ResourceLoader.exists(file):continue
  var a=load(file).instantiate()
  add_child(a)
  actors.append(a)
  a.visible=id=="blemish"
  var bounds=AABB()
  for m in a.find_children("*","MeshInstance3D",true,false):
   if not m.mesh or m.mesh.get_surface_count()==0:continue
   var box=m.global_transform*m.get_aabb()
   bounds=bounds.merge(box)
   if id!="blemish":continue
   var src=m.mesh.surface_get_material(0)
   if not src is StandardMaterial3D:continue
   var n=src.resource_name
   if n.begins_with("Silver") or n.begins_with("Engraving"):continue
   var sh=ShaderMaterial.new()
   sh.shader=preload("res://silk.gdshader")
   sh.set_shader_parameter("tint",src.albedo_color)
   sh.set_shader_parameter("fiber",1. if n.begins_with("Strawberry") else 0.)
   sh.set_shader_parameter("gloss",.77 if n in ["Berry","Pearl"] else .2)
   m.material_override=sh
  print(id,bounds)
  if id!="blemish":
   var factor={"flamora":1.38,"mystery":1.59,"rosery":2.39/max(.1,bounds.size.y)}[id]
   a.scale=Vector3.ONE*factor
   a.position.y=-bounds.position.y*factor if id=="rosery" else 0.
 for k in range(-5,6):
  put(Vector3(k*1.7,1.55,-2),Vector3(.27,3.1,.36),"4e445a")
  put(Vector3(k*1.7,1.89,-1.75),Vector3(.12,.31,.16),"ff9841",true)
  for j in range(13):
   var r=(j+.5)*PI/13
   put(Vector3(k*1.7+.85+.85*cos(r),2.32+.85*sin(r),-2),Vector3(.24,.23,.32),"64556b")
   stage.get_child(-1).rotation.z=r
 put(Vector3(0,-.045,0),Vector3(16,.08,8),"514459")
 var a=actors[0]
 anim=a.find_child("AnimationPlayer",true,false)
 print(anim.get_animation_list())
 var clip=Animation.new()
 clip.length=16.
 for id in anim.get_animation_list():
  var source=anim.get_animation(id)
  for tr in range(source.get_track_count()):
   source.copy_track(tr,clip)
 anim.get_animation_library("").add_animation("Orchid",clip)
 anim.play("Orchid")
 anim.pause()
 anim.seek(0,true)
 var args=OS.get_cmdline_user_args()
 mood(0)
 view(1.27,2.79)
 if "--inspect" in args:
  for j in range(4):
   a.rotation.y=[0.,-.65,-1.57,PI][j]
   await snap(["Front","Quarter","Side","Back"][j])
  a.rotation.y=-.12
  view(2.226,.685)
  for k in range(4):
   mood(k)
   await snap(["Face","Warm","Moon","Cinema"][k])
  mood(0)
  for j in range(6):
   anim.seek(8.5+j,true)
   await snap("Expression"+str(j))
  anim.seek(0,true)
  a.rotation.y=2.58
  view(1.88,1.45)
  await snap("Hair")
  a.rotation.y=0
  view(1.57,1.27)
  await snap("Costume")
  view(1.753,.833,.085)
  await snap("Clasp")
  if actors.size()==4:
   get_window().size=Vector2i(1280,720)
   view(1.27,2.89)
   a.position.x=-.73
   actors[1].visible=true
   actors[1].position.x=.73
   await snap("NeutralPair")
   mood(3)
   await snap("CinemaPair")
   view(1.36,3.22)
   mood(0)
   for j in range(4):
    actors[j].visible=true
    actors[j].position.x=(j-1.5)*1.35
   await snap("Blackthorn")
  get_tree().quit()
  return
 get_window().size=Vector2i(1280,720)
 mood(3)
 if not "--motion" in args:
  clip.loop_mode=Animation.LOOP_LINEAR
  anim.play("Orchid")
  return
 for i in range(480):
  var t=i/30.
  anim.seek(t,true)
  view(1.27,2.81)
  if t<4:
   a.rotation.y=-1.02
   stage.position.x=.674*(t-4.)
  else:stage.position.x=0.
  if t>=4 and t<8:a.rotation.y=0
  elif t>=8 and t<14:view(2.226,.73)
  elif t>=14:view(1.81,1.59)
  await RenderingServer.frame_post_draw
  get_viewport().get_texture().get_image().save_jpg(ProjectSettings.globalize_path("res://../Review/f%04d.jpg"%i),.97)
 get_tree().quit()
