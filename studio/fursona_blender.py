"""Optional Blender adapter for isolated Fursona review files only."""
import bpy


def save_review(spec,verts,faces,bones,skin,path):
    # New clean stage; this command is intended for a separate Python process.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    collection=bpy.data.collections.new("Fursona_"+spec.id)
    scene.collection.children.link(collection)
    mesh=bpy.data.meshes.new(spec.id+"_surface")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(spec.id,mesh)
    collection.objects.link(obj)
    material=bpy.data.materials.new(spec.id+"_coat")
    material.diffuse_color=(*spec.coat,1)
    material.use_nodes=True
    bsdf=material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*spec.coat,1)
    bsdf.inputs["Roughness"].default_value=.68
    mesh.materials.append(material)
    for p in mesh.polygons:
        p.use_smooth=True
    arm=bpy.data.armatures.new(spec.id+"_skeleton")
    rig=bpy.data.objects.new(spec.id+"_rig",arm)
    collection.objects.link(rig)
    rig.show_in_front=True
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        eb=arm.edit_bones.new(b["name"])
        eb.head=b["head"];eb.tail=b["tail"]
        if b["parent"]:
            eb.parent=arm.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups={b["name"]:obj.vertex_groups.new(name=b["name"]) for b in bones}
    for i,group_weights in enumerate(skin):
        for name,w in group_weights:
            groups[name].add([i],w,"REPLACE")
    modifier=obj.modifiers.new("Fursona prototype skin","ARMATURE")
    modifier.object=rig
    obj.parent=rig
    obj["fursona_approval"]="review_only"
    rig["fursona_approval"]="review_only"
    obj["spirit_accent"]=list(spec.accent)
    obj["spirit"]=spec.spirit
    bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()))
