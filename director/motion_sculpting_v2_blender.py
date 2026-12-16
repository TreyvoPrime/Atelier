"""Build a disposable Blender review stage from fixed-topology synthetic samples.
No production rig integration. Requires Blender and numpy, not runtime-tested here.
"""
import argparse,sys
from pathlib import Path
import numpy as np

def main():
    import bpy
    from mathutils import Vector
    parser=argparse.ArgumentParser(); parser.add_argument('--samples',required=True); parser.add_argument('--out',required=True)
    a=parser.parse_args(sys.argv[sys.argv.index('--')+1:]); out=Path(a.out).resolve()
    if out.exists() or out.suffix.lower()!='.blend': raise ValueError('Require fresh .blend output')
    with np.load(a.samples,allow_pickle=False) as data:
        v=data['vertices']; f=data['triangles']; fps=int(data['fps']); tracks={k:data[k] for k in ('Kordian','Rosery','Flamora')}
    if v.ndim!=2 or v.shape[1]!=3 or f.ndim!=2 or f.shape[1]!=3 or not len(f) or f.dtype.kind not in 'iu' or f.min()<0 or f.max()>=len(v) or not 1<=fps<=120 or not np.isfinite(v).all(): raise ValueError('Invalid review data')
    n=len(tracks['Kordian'])
    if not 2<=n<=600 or n*len(v)>500000 or any(x.shape!=(n,*v.shape) or not np.isfinite(x).all() for x in tracks.values()): raise ValueError('Invalid review track')
    bpy.ops.wm.read_factory_settings(use_empty=True); scene=bpy.context.scene; scene.render.fps=fps; scene.frame_start=1; scene.frame_end=n
    for j,(name,track) in enumerate([('Source',None),*tracks.items()]):
        mesh=bpy.data.meshes.new(name); mesh.from_pydata(v.tolist(),[],f.tolist()); mesh.update(); obj=bpy.data.objects.new(name,mesh); scene.collection.objects.link(obj); obj.location.x=(j-1.5)*.9
        material=bpy.data.materials.new(name+' review'); material.diffuse_color=(.18,.4,.6,1) if track is None else (.08,.58,.43,1); mesh.materials.append(material)
        if track is None: continue
        obj.shape_key_add(name='Basis'); keys=obj.data.shape_keys; keys.use_relative=False
        times=[]
        for i,sample in enumerate(track):
            key=obj.shape_key_add(name=f'Sample_{i:04d}',from_mix=False); key.interpolation='KEY_LINEAR'; key.data.foreach_set('co',sample.astype(np.float32).ravel()); times.append(key.frame)
        if any(b<=a for a,b in zip(times,times[1:])): raise RuntimeError('Unexpected absolute key order')
        for i,t in enumerate(times,1): keys.eval_time=t; keys.keyframe_insert(data_path='eval_time',frame=i)
    cam=bpy.data.objects.new('ReviewCamera',bpy.data.cameras.new('ReviewCamera')); scene.collection.objects.link(cam); cam.location=(0,-7,3); cam.rotation_euler=(Vector((0,0,.5))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.type='ORTHO'; cam.data.ortho_scale=4.1; scene.camera=cam
    scene.render.engine='BLENDER_WORKBENCH'; scene.display.shading.color_type='MATERIAL'; scene.render.resolution_x=1280; scene.render.resolution_y=480; scene.render.resolution_percentage=100; scene.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath=str(out))

if __name__=='__main__': main()
