"""Unqualified Blender adapter: invoke in an isolated process, never a live stage."""
import argparse,json,math
from pathlib import Path
import numpy as np
from studio.fursona_v8 import motion

def load_ply(path):
    with Path(path).open() as h:
        nv=nf=0
        for line in h:
            if line.startswith('element vertex '):nv=int(line.split()[-1])
            if line.startswith('element face '):nf=int(line.split()[-1])
            if line.strip()=='end_header':break
        a=np.loadtxt([next(h) for _ in range(nv)]);f=np.loadtxt([next(h) for _ in range(nf)],dtype=int)[:,1:]
    return a[:,:3],f,a[:,3:]/255

def native(bundle,out):
    import bpy
    from mathutils import Euler
    bundle=Path(bundle);out=Path(out)
    if out.exists():raise FileExistsError(out)
    asset=json.loads((bundle/'asset.json').read_text());data=json.loads((bundle/'rig_v8.json').read_text());v,f,c=load_ply(bundle/'creature.ply');w=np.load(bundle/'skin.npz')['weights']
    if w.shape!=(len(v),len(data['bones'])) or not np.allclose(w.sum(1),1):raise ValueError('skin mismatch')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.render.fps=24;scene.frame_end=49
    col=bpy.data.collections.new(asset['asset_id']);scene.collection.children.link(col)
    mesh=bpy.data.meshes.new(asset['asset_id']+'_mesh');mesh.from_pydata(v.tolist(),[],f.tolist());mesh.update();obj=bpy.data.objects.new(asset['asset_id'],mesh);col.objects.link(obj)
    attr=mesh.color_attributes.new(name='FursonaColor',type='FLOAT_COLOR',domain='POINT')
    linear=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    attr.data.foreach_set('color',np.column_stack([linear,np.ones(len(c))]).astype(np.float32).ravel())
    mat=bpy.data.materials.new('Fursona vertex coat');mat.use_nodes=True;nodes=mat.node_tree.nodes;vertex=nodes.new('ShaderNodeVertexColor');vertex.layer_name=attr.name;bsdf=nodes.get('Principled BSDF');mat.node_tree.links.new(vertex.outputs['Color'],bsdf.inputs['Base Color']);bsdf.inputs['Roughness'].default_value=.72;mesh.materials.append(mat)
    for p in mesh.polygons:p.use_smooth=True
    arm=bpy.data.armatures.new(asset['asset_id']+'_bones');rig=bpy.data.objects.new(asset['asset_id']+'_rig',arm);col.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    for b in data['bones']:
        eb=arm.edit_bones.new(b['name']);eb.head=b['head'];eb.tail=b['tail'];
        if b['parent']:eb.parent=arm.edit_bones[b['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    for j,b in enumerate(data['bones']):
        group=obj.vertex_groups.new(name=b['name'])
        for i,val in enumerate(w[:,j]):
            if val>1e-10:group.add([i],float(val),'REPLACE')
    mod=obj.modifiers.new('Fursona skin','ARMATURE');mod.object=rig;obj.parent=rig;rig.animation_data_create()
    for clip in data['clips']:
        rig.animation_data.action=None
        for frame in range(1,50,4):
            angles=motion(asset['recipe']['species'],clip,(frame-1)/48)
            for pb in rig.pose.bones:
                q=Euler(tuple(math.radians(x) for x in angles.get(pb.name,[0,0,0])),'XYZ').to_quaternion();rest=pb.bone.matrix_local.to_quaternion();pb.rotation_mode='QUATERNION';pb.rotation_quaternion=rest.inverted()@q@rest;pb.keyframe_insert('rotation_quaternion',frame=frame,group=pb.name)
        action=rig.animation_data.action;action.name=asset['asset_id']+'_'+clip;action.use_fake_user=True
    rig.animation_data.action=None
    for pb in rig.pose.bones:pb.rotation_quaternion=(1,0,0,0)
    # Static, separate review effect geometry. Native animation and effect binding are unqualified.
    fx=json.loads((bundle/'aura.json').read_text());fxcol=bpy.data.collections.new(asset['asset_id']+'_FX');col.children.link(fxcol);fxmat=bpy.data.materials.new('Spirit emission');fxmat.use_nodes=True;ns=fxmat.node_tree.nodes;bs=ns.get('Principled BSDF');rgb=tuple(x/255 for x in fx['color']);bs.inputs['Base Color'].default_value=(*rgb,1);bs.inputs['Emission Color'].default_value=(*rgb,1);bs.inputs['Emission Strength'].default_value=2
    for i,trail in enumerate(fx['trails']):
        cv=bpy.data.curves.new('trail_'+str(i),'CURVE');cv.dimensions='3D';cv.bevel_depth=.008;sp=cv.splines.new('POLY');sp.points.add(len(trail['points'])-1)
        for point,p in zip(sp.points,trail['points']):point.co=(*p,1)
        ob=bpy.data.objects.new(cv.name,cv);fxcol.objects.link(ob);cv.materials.append(fxmat);ob.parent=rig
    col['asset_manifest']=json.dumps(asset);col['qualification']='unverified native review';out.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bundle',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();native(a.bundle,a.out)
