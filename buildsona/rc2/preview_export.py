"""Render exported GLB, not regenerated geometry; coordinates restored to Z-up."""
import sys, math
from pathlib import Path
import trimesh, numpy as np
from PIL import Image
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'buildsona_v6'))
import v6 as b
Y=trimesh.transformations.rotation_matrix(math.pi/2,[1,0,0]); b.v.profile(1)
def preview(file,output,cam,focal,scale,w=1200,h=850):
 s=trimesh.load(R/'assets'/file,force='scene'); items=[]
 for node in s.graph.nodes_geometry:
  t,g=s.graph.get(node);q=s.geometry[g].copy();q.apply_transform(Y@t);m=q.visual.material.name
  if m not in b.u.P: m='stone'
  items.append((q,m))
 b.parts[:]=items
 for x,y,human in [(-3,0,1.75),(3,1.8,1.65),(10,-.8,1.8),(-12,2,1.7)] if 'district' in file else [(0,-4.8,1.75)]:b.d.person(x,y,human)
 b.v.uv(); b.u.render(b.parts,R/(output+'.png'),cam,focal,scale,w,h);Image.open(R/(output+'.png')).convert('RGB').save(R/(output+'.jpg'),quality=93)
if __name__=='__main__':
 preview('radawn_district.glb','radawn_district',(39,-52,38),(1,1,2),22,1450,1000)
 preview('courtyard_lod0.glb','courtyard',(20,-23,19),(0,2.3,3),9.5,1200,900)
