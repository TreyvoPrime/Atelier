"""Fursona V7: attached anatomical components, review only. +Y forward, +Z up."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import label
from skimage.measure import marching_cubes
from studio import fursona_v3 as v3, fursona_v5 as v5, fursona_v6 as v6
BUDGET={'black_wolf':30000,'phoenix':45000}
VERSION='7.0-review'

class Assembly:
    def __init__(self,name,mesh):
        self.name=name; self.parts=[]; self.add('body','body',mesh,None)
    def add(self,name,role,mesh,anchor):
        v,f,c=mesh; v=np.asarray(v,float);f=np.asarray(f,np.int64);c=np.broadcast_to(c,v.shape).copy()
        if self.name=='phoenix' and anchor is not None:
            parent=self.parts[0][2][0]; q=parent[cKDTree(parent).query(anchor)[1]]; delta=q-np.asarray(anchor); dist=np.linalg.norm(v-np.asarray(anchor),axis=1); v=v+delta*np.exp(-(dist/.23)**2)[:,None]; anchor=tuple(q)
        if np.einsum('ij,ij->i',v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum()<0:f=f[:,::-1].copy()
        self.parts.append((name,role,(v,f,np.uint8(np.clip(c,0,255))),anchor))
    def mesh(self):
        vs=[];fs=[];cs=[];off=0
        for _,_,(v,f,c),_ in self.parts:vs.append(v);fs.append(f+off);cs.append(c);off+=len(v)
        return np.concatenate(vs),np.concatenate(fs),np.concatenate(cs)
    def audit(self):
        tree=cKDTree(self.parts[0][2][0]); rows=[]
        for name,role,(v,f,c),anchor in self.parts:
            r=v3.audit(v,f); area=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)
            if not r['finite'] or r['components']!=1 or r['nonmanifold_edges'] or np.any(area<1e-12):raise ValueError((name,r))
            gap=0 if anchor is None else float(tree.query(anchor)[0]); near=0 if anchor is None else float(tree.query(v)[0].min())
            if gap>.24 or near>.09:raise ValueError((name,'attachment gap',gap,near))
            rows.append(dict(name=name,role=role,anchor=anchor,anchor_gap_m=gap,surface_gap_m=near,**r))
        total=sum(r['triangles'] for r in rows)
        if total>BUDGET[self.name]:raise ValueError(('budget',total))
        return dict(name=self.name,version=VERSION,approval='review_only',triangles=total,vertices=sum(r['vertices'] for r in rows),components=len(rows),nonmanifold_edges=0,parts=rows,budget=BUDGET[self.name])

def leaf(a,b,width,thick,normal,base,tip,bend=(0,0,0),n=8,steps=6):
    a,b,normal,bend=map(lambda x:np.asarray(x,float),(a,b,normal,bend));vs=[];cs=[];fs=[];base=np.array(base);tip=np.array(tip)
    for t in np.linspace(0,1,steps):
        center=a+(b-a)*t+np.sin(np.pi*t)*bend; tangent=b-a+np.pi*np.cos(np.pi*t)*bend;tangent/=np.linalg.norm(tangent)
        u=np.cross(tangent,normal);u/=np.linalg.norm(u);w=np.cross(u,tangent);profile=max(.045,(.72+.80*np.sin(np.pi*t))*(1-t)**.48)
        for j in range(n):
            q=2*np.pi*j/n;vs.append(center+width*profile*np.cos(q)*u+thick*profile*np.sin(q)*w);cs.append((base*(1-t)+tip*t)*(.79+.21*abs(np.sin(q))))
    for i in range(steps-1):
        for j in range(n):
            k=(j+1)%n;a0=i*n+j;b0=i*n+k;c0=(i+1)*n+k;d0=(i+1)*n+j;fs.extend([(a0,b0,c0),(a0,c0,d0)])
    vs.extend([a,b]);cs.extend([base,tip]);start=steps*n;end=start+1
    for j in range(n):
        k=(j+1)%n;fs.extend([(start,k,j),(end,(steps-1)*n+j,(steps-1)*n+k)])
    return np.array(vs),np.array(fs),np.array(cs)

def eye(center,scale,normal,color):
    normal=np.array(normal,float);normal/=np.linalg.norm(normal);u=np.cross([0,0,1],normal);u/=np.linalg.norm(u);w=np.cross(normal,u);center=np.asarray(center);v=[center+normal*scale[2]];c=[[10,17,24]];f=[];n=16;rows=9
    for i in range(1,rows):
        t=np.pi*i/rows
        for j in range(n):
            a=2*np.pi*j/n;x=np.sin(t)*np.cos(a);y=np.sin(t)*np.sin(a);z=np.cos(t);v.append(center+u*x*scale[0]+w*y*scale[1]+normal*z*scale[2]);col=np.array(color)
            if z>.45:
                if x*x+y*y<.20:col=np.array([12,20,29])
                if (x+.32)**2+(y-.30)**2<.10:col=np.array([245,251,255])
            else:col=col*.45
            c.append(col)
    v.append(center-normal*scale[2]);c.append(color);end=len(v)-1
    for j in range(n):f.extend([(0,1+j,1+(j+1)%n),(end,1+(rows-2)*n+(j+1)%n,1+(rows-2)*n+j)])
    for i in range(rows-2):
        for j in range(n):
            a=1+i*n+j;b=1+i*n+(j+1)%n;f.extend([(a,b,b+n),(a,b+n,a+n)])
    return np.array(v),np.array(f),np.array(c)

def phoenix_body():
    def field(p):
        f=np.full(p.shape[:-1],10.)
        def e(c,r,k=.04):
            nonlocal f;f=v3.union(f,v3.ell(p,c,r),k)
        def s(a,b,ra,rb,k=.035):
            nonlocal f;f=v3.union(f,v3.taper(p,a,b,ra,rb),k)
        e((0,-.14,1.00),(.23,.44,.29));e((0,.21,1.09),(.21,.30,.30));s((0,.21,1.14),(0,.43,1.49),.16,.11,.07);e((0,.46,1.56),(.135,.19,.135));s((0,.58,1.55),(0,.76,1.51),.077,.036);s((0,.76,1.51),(0,.78,1.43),.036,.014,.018)
        for sign in (-1,1):
            def m(x,y,z):return(sign*x,y,z)
            s(m(.11,.10,1.09),m(.60,.12,1.24),.18,.14,.07);s(m(.60,.12,1.24),m(1.12,.045,1.48),.14,.105,.05);s(m(1.12,.045,1.48),m(1.73,-.045,1.74),.105,.046,.03)
            s(m(.11,-.04,.82),m(.15,-.14,.56),.075,.047);s(m(.15,-.14,.56),m(.17,-.05,.41),.047,.032)
            for j in (-1,0,1):s(m(.17,-.05,.41),m(.17+j*.043,.09,.38),.031,.024,.02)
        s((0,-.32,.96),(0,-.61,.82),.16,.085,.055);return f
    step=.024;lo=np.array([-1.95,-.85,.17]);hi=np.array([1.95,.95,2.01]);axes=[np.arange(a,b+step,step,dtype=np.float32) for a,b in zip(lo,hi)];f=np.empty(tuple(map(len,axes)),np.float32)
    for i in range(0,len(axes[0]),8):f[i:i+8]=field(np.stack(np.meshgrid(axes[0][i:i+8],*axes[1:],indexing='ij'),axis=-1))
    if any(np.take(f,i,axis=a).min()<=0 for a in range(3) for i in (0,-1)):raise ValueError('clipped field')
    labels,n=label(f<0);counts=np.bincount(labels.ravel());counts[0]=0
    if n>1:f[(labels!=0)&(labels!=counts.argmax())]=step
    v,faces,_,_=marching_cubes(f,0,spacing=(step,)*3,allow_degenerate=False);v+=lo;c=v6.colors('phoenix',v);c[np.abs(v[:,0])>.32]=[222,112,41];return v,faces,c

def build(name,baseline=None):
    if name=='black_wolf':
        if baseline is None:baseline=v6.sculpt(name)[0]
        v,f,c=(a.copy() for a in baseline);x,y,z=v.T.copy();v[:,1]+=.085*np.clip((y-.69)/.5,0,1)*np.clip((1.45-z)/.22,0,1);v[:,2]+=.045*np.exp(-((y-.3)/.35)**2-((z-.95)/.32)**2);c=np.uint8(c.astype(float)*[.90,.92,1.]);a=Assembly(name,(v,f,c));tree=cKDTree(v)
        for sign in (-1,1):
            def m(x,y,z):return(sign*x,y,z)
            for i,(root,tip,w,h) in enumerate([((.16,.65,1.30),(.31,.36,1.19),.085,.047),((.20,.49,1.23),(.40,.11,1.08),.105,.053),((.26,.25,1.16),(.43,-.13,.94),.100,.049),((.25,.13,1.02),(.39,-.17,.78),.09,.047),((.17,.44,.96),(.27,.21,.66),.077,.047),((.12,.48,.84),(.19,.27,.57),.075,.042),((.14,.15,1.31),(.23,-.19,1.18),.09,.045),((.16,-.48,1.07),(.25,-.78,.93),.079,.043),((.08,-1.06,.79),(.17,-1.42,.52),.078,.04)]):
                if i>=6:continue
                root=m(*root);tip=m(*tip);q=v[tree.query(root)[1]];root=tuple(.65*q+.35*np.array(root));a.add(f'fur_{sign}_{i}','fur',leaf(root,tip,w,h,(sign,.2,.45),[43,53,69],[76,91,114],bend=m(.025,0,.025),steps=5),root)
            q=v[tree.query(m(.18,.83,1.36))[1]];normal=np.array(m(.92,.34,.10));normal/=np.linalg.norm(normal);a.add(f'eye_{sign}','eye',eye(q-normal*.004,(.057,.024,.019),normal,[88,217,248]),tuple(q))
            q=v[tree.query(m(.13,.63,1.48))[1]];a.add(f'inner_ear_{sign}','ear',leaf(q,m(.185,.51,1.67),.044,.012,(0,1,0),[44,47,61],[101,107,128],n=6,steps=4),tuple(q))
    elif name=='phoenix':
        v,f,c=phoenix_body();a=Assembly(name,(v,f,c));tree=cKDTree(v)
        for sign in (-1,1):
            def m(x,y,z):return(sign*x,y,z)
            normal=(0,.86,-.51)
            for i in range(9):
                t=i/8;root=m(.27+.80*t,.08-.04*t,1.15+.30*t);tip=m(.43+1.00*t,-.63+.10*t,.48+.30*t);a.add(f'secondary_{sign}_{i}','secondary',leaf(root,tip,.147,.034,normal,[224,119,42],[139,29,46],bend=m(.05,-.04,-.035)),root)
            for i in range(10):
                t=i/9;root=m(.94+.73*t,.035-.07*t,1.40+.31*t);tip=m(1.45+1.17*t,-.69+.47*t,.70+1.38*t);a.add(f'primary_{sign}_{i}','primary',leaf(root,tip,.153,.036,normal,[244,149,45],[184,41,43],bend=m(.08,-.10,.05)),root)
            for i in range(12):
                t=i/11;root=m(.27+1.29*t,.13-.12*t,1.20+.50*t);tip=m(.44+1.42*t,-.29+.10*t,.86+.74*t);a.add(f'covert_{sign}_{i}','covert',leaf(root,tip,.102,.035,normal,[255,190,77],[222,75,31],bend=m(.03,.02,.045),steps=5),root)
            for i in range(4):
                t=i/3;root=m(.10+.035*t,.27-.03*t,1.19-.08*t);tip=m(.15+.04*t,.33-.03*t,.96-.13*t);a.add(f'breast_{sign}_{i}','breast',leaf(root,tip,.061,.030,(sign,.8,.1),[255,189,72],[212,70,35],steps=5),root)
            q=v[tree.query(m(.12,.53,1.59))[1]];normal=np.array(m(.9,.35,.04));normal/=np.linalg.norm(normal);a.add(f'eye_{sign}','eye',eye(q+normal*.004,(.039,.028,.017),normal,[255,212,97]),tuple(q))
        for i in range(7):
            t=(i-3)/3;root=(t*.066,-.46,.86);tip=(t*.56,-2.34+.30*abs(t),.48+.26*abs(t));a.add(f'tail_{i}','tail',leaf(root,tip,.13,.035,(0,.4,1),[220,70,34],[255,156,47],bend=(t*.09,-.16,-.21),steps=9),root)
        for i in range(5):
            t=(i-2)/2;root=(t*.052,.40,1.64);tip=(t*.18,.03,1.97-.08*abs(t));a.add(f'crest_{i}','crest',leaf(root,tip,.046,.022,(0,.6,1),[239,119,35],[255,204,73],bend=(0,-.025,.05)),root)
    else:raise ValueError('unknown creature')
    return a

def export(a,out):
    report=a.audit();out=Path(out);out.mkdir(parents=True,exist_ok=False);v,f,c=a.mesh()
    with (out/'creature.ply').open('w',encoding='ascii') as h:
        h.write('ply\nformat ascii 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(v),len(f)))
        for p,col in zip(v,c):h.write('%.7f %.7f %.7f %d %d %d\n'%(*p,*col))
        for face in f:h.write('3 %d %d %d\n'%tuple(face))
    with (out/'creature.obj').open('w',encoding='utf8') as h:
        off=1
        for name,_,(vv,ff,cc),_ in a.parts:
            h.write('o '+name+'\n')
            for pos,col in zip(vv,cc):h.write('v %.7f %.7f %.7f %.5f %.5f %.5f\n'%(*pos,*(col/255)))
            for face in ff:h.write('f %d %d %d\n'%tuple(face+off))
            off+=len(vv)
    fx=v5.spirit(a.name,(v,f,c),'awakened');fx.update(version=VERSION,vertex_emission=v5.emission(a.name,v,'awakened').tolist(),time_seconds=0.,coordinate_space='creature_local_m');(out/'aura.json').write_text(json.dumps(fx,separators=(',',':')),encoding='utf8')
    report['sha256']=hashlib.sha256((out/'creature.ply').read_bytes()).hexdigest();(out/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf8');return report

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    for name in BUDGET:print(json.dumps({k:v for k,v in export(build(name),a.out/name).items() if k!='parts'}),flush=True)
if __name__=='__main__':main()
