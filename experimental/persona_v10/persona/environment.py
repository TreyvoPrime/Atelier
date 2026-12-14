"""Synthetic native 3D doorway fixture; not a production scene."""
import numpy as np
import trimesh
from .core import rgba
from .preview import render
from .context import PRESETS

def fixture():
    out={}
    def box(k,ext,pos,color):
        m=trimesh.creation.box(extents=ext);m.apply_translation(pos);m.visual.vertex_colors=np.tile(rgba(color),(len(m.vertices),1));out[k]=m
    box('stone_floor',(3.2,3,.12),(0,.1,-.06),'#6a6260')
    for side,s in [('L',-1),('R',1)]:
        for i in range(9):box(f'column_{side}_{i}',(.29,.34,.237),(s*.78,.35,.119+i*.24),'#91867c' if i%2 else '#a09385')
        box('wall_'+side,(.65,.20,2.16),(s*1.25,.53,1.08),'#6b6564')
    box('lintel',(1.85,.35,.19),(0,.35,2.25),'#a09385')
    return out

def check(parts,env):
    lo=np.min([m.bounds[0] for m in parts.values()],axis=0);hi=np.max([m.bounds[1] for m in parts.values()],axis=0)
    cols=[m for k,m in env.items() if k.startswith('column_')]
    left=max(m.bounds[1,0] for m in cols if m.centroid[0]<0);right=min(m.bounds[0,0] for m in cols if m.centroid[0]>0)
    margin=min(lo[0]-left,right-hi[0]);headroom=env['lintel'].bounds[0,2]-hi[2];floor=env['stone_floor'].bounds[1,2];contact=lo[2]-floor
    return {'fixture':'synthetic stone doorway','side_clearance_m':round(float(margin),4),'head_clearance_m':round(float(headroom),4),'floor_delta_m':round(float(contact),4),'static_fit':bool(margin>0 and headroom>0 and abs(contact)<.004),'method':'conservative doorway bounds and floor-plane check; no movement or actual scene qualification'}
