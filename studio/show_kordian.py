import bpy
from pathlib import Path
from mathutils import Vector
from PIL import Image

root=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(root/"build/rose-models/kordian.blend"),use_scripts=False)
scene=bpy.context.scene
meshes=[o for o in scene.objects if o.type=="MESH"]
points=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo=min(p.z for p in points); hi=max(p.z for p in points); height=hi-lo
camera=bpy.data.cameras.new("review camera")
camera.type="ORTHO"; camera.ortho_scale=height*1.08
obj=bpy.data.objects.new("review camera",camera);scene.collection.objects.link(obj)
obj.location=Vector((0,-4,lo+height*.5))
obj.rotation_euler=(Vector((0,0,lo+height*.5))-obj.location).to_track_quat("-Z","Y").to_euler()
scene.camera=obj
scene.render.resolution_x=640; scene.render.resolution_y=960
scene.render.resolution_percentage=100
scene.render.film_transparent=True;scene.render.image_settings.color_mode="RGBA"
scene.render.engine="BLENDER_EEVEE_NEXT";scene.eevee.taa_render_samples=8
for label,yaw in (("front",0),("quarter",.42)):
    obj.rotation_euler=(Vector((0,0,lo+height*.5))-Vector((4*__import__("math").sin(yaw),-4*__import__("math").cos(yaw),lo+height*.5))).to_track_quat("-Z","Y").to_euler()
    obj.location=(4*__import__("math").sin(yaw),-4*__import__("math").cos(yaw),lo+height*.5)
    path=root/f"build/rose-models/kordian-{label}-inspect.png"
    scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    with Image.open(path) as im:
        canvas=Image.new("RGB",im.size,(45,39,45));canvas.paste(im.convert("RGB"),mask=im.getchannel("A"));canvas.save(path)
