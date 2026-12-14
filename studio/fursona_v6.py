"""Fursona V6: fine sculpt sampling, rooted relief and topology-preserving reduction."""
import argparse,json
from pathlib import Path
import numpy as np
from skimage.measure import marching_cubes
from studio import fursona_v3 as v3, fursona_v4 as v4, fursona_v5 as v5
VERSION='6.0-review'
BUDGETS={'black_wolf':28000,'phoenix':44000}
STEPS={'black_wolf':.027,'phoenix':.024}

def blade(p,a,b,width,thick,ref):
    a=np.asarray(a); axis=np.asarray(b)-a; length=np.linalg.norm(axis); axis/=length
    u=np.cross(axis,ref); u/=np.linalg.norm(u); w=np.cross(axis,u)
    q=p-a; t=np.sum(q*axis,axis=-1)/length; tc=np.clip(t,0,1)
    profile=np.maximum(.16,(1-tc)**.72)*(.75+.45*np.sin(np.pi*tc))
    x=np.sum(q*u,axis=-1); y=np.sum(q*w,axis=-1)
    d=(np.sqrt((x/(width*profile))**2+(y/(thick*profile))**2)-1)*min(width,thick)*profile
    return np.maximum(d,np.maximum(-t,t-1)*length)

def sculpt_field(name,p):
    f=v4.field(name,p)
    def add(d,k=.018):
        nonlocal f; f=v3.union(f,d,k)
    if name=='black_wolf':
        for s in (-1,1):
            def m(a): return (s*a[0],a[1],a[2])
            for a,b,w,h in [((.12,.64,1.34),(.33,.37,1.22),.105,.077),((.16,.54,1.27),(.41,.16,1.12),.125,.085),((.20,.36,1.18),(.43,-.03,.99),.125,.085),((.20,.24,1.03),(.40,-.15,.80),.116,.080),((.13,.44,.98),(.29,.24,.65),.105,.075),((.12,.45,.84),(.24,.29,.56),.090,.065),((.13,.26,1.26),(.32,-.19,1.20),.092,.070),((.16,-.39,1.03),(.25,-.83,.98),.09,.065)]:
                add(blade(p,m(a),m(b),w,h,(1,0,0)),.028)
            add(v3.ell(p,m((.142,.78,1.31)),(.080,.125,.071)),.032)
            for y in (.37,-.57):
                for dx in (-.046,0,.046): add(v3.ell(p,m((.225+dx,y+.08,.066)),(.029,.062,.049)),.014)
    return f

def dense(name):
    if name not in BUDGETS: raise ValueError('unknown creature')
    step=STEPS[name]
    lo,hi=map(np.asarray,((-.72,-2.06,-.14),(.72,1.45,1.94)) if name=='black_wolf' else ((-2.86,-2.47,.14),(2.86,1.08,2.68)))
    axes=[np.arange(a,b+step,step,dtype=np.float32) for a,b in zip(lo,hi)]; field=np.empty(tuple(map(len,axes)),np.float32)
    for i in range(0,len(axes[0]),8):
        p=np.stack(np.meshgrid(axes[0][i:i+8],*axes[1:],indexing='ij'),axis=-1); field[i:i+8]=sculpt_field(name,p)
    if any(np.take(field,i,axis=a).min()<=0 for a in range(3) for i in (0,-1)): raise ValueError('clipped field')
    # Remove isolated sub-voxel islands from the sampled solid before meshing.
    from scipy.ndimage import label
    labels,count=label(field<0); counts=np.bincount(labels.ravel()); counts[0]=0
    if count>1: field[(labels!=0)&(labels!=counts.argmax())]=step
    v,f,_,_=marching_cubes(field,0,spacing=(step,)*3,allow_degenerate=False); v=v+lo
    edge=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    src=np.r_[edge[:,0],edge[:,1]]; dst=np.r_[edge[:,1],edge[:,0]]; degree=np.bincount(src,minlength=len(v))[:,None]
    for gain in (.42,-.44,.42,-.44):
        avg=np.zeros_like(v); np.add.at(avg,src,v[dst]); v+=gain*(avg/degree-v)
    if np.einsum('ij,ij->i',v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum()<0: f=f[:,::-1].copy()
    return v,f

def reduce_mesh(v,f,budget):
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray
    from vtkmodules.vtkFiltersCore import vtkDecimatePro
    from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
    if len(f)<=budget: return v,f
    pts=vtkPoints(); pts.SetData(numpy_to_vtk(np.ascontiguousarray(v),deep=True))
    cells=vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.ascontiguousarray(f,dtype=np.int64).ravel(),deep=True))
    poly=vtkPolyData(); poly.SetPoints(pts); poly.SetPolys(cells)
    dec=vtkDecimatePro(); dec.SetInputData(poly); dec.SetTargetReduction(1-budget/len(f)); dec.PreserveTopologyOn(); dec.SplittingOff(); dec.BoundaryVertexDeletionOff(); dec.SetFeatureAngle(25); dec.SetMaximumError(.0005); dec.AccumulateErrorOn(); dec.Update()
    out=dec.GetOutput(); return vtk_to_numpy(out.GetPoints().GetData()).copy(),vtk_to_numpy(out.GetPolys().GetConnectivityArray()).reshape(-1,3).copy()

def colors(name,v):
    rgb=v4.colors(name,v).astype(float); x,y,z=v.T; a=np.abs(x)
    def blend(c,w):
        nonlocal rgb; w=np.clip(w,0,1)[:,None]; rgb=rgb*(1-w)+np.array(c)*w
    if name=='black_wolf':
        ruff=np.exp(-((y-.27)/.47)**2-((z-1.08)/.40)**2); flow=.5+.5*np.cos(34*(z+.48*y+.16*a))
        blend([129,148,176],ruff*(.16+.22*flow))
        eye=np.exp(-((a-.193)/.069)**2-((y-.82)/.07)**2-((z-1.345)/.032)**2)
        blend([15,22,33],np.minimum(eye*2.1,1)); blend([106,215,246],np.exp(-((a-.204)/.046)**2-((y-.835)/.032)**2-((z-1.345)/.020)**2)*.95)
    else:
        wx,t,n=v4.coords(v); seam,row,fade=v4.feather(wx,t)
        blend([255,194,78],np.exp(-((t-.17)/.21)**2)*np.clip((wx-.24)/.5,0,1)*.38); blend([116,28,51],seam*fade*.17)
    return np.uint8(np.clip(rgb,0,255))

def checked(v,f):
    r=v3.audit(v,f); area=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)
    if r['components']!=1 or r['nonmanifold_edges'] or not r['finite'] or np.any(area<1e-12): raise ValueError(str(r))
    return r

def sculpt(name):
    if name=='black_wolf':
        v,f=dense(name); before=checked(v,f)
    elif name=='phoenix':
        v,f,_=v5.sculpt(name,STEPS[name]); before=checked(v,f)
        # Match the precision of the validated V5 PLY review mesh.
        v=np.round(v,7).astype(np.float32).astype(float)
        v,f=reduce_mesh(v,f,BUDGETS[name]); checked(v,f)
        x,t,n=v4.coords(v); seam,row,fade=v4.feather(x,t)
        amount=.027*(1-seam)*fade+.014*(1-row)*fade
        amount*=np.clip((x-.35)/.45,0,1)*np.clip((v[:,1]+1.25)/.35,0,1)*np.clip((v[:,2]-.8)/.25,0,1)
        v[:,1]+=.626*amount*np.sign(n); v[:,2]-=.78*amount*np.sign(n)
    else: raise ValueError('unknown creature')
    after=checked(v,f)
    if len(f)>BUDGETS[name]: raise ValueError('polygon budget not reached')
    return (v,f,colors(name,v)),dict(source_triangles=before['triangles'],budget=BUDGETS[name],**after)

def export(name,out,mesh,report,level='awakened'):
    result=v5.export(name,out,mesh,STEPS[name],level); result.update(report,version=VERSION,source_step=STEPS[name],approval='review_only')
    (Path(out)/'manifest.json').write_text(json.dumps(result,indent=2),encoding='utf8'); return result

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=False)
    for name in BUDGETS:
        mesh,report=sculpt(name); print(json.dumps(export(name,a.out/name,mesh,report)),flush=True)
if __name__=='__main__': main()
