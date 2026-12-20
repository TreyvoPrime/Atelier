import bpy as b,json,math
from pathlib import Path
s=b.context.scene
rig=next(o for o in s.objects if o.type=='ARMATURE')
meshes=[o for o in s.objects if o.type=='MESH']
data=dict(bones=len(rig.data.bones),meshes=len(meshes),triangles=sum(len(p.vertices)-2 for o in meshes for p in o.data.polygons),keys=sorted({k.name for o in meshes if o.data.shape_keys for k in o.data.shape_keys.key_blocks}),unweighted=sum(not v.groups for o in meshes for v in o.data.vertices),samples=[])
for f in [1,9,16,23,31,126,180,210,241,270,300,330,360,390,430,462,480]:
 s.frame_set(f);graph=b.context.evaluated_depsgraph_get()
 bounds=[[o.matrix_world @ __import__('mathutils').Vector(v) for v in o.evaluated_get(graph).bound_box] for o in meshes]
 assert all(math.isfinite(q) for box in bounds for v in box for q in v)
 data['samples'].append([f,round(min(v[2] for box in bounds for v in box),4)])
Path('validation.json').write_text(json.dumps(data,indent=2))
print(data)
