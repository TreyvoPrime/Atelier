"""Prototype landmark skinning and pose evidence; not a native Blender rig."""
import numpy as np
from scipy.spatial.transform import Rotation

def skeleton(name):
    bones=[]
    def b(n,a,z,p=None):bones.append(dict(name=n,head=a,tail=z,parent=p))
    b('spine',(0,-.3,.93),(0,.25,1.02));b('neck',(0,.25,1.02),(0,.47,1.31 if name=='black_wolf' else 1.47),'spine');b('head',(0,.47,1.31 if name=='black_wolf' else 1.47),(0,1.05 if name=='black_wolf' else .73,1.28 if name=='black_wolf' else 1.5),'neck')
    for sign in (-1,1):
        side='L' if sign<0 else 'R'
        def m(x,y,z):return(sign*x,y,z)
        if name=='black_wolf':
            b('ear.'+side,m(.14,.58,1.45),m(.20,.49,1.7),'head')
            for k,pts in [('front',[m(.20,.28,.96),m(.235,.29,.58),m(.225,.24,.20),m(.225,.36,.077)]),('hind',[m(.18,-.65,.91),m(.235,-.45,.58),m(.225,-.72,.29),m(.225,-.58,.077)])]:
                for i in range(3):b(f'{k}.{side}.{i}',pts[i],pts[i+1],'spine' if i==0 else f'{k}.{side}.{i-1}')
        else:
            pts=[m(.11,.10,1.09),m(.60,.12,1.24),m(1.12,.045,1.48),m(1.73,-.045,1.74)]
            for i in range(3):b(f'wing.{side}.{i}',pts[i],pts[i+1],'spine' if i==0 else f'wing.{side}.{i-1}')
            b('leg.'+side,m(.11,-.04,.82),m(.15,-.14,.56),'spine');b('foot.'+side,m(.15,-.14,.56),m(.17,.05,.38),'leg.'+side)
    pts=[(0,-.65,.90),(0,-1.13,.75),(.03,-1.43,.51),(.10,-1.78,.42)] if name=='black_wolf' else [(0,-.46,.86),(0,-1.1,.65),(0,-1.8,.48),(0,-2.34,.48)]
    for i in range(3):b(f'tail.{i}',pts[i],pts[i+1],'spine' if i==0 else f'tail.{i-1}')
    return bones

def bind(a):
    bones=skeleton(a.name);v,f,c=a.mesh();dist=[]
    for b in bones:
        h=np.array(b['head']);d=np.array(b['tail'])-h;t=np.clip((v-h)@d/(d@d),0,1);dist.append(np.sum((v-h-t[:,None]*d)**2,axis=1))
    dist=np.array(dist).T;ids=np.argsort(dist,axis=1,kind='stable')[:,:3];w=1/np.maximum(np.take_along_axis(dist,ids,axis=1),.0008)**1.5;w/=w.sum(1,keepdims=True)
    names=[b['name'] for b in bones];off=0
    for name,role,(pv,_,_),anchor in a.parts:
        end=off+len(pv)
        if anchor is not None:
            if role in ('eye','crest'):idx=names.index('head')
            elif role=='ear':idx=names.index('ear.'+('L' if anchor[0]<0 else 'R'))
            elif role in ('primary','secondary','covert'):
                side='L' if anchor[0]<0 else 'R';idx=names.index(f'wing.{side}.{0 if abs(anchor[0])<.60 else 1 if abs(anchor[0])<1.12 else 2}')
            elif role=='tail':idx=names.index('tail.0')
            else:idx=names.index('neck')
            ids[off:end]=idx;w[off:end]=[1,0,0]
        off=end
    return bones,ids,w

def pose(v,bones,ids,w,angles):
    matrices={};transformed=[]
    for b in bones:
        h=np.array(b['head']);r=Rotation.from_euler('xyz',angles.get(b['name'],[0,0,0]),degrees=True).as_matrix();t=h-r@h
        if b['parent'] is not None:
            pr,pt=matrices[b['parent']];r,t=pr@r,pr@t+pt
        matrices[b['name']]=(r,t);transformed.append(v@r.T+t)
    transformed=np.asarray(transformed);return sum(transformed[ids[:,i],np.arange(len(v))]*w[:,i,None] for i in range(3))

def review(a):
    v,f,c=a.mesh();bones,ids,w=bind(a);angles={'head':[0,0,12],'tail.0':[0,8,0]} if a.name=='black_wolf' else {'wing.L.0':[0,-12,0],'wing.R.0':[0,12,0],'wing.L.1':[0,-10,0],'wing.R.1':[0,10,0]};p=pose(v,bones,ids,w,angles)
    edge=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0);old=np.linalg.norm(v[edge[:,0]]-v[edge[:,1]],axis=1);new=np.linalg.norm(p[edge[:,0]]-p[edge[:,1]],axis=1);ratio=new/np.maximum(old,1e-9)
    stats=dict(bones=len(bones),max_weight_sum_error=float(np.max(abs(w.sum(1)-1))),finite_pose=bool(np.isfinite(p).all()),edge_stretch_p95=float(np.percentile(ratio,95)),edge_stretch_max=float(ratio.max()),status='prototype_review_only')
    return (p,f,c),dict(bones=bones,indices=ids.tolist(),weights=w.tolist(),sample_angles_degrees=angles,diagnostics=stats)
